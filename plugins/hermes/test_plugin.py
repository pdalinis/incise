#!/usr/bin/env python3
"""Tests for the Hermes plugin, runnable without Hermes running.

    $ python3 plugins/hermes/test_plugin.py

What is worth testing here is narrow, because the plugin is narrow: the edit
semantics have 110406 differential cases and 212 mutations behind them already,
and re-testing them through a subprocess would only be slower. What has no
coverage anywhere else is the translation layer --

  * the op name a tool call maps to, including the three `normalize` renames
    that look like tidying-up and are not,
  * that a refusal reaches the model with its text intact, since that text is
    the product,
  * that a denied path is refused before the binary is invoked at all,
  * that the schemas registered are the ones `bench/schematest.py` checks.

The corpus is frozen -- FINDINGS.md quotes per-file results against those files
-- so every edit here runs on a copy in a temp directory.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))

# The host, if it is here. Without it `safety` fails closed and every path is
# refused, which is the right behaviour and an untestable one.
HERMES = os.path.expanduser(os.environ.get("INCISE_TEST_HERMES_ROOT", "~/.hermes/hermes-agent"))
HERMES_AVAILABLE = os.path.isdir(HERMES) and os.environ.get("INCISE_TEST_NO_HERMES") != "1"
if HERMES_AVAILABLE:
    sys.path.insert(0, HERMES)

if "INCISE_BIN" not in os.environ:
    candidates = [
        os.path.join(ROOT, "target", "debug", "incise"),
        os.path.join(ROOT, "target", "release", "incise"),
        shutil.which("incise"),
    ]
    os.environ["INCISE_BIN"] = next((p for p in candidates if p and os.path.isfile(p)), candidates[0])


def load():
    """Import the plugin package the way Hermes does: by directory."""
    spec = importlib.util.spec_from_file_location(
        "incise", os.path.join(HERE, "__init__.py"), submodule_search_locations=[HERE]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["incise"] = module
    spec.loader.exec_module(module)
    return module


plugin = load()


class _AllowTemporaryFiles:
    """Minimal host guard for functional tests when Hermes is not installed.

    The production plugin still fails closed when ``agent.file_safety`` cannot
    be imported. These tests exercise that behavior separately; their ordinary
    edit/read cases operate only on fresh files under the system temp directory.
    """

    @staticmethod
    def get_read_block_error(_path):
        return None

    @staticmethod
    def get_write_denied_error(_path, verb="Edit"):
        return None

    @staticmethod
    def is_write_approval_required(_path):
        return False


if not HERMES_AVAILABLE:
    plugin.safety._fs = _AllowTemporaryFiles()
    plugin.safety._IMPORT_ERROR = None


FAILURES = []


def check(name, condition, detail=""):
    if condition:
        print(f"  ok    {name}")
    else:
        print(f"  FAIL  {name}{(': ' + detail) if detail else ''}")
        FAILURES.append(name)


def scratch(fixture):
    """A writable copy of a corpus fixture."""
    tmp = tempfile.mkdtemp(prefix="incise-plugin-")
    dest = os.path.join(tmp, os.path.basename(fixture))
    shutil.copy2(os.path.join(ROOT, fixture), dest)
    return dest


def call(name, args):
    handler = (
        plugin._make_view_handler(name)
        if name in plugin.schema_cache.READ_SUBCOMMAND
        else plugin._make_edit_handler(name)
    )
    return json.loads(handler(args))


# --- normalize: the three renames -------------------------------------------

def test_normalize():
    op, args = plugin.normalize("table_edit", {"action": "add-row", "table": "T"})
    check("table_edit -> table-add-row", op == "table-add-row", op)

    op, args = plugin.normalize("list_edit", {"action": "set-checked"})
    check("list_edit -> list-set-checked", op == "list-set-checked", op)

    # `frontmatter_edit` renames nothing -- `front_p` publishes `key` and
    # `value`, which are the op's own argument names. It is here because the
    # family shipping is what turned `key` from a `schematest.ALLOWED_BACKTICKS`
    # exception into a declared argument.
    op, args = plugin.normalize(
        "frontmatter_edit", {"action": "set", "key": "build.jobs", "value": 4}
    )
    check("frontmatter_edit -> frontmatter-set", op == "frontmatter-set", op)
    check("frontmatter args unchanged",
          args == {"action": "set", "key": "build.jobs", "value": 4}, json.dumps(args))

    # `new_heading` -> `heading` is mandatory, not cosmetic: section-rename
    # reads ["heading", "title", "text"] and section-insert reads ["heading",
    # "title"]. Neither includes `new_heading`, so without this every rename
    # refuses for a heading the model supplied.
    op, args = plugin.normalize(
        "section_edit", {"action": "rename", "section": "Install", "new_heading": "Setup"}
    )
    check("section rename op", op == "section-rename", op)
    check("new_heading -> heading", args.get("heading") == "Setup", json.dumps(args))
    check("new_heading removed", "new_heading" not in args, json.dumps(args))

    # Inside the section address only. The top-level `path` is the file.
    op, args = plugin.normalize(
        "section_edit",
        {"action": "append", "path": "doc.md", "section": {"heading": "Install", "ordinal": 2}},
    )
    check(
        "section address heading -> path",
        args["section"] == {"ordinal": 2, "path": "Install"},
        json.dumps(args["section"]),
    )
    check("file path untouched", args["path"] == "doc.md", args["path"])

    # A missing action reaches the core, which answers with the list of the
    # fifteen published names. Rejecting it here would replace a measured refusal
    # with an unmeasured one.
    op, _ = plugin.normalize("table_edit", {})
    check("missing action passes through", op == "table-None", op)
    op, _ = plugin.normalize("frontmatter_edit", {})
    check("missing frontmatter action passes through", op == "frontmatter-None", op)

    # The argument object is handed over unchanged otherwise -- `action` and
    # `path` included, which the core ignores. That is what the 5674 graded
    # calls contained.
    src = {"action": "add-row", "table": "T", "values": {"A": "1"}, "path": "x.md"}
    _, out = plugin.normalize("table_edit", src)
    check("table args passed through unchanged", out == src, json.dumps(out))


def test_home_paths_are_expanded_before_invocation():
    home = os.path.expanduser("~")
    check("bare home shorthand expands", plugin._path_of({"path": "~"}) == home)
    check("home-relative paths expand",
          plugin._path_of({"path": "~/Documents/notes.md"})
          == os.path.join(home, "Documents/notes.md"))
    check("named-user shorthand stays literal",
          plugin._path_of({"path": "~other/notes.md"}) == "~other/notes.md")


# --- the edit path ----------------------------------------------------------

def test_edit_applies():
    path = scratch("corpus/tables/aligned.md")
    before = open(path, "rb").read()
    out = call(
        "table_edit",
        {
            "action": "add-row",
            "path": path,
            "table": _first_table(path),
            "values": {"Component": "gizmo"},
        },
    )
    check("edit succeeded", "error" not in out, json.dumps(out)[:200])
    description = out.get("description") or ""
    check("one sentence back", bool(description) and "\n" not in description, repr(description))
    # S14: a successful edit returns a description and nothing else. Returning
    # the outline instead cost 8/300 redundant continuations and three
    # destroyed documents; returning both measured the same as the outline
    # alone. So the document must not come back with it.
    check("the document did not come back", "|" not in description, repr(description))
    after = open(path, "rb").read()
    check("the file changed", after != before)
    check("a hash came back", len(out.get("hash", "")) == 64, out.get("hash", ""))


def test_frontmatter_edit_applies():
    """The fourth family, through the plugin rather than through the bench.

    `corpus/frontmatter/rich.md` is the file that exists to catch a YAML round
    trip: the leading comment, the inline comment on `build.target`, the block
    and folded scalars, the quoting of `quoted_key` and the key order must all
    survive an edit to a sibling. Most YAML libraries destroy at least three of
    them. The plugin adds a subprocess boundary and a JSON argument encoding to
    that path, so it is worth one check that neither of those is where the bytes
    get lost.
    """
    path = scratch("corpus/frontmatter/rich.md")
    before = open(path, newline="").read()
    out = call("frontmatter_edit",
               {"action": "set", "path": path, "key": "build.jobs", "value": 8})
    check("frontmatter edit succeeded", "error" not in out, json.dumps(out)[:200])
    check("a hash came back", len(out.get("hash", "")) == 64, out.get("hash", ""))

    after = open(path, newline="").read()
    check("the value changed", "jobs: 8" in after, after[:0])
    # Everything the fixture names as fragile, unchanged. A diff of exactly one
    # line is the assertion; naming the survivors as well says which one broke.
    for fragile in ("# Build configuration for the example project",
                    "  target: release        # inline comment, must survive a sibling edit",
                    'quoted_key: "value: with a colon"',
                    "multiline: |",
                    "folded: >",
                    '"key with spaces": ok'):
        check(f"survived: {fragile[:40]}", fragile in after)
    changed = [(a, b) for a, b in zip(before.splitlines(), after.splitlines()) if a != b]
    check("exactly one line differs", changed == [("  jobs: 4", "  jobs: 8")], str(changed))
    check("no lines added or removed",
          len(before.splitlines()) == len(after.splitlines()))


def test_frontmatter_flow_collection_refusal_is_verbatim():
    """A string-shaped sequence cannot flatten an existing YAML sequence."""
    path = scratch("bench/synthetic/front-flow.md")
    before = open(path, "rb").read()
    out = call("frontmatter_edit", {
        "action": "set",
        "path": path,
        "key": "ingredient_tags",
        "value": "[three, four]",
    })
    error = out.get("error", "")
    check("flow collection replacement is refused through Hermes",
          "holds a flow-style sequence" in error
          and "will not replace it with a scalar" in error,
          error.replace("\n", " ")[:200])
    check("flow collection refusal preserves the file byte-for-byte",
          open(path, "rb").read() == before)


def _first_table(path):
    """The heading of the first table, read the way a model would: md_tables."""
    out = call("md_tables", {"path": path})
    for line in out.get("text", "").splitlines():
        stripped = line.strip()
        if stripped.startswith('heading "'):
            return stripped.split('"')[1]
    return ""


def test_refusal_is_verbatim():
    path = scratch("corpus/tables/aligned.md")
    before = open(path, "rb").read()
    out = call(
        "table_edit",
        {"action": "add-row", "path": path, "table": "Nonexistent Table", "values": {"A": "1"}},
    )
    check("refusal came back as an error", "error" in out, json.dumps(out)[:200])

    # The same call, straight to the binary. The message the model reads must be
    # the message the core wrote -- section 5.3 measured 75% one-turn recovery
    # against these exact sentences.
    import subprocess

    direct = subprocess.run(
        [
            os.environ["INCISE_BIN"],
            "table-add-row",
            path,
            "--args",
            json.dumps({"action": "add-row", "path": path, "table": "Nonexistent Table",
                        "values": {"A": "1"}}),
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    expected = json.loads(direct.stdout)["error"]
    check("refusal text is byte-identical", out.get("error") == expected,
          f"\n    plugin: {out.get('error')!r}\n    binary: {expected!r}")
    check("a refused edit wrote nothing", open(path, "rb").read() == before)


def test_same_file_edits_are_serialized():
    path = scratch("corpus/tables/aligned.md")
    real_invoke = plugin.runner.invoke
    state_lock = threading.Lock()
    active = 0
    maximum = 0

    def observed_invoke(_argv, timeout=30.0):
        nonlocal active, maximum
        with state_lock:
            active += 1
            maximum = max(maximum, active)
        time.sleep(0.05)
        with state_lock:
            active -= 1
        return 0, {"description": "Applied test edit.", "changed": True, "path": path}, ""

    plugin.runner.invoke = observed_invoke
    try:
        args = {"action": "realign", "path": path, "table": "Components"}
        threads = [threading.Thread(target=plugin._handle_edit, args=("table_edit", args)) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        plugin.runner.invoke = real_invoke

    check("same-file edits serialize", maximum == 1, f"maximum concurrency was {maximum}")


def test_long_refusal_is_capped_by_the_host():
    """The one place a refusal does not arrive whole, measured rather than guessed.

    `tools.registry.tool_error` bounds an error body at 2048 characters before
    it reaches model context. incise's "no table under heading X" refusal ends
    in a list of every heading that has a table, so on a document with enough
    tables it crosses that line: `corpus/documents/api-reference.md` produces
    2200 characters, and the last ~150 -- the tail of the heading list -- are
    replaced by the host's truncation marker.

    The plugin does not route around it. The cap is the host's policy applied to
    every tool it runs, and a plugin quietly exempting itself would be a worse
    defect than a clipped list. What the plugin must not do is truncate or
    re-word on its own account, which is what this asserts: the cut is the
    host's, at the host's threshold, and everything below it is verbatim.
    """
    path = scratch("corpus/documents/api-reference.md")
    out = call(
        "table_edit",
        {"action": "add-row", "path": path, "table": "zzz", "values": {"A": "1"}},
    )
    message = out.get("error", "")
    check("a long refusal still arrives", message.startswith('no table under heading "zzz"'),
          message[:80])
    check("the actionable part survives", "Headings with tables:" in message)

    try:
        from tools.registry import _MAX_TOOL_ERROR_CHARS as cap
    except Exception:
        print("  skip  refusal cap (hermes-agent not installed)")
        return
    raw = _direct_refusal(path)
    if len(raw) <= cap:
        check("no corpus refusal exceeds the cap", message == raw,
              f"{len(raw)} chars, cap {cap}")
    else:
        check(
            "over the cap, the host truncates and says so",
            len(message) <= cap + 32 and message.endswith("[truncated]"),
            f"raw {len(raw)}, delivered {len(message)}, cap {cap}",
        )
        check("everything below the cut is verbatim", raw.startswith(message[:cap]))


def _direct_refusal(path):
    import subprocess

    out = subprocess.run(
        [
            os.environ["INCISE_BIN"], "table-add-row", path, "--args",
            json.dumps({"table": "zzz", "values": {"A": "1"}}), "--json",
        ],
        capture_output=True, text=True,
    )
    return json.loads(out.stdout)["error"]


def test_unknown_action():
    path = scratch("corpus/tables/aligned.md")
    out = call("table_edit", {"action": "updat", "path": path, "table": "T"})
    check(
        "a misspelled action gets the core's list",
        "unknown operation" in out.get("error", "") and "table-add-row" in out.get("error", ""),
        out.get("error", "")[:160],
    )


def test_missing_path():
    out = call("table_edit", {"action": "add-row", "table": "T"})
    check("no path is named as such", "path" in out.get("error", "").lower(), out.get("error", ""))


# --- reads ------------------------------------------------------------------

def test_view_is_byte_identical():
    path = scratch("corpus/tables/aligned.md")
    out = call("md_tables", {"path": path})
    import subprocess

    direct = subprocess.run(
        [os.environ["INCISE_BIN"], "tables", path], capture_output=True, text=True
    )
    # The CLI's println adds the trailing newline the renderer's string lacks.
    check(
        "md_tables text equals the renderer's",
        out.get("text", "") == direct.stdout.rstrip("\n"),
        f"\n    plugin: {out.get('text','')[:120]!r}\n    binary: {direct.stdout[:120]!r}",
    )
    check("nothing appended to it", "hash:" not in out.get("text", ""))
    check("the hash is beside it", len(out.get("hash", "")) == 64, out.get("hash", ""))

    # The other three renderers reach their subcommands too, with the same
    # byte-for-byte rule. Splitting one tool into four is only safe if each one
    # still returns exactly what the renderer wrote.
    import subprocess

    for tool, sub in [("md_lists", "lists"), ("md_outline", "outline")]:
        got = call(tool, {"path": path})
        want = subprocess.run(
            [os.environ["INCISE_BIN"], sub, path], capture_output=True, text=True
        ).stdout.rstrip("\n")
        check(f"{tool} text equals the renderer's", got.get("text", "") == want,
              f"\n    plugin: {got.get('text','')[:120]!r}\n    binary: {want[:120]!r}")

    # `table_get` is the fourth read and the only one that takes arguments, so
    # it is the only one where the plugin's door into the CLI (`--args`) differs
    # from the door this test drives (`--table`). Both must land on the same
    # renderer output, or the passthrough is doing something to the argument.
    rows_path = scratch("corpus/tables/multiple-per-section.md")
    got = call("table_get", {"path": rows_path, "table": {"heading": "Networks"}})
    want = subprocess.run(
        [os.environ["INCISE_BIN"], "rows", rows_path, "--table", "Networks"],
        capture_output=True, text=True,
    ).stdout.rstrip("\n")
    check("table_get text equals the renderer's", got.get("text", "") == want,
          f"\n    plugin: {got.get('text','')[:120]!r}\n    binary: {want[:120]!r}")


def test_read_tools_have_nothing_to_absorb():
    """The regression guard for the call that split this tool four ways.

    A single `md_view(path, view: outline|tables|lists|rows)` produced, twice,
    byte-identically, from the same model on the same prompt:

        list_edit {"list": {...}, "path": "...", "view": "lists"}

    -- `action` missing and `view` in its place, refusing as `list-None`. Two
    required enum discriminators in one toolset, one of whose values named the
    other tool's family, and the model bound the wrong one. L3 measured the same
    shape of mistake at 30 points of accuracy.

    So the invariant is structural, not advisory: no read tool publishes a
    property that an edit tool could want. `path`, `table` and `filter` are the
    whole surface, and the first two mean the same thing in both families.

    It is checked over every tool registered as a read, not over `READ_TOOLS`,
    because one of them -- `table_get` -- is published by the binary and would
    otherwise be outside the check that exists to catch exactly its shape.
    """
    editable = {"action", "view", "values", "where", "column", "value", "position",
                "list", "section", "text", "body", "match", "checked", "after",
                "level", "subtree", "new_heading", "overwrite", "key"}
    reads = list(plugin.schema_cache.structural_tools()) + [
        t for t in plugin.schema_cache.edit_tools()
        if t["name"] in plugin.schema_cache.READ_SUBCOMMAND
    ]
    published = {s["name"] for s in plugin.schema_cache.edit_tools()
                 + plugin.schema_cache.structural_tools()}
    check("every published renderer has a tool",
          {s["name"] for s in reads}
          == published.intersection(plugin.schema_cache.READ_SUBCOMMAND),
          str(sorted({s["name"] for s in reads})))
    for schema in reads:
        props = set(schema["parameters"].get("properties", {}))
        check(
            f"{schema['name']} publishes nothing an edit tool wants",
            not (props & editable),
            f"absorbable: {sorted(props & editable)}",
        )
        check(f"{schema['name']} has no enum", not any(
            "enum" in p for p in schema["parameters"].get("properties", {}).values()))

    # And the rule that keeps F-rows from happening again, stated as a shape
    # rather than as a warning: a schema written *here* may take nothing but
    # `path`. `md_rows` was hand-written and took arguments, and a hand-written
    # argument is one nothing compares against the op -- it narrowed `table`
    # from the op's `{heading, ordinal}` to a bare string and made all three
    # tables under one heading in `multiple-per-section.md` unaddressable. Anything that
    # takes arguments has to come from `incise schema`, where `schematest.py`
    # is watching it.
    for schema in plugin.schema_cache.READ_TOOLS:
        props = set(schema["parameters"].get("properties", {}))
        check(f"{schema['name']} is hand-written and takes only `path`",
              props == {"path"}, str(sorted(props)))


def test_a_read_argument_is_not_pre_validated():
    """F-rows: the plugin must not answer a read's argument error itself.

    `table_get` arrives with no `table`. The core's refusal for that names every
    table in the file with its ordinal; the `md_rows` handler this replaced
    answered first, with a shorter sentence pointing at another tool, and in
    doing so also made a table sharing its heading with another unaddressable.
    Section 5.3 makes the refusal the product, so the test is that the core's
    sentence is what comes back.
    """
    path = scratch("corpus/tables/multiple-per-section.md")
    out = call("table_get", {"path": path})
    err = out.get("error", "")
    check("the core answers, not the plugin", "this file has 4 tables" in err, err[:200])
    check("and it lists the ordinals", "ordinal 1" in err, err[:200])

    # The address the retired `md_rows` could not spell, end to end.
    out = call("table_get", {"path": path, "table": {"heading": "Environments", "ordinal": 1}})
    text = out.get("text", "")
    check("an ordinal reaches the core", "stage-1" in text, json.dumps(out)[:200])
    # `not in` on its own would also pass on an empty body, which is what a
    # regression here actually produces. The rows must be there *and* be the
    # ones the ordinal names.
    check("and it is the table the ordinal names",
          "stage-1" in text and "web-1" not in text, json.dumps(out)[:200])


# --- safety -----------------------------------------------------------------

def test_denied_write_never_reaches_the_binary():
    if not HERMES_AVAILABLE:
        print("  skip  file-safety (hermes-agent not installed)")
        return

    denied = os.path.expanduser("~/.ssh/id_rsa")
    out = call("table_edit", {"action": "add-row", "path": denied, "table": "T"})
    check("a protected path is refused", "error" in out, json.dumps(out)[:200])
    check("refused by the host's own wording", "denied" in out.get("error", "").lower(),
          out.get("error", ""))

    # And the guard survives the binary being absent, because it runs first.
    saved = os.environ.pop("INCISE_BIN")
    plugin.runner.reset_cache()
    try:
        out = call("table_edit", {"action": "add-row", "path": denied, "table": "T"})
        check("guard runs before the binary is resolved", "denied" in out.get("error", "").lower(),
              out.get("error", ""))
    finally:
        os.environ["INCISE_BIN"] = saved
        plugin.runner.reset_cache()


def test_safety_fails_closed():
    """With the guards unavailable, every path is refused -- not allowed."""
    saved = plugin.safety._fs
    plugin.safety._fs = None
    plugin.safety._IMPORT_ERROR = "simulated"
    try:
        check("read fails closed", plugin.safety.check_read("/tmp/x.md") is not None)
        check("write fails closed", plugin.safety.check_write("/tmp/x.md") is not None)
    finally:
        plugin.safety._fs = saved


# --- registration -----------------------------------------------------------

class FakeCtx:
    def __init__(self):
        self.tools = []
        self.hooks = {}
        self.middleware = {}
        self.skills = []

    def register_tool(self, name, toolset, schema, handler, **kw):
        self.tools.append((name, toolset, schema, handler, kw))

    def register_hook(self, name, callback):
        self.hooks[name] = callback

    def register_middleware(self, name, callback):
        self.middleware[name] = callback

    def register_skill(self, name, path, description="", frontmatter=None):
        self.skills.append((name, Path(path), description, dict(frontmatter or {})))


def test_register():
    ctx = FakeCtx()
    plugin.register(ctx)
    names = [t[0] for t in ctx.tools]
    check("one checker skill is registered", len(ctx.skills) == 1, str(ctx.skills))
    if ctx.skills:
        skill_name, skill_path, description, frontmatter = ctx.skills[0]
        check("checker skill name is host-qualified later", skill_name == "incise-check")
        check("checker skill file exists", skill_path.is_file(), str(skill_path))
        check("checker skill has a discovery description", "structural hazards" in description)
        check("checker skill stays explicit-only", frontmatter.get("disable-model-invocation") is True)
        canonical = Path(ROOT) / "skills" / "incise-check" / "SKILL.md"
        check("Hermes packages the canonical skill",
              skill_path.read_bytes() == canonical.read_bytes())
        check("Hermes packages a host-resolved launcher",
              (skill_path.parent / "scripts" / "check.py").is_file())
    check(
        "eight ordinary tools plus explicit-only md_check, measured five first",
        names == ["table_edit", "list_edit", "section_edit", "frontmatter_edit",
                  "table_get", "md_tables", "md_lists", "md_outline", "md_check"],
        str(names),
    )
    check("all in one toolset", {t[1] for t in ctx.tools} == {"incise"})
    check("every tool has a check_fn", all(t[4].get("check_fn") for t in ctx.tools))

    # Each read tool must get its own handler. One shared closure over a stale
    # `name` would send all four to the same renderer and still look registered.
    import subprocess

    for name, _ts, _schema, handler, _kw in ctx.tools:
        if name in plugin.schema_cache.READ_SUBCOMMAND:
            check(f"{name} has its own handler", handler.__name__ == f"incise_{name}",
                  handler.__name__)

    # The schemas registered are the ones `incise schema` publishes, which is
    # what bench/schematest.py compares against bench/armb.py. One copy.
    published = json.loads(
        subprocess.run(
            [os.environ["INCISE_BIN"], "schema"], capture_output=True, text=True
        ).stdout
    )
    want = [t for t in published if t["name"] not in plugin.schema_cache.NOT_REGISTERED]
    by_name = {t[0]: t[2] for t in ctx.tools}
    check("schemas are the published ones",
          [by_name.get(t["name"]) for t in want] == want,
          str([t["name"] for t in want if by_name.get(t["name"]) != t]))

    # And in the other direction, because the check above would also pass if the
    # binary stopped publishing a tool: whatever the binary publishes and this
    # plugin does not register is exactly `NOT_REGISTERED` and nothing else. The
    # set is empty today, so this asserts that every published tool is live.
    dropped = {t["name"] for t in published} - set(by_name)
    check("nothing published is silently dropped",
          dropped == set(plugin.schema_cache.NOT_REGISTERED), str(dropped))

    # `table_get` by name, because it is the one whose routing is the whole
    # point. It is published, it is registered, it gets the *read* handler --
    # and `normalize` still refuses it, which is what makes the routing rather
    # than `normalize` the thing keeping a read out of `safety.check_write`.
    check(
        "the binary still publishes table_get",
        "table_get" in {t["name"] for t in published},
        str([t["name"] for t in published]),
    )
    check("table_get is registered", "table_get" in names, str(names))
    check("table_get gets the read handler",
          plugin.schema_cache.READ_SUBCOMMAND.get("table_get") == "rows",
          str(plugin.schema_cache.READ_SUBCOMMAND))
    try:
        plugin.normalize("table_get", {"path": "x.md"})
        check("normalize still refuses table_get", False, "it returned instead")
    except ValueError:
        check("normalize still refuses table_get", True)

    # The manifest and the registration have to agree, or `provides_tools` is
    # advertising something that never appears.
    manifest = os.path.join(HERE, "plugin.yaml")
    text = open(manifest).read()
    for name in names:
        check(f"plugin.yaml lists {name}", f"- {name}" in text)

    manifest_version = re.search(r"^version:\s*([^\s]+)", text, re.MULTILINE)
    workspace_text = open(os.path.join(ROOT, "Cargo.toml")).read()
    workspace_version = re.search(
        r"^version\s*=\s*\"([^\"]+)\"", workspace_text, re.MULTILINE
    )
    check(
        "plugin version matches the workspace",
        bool(manifest_version and workspace_version)
        and manifest_version.group(1) == workspace_version.group(1),
        f"plugin={manifest_version.group(1) if manifest_version else '?'} "
        f"workspace={workspace_version.group(1) if workspace_version else '?'}",
    )
    check(
        "plugin declares its tested Hermes floor",
        'requires_hermes: \">=0.21.3\"' in text,
    )


def test_explicit_check_skill_surface():
    ctx = FakeCtx()
    plugin.register(ctx)
    tools = {
        name: {
            "type": "function",
            "function": {
                "name": name,
                "description": schema["description"],
                "parameters": schema["parameters"],
            },
        }
        for name, _toolset, schema, _handler, _kw in ctx.tools
    }
    terminal = {
        "type": "function",
        "function": {"name": "terminal", "description": "foreign", "parameters": {}},
    }
    request = {
        "messages": [{"role": "user", "content": "Check note.md."}],
        "tools": [terminal] + list(tools.values()),
        "tool_choice": "auto",
    }
    ordinary = ctx.middleware["llm_request"](
        request=request, session_id="ordinary", task_id="ordinary", turn_id="ordinary"
    )
    ordinary_tools = ordinary["request"]["tools"] if ordinary else request["tools"]
    ordinary_names = [tool["function"]["name"] for tool in ordinary_tools]
    check("ordinary Hermes surface excludes md_check", "md_check" not in ordinary_names,
          str(ordinary_names))
    check("ordinary Hermes surface otherwise stays ordered",
          ordinary_names == ["terminal", "table_edit", "list_edit", "section_edit",
                             "frontmatter_edit", "table_get", "md_tables", "md_lists",
                             "md_outline"], str(ordinary_names))

    lookalike_request = dict(request)
    lookalike_request["messages"] = [{
        "role": "system",
        "content": (
            '[IMPORTANT: The user launched this CLI session with the "incise-check" '
            "skill preloaded. Treat its instructions as active."
        ),
    }]
    lookalike = ctx.middleware["llm_request"](
        request=lookalike_request,
        session_id="lookalike",
        task_id="lookalike",
        turn_id="lookalike",
    )
    lookalike_tools = lookalike["request"]["tools"] if lookalike else request["tools"]
    lookalike_names = [tool["function"]["name"] for tool in lookalike_tools]
    check("unqualified skill marker does not activate plugin md_check",
          lookalike_names == ordinary_names, str(lookalike_names))

    explicit_request = dict(request)
    explicit_request["messages"] = [{
        "role": "system",
        "content": plugin.check_skill.PRELOAD_MARKER + " Treat its instructions as active.",
    }]
    first = ctx.middleware["llm_request"](
        request=explicit_request, session_id="skill", task_id="skill", turn_id="turn-1"
    )
    first_names = [tool["function"]["name"] for tool in first["request"]["tools"]]
    check("explicit Hermes skill starts with only md_check", first_names == ["md_check"],
          str(first_names))

    directory = tempfile.mkdtemp(prefix="incise-check-skill-")
    path = os.path.join(directory, "note.md")
    Path(path).write_text("# T\n\n| A | B |\n| --- | --- |\n| one| two |\n", encoding="utf-8")
    handler = next(handler for name, _ts, _schema, handler, _kw in ctx.tools
                   if name == "md_check")
    inactive = json.loads(handler(
        {"path": path}, session_id="inactive", task_id="inactive", turn_id="inactive"
    ))
    check("Hermes md_check refuses outside the explicit skill",
          "only while the explicit" in inactive.get("error", ""), json.dumps(inactive))
    report = json.loads(handler(
        {"path": path}, session_id="skill", task_id="skill", turn_id="turn-1",
        user_task="Check note.md.",
    ))
    check("Hermes md_check returns the versioned report", report.get("schema_version") == 1,
          json.dumps(report))
    check("Hermes md_check exposes the exact checker finding",
          [finding.get("code") for finding in report.get("findings", [])]
          == ["table.ragged_alignment"], json.dumps(report.get("findings")))

    after = ctx.middleware["llm_request"](
        request=explicit_request, session_id="skill", task_id="skill", turn_id="turn-1"
    )
    after_names = [tool["function"]["name"] for tool in after["request"]["tools"]]
    check("report exposes only md_check and its semantic repair tool",
          after_names == ["md_check", "table_edit"], str(after_names))
    next_turn = ctx.middleware["llm_request"](
        request=explicit_request, session_id="skill", task_id="skill", turn_id="turn-2"
    )
    next_names = [tool["function"]["name"] for tool in next_turn["request"]["tools"]]
    check("new explicit turn starts with md_check again", next_names == ["md_check"],
          str(next_names))


def test_check_fn():
    # The host does `bool(check_fn())` and hides the tool when it is falsy, so
    # the polarity is the thing to assert: True means usable. Returning
    # `runner.available()` -- None when usable -- reads correctly and hides all
    # four tools exactly when they work.
    check("check_fn is True with a binary", plugin._check() is True, repr(plugin._check()))
    saved = os.environ.pop("INCISE_BIN")
    plugin.runner.reset_cache()
    try:
        # Only conclusive when there is no `incise` on PATH or in target/ to
        # find instead -- and in this repo there is, so this asserts the
        # fallback order works rather than that absence is reported.
        check("binary still found without the env var", plugin.runner.binary() is not None)
    finally:
        os.environ["INCISE_BIN"] = saved
        plugin.runner.reset_cache()


def test_source_binary_prefers_newest_build():
    """A stale optimized build must not shadow current checkout behavior."""
    with tempfile.TemporaryDirectory(prefix="incise-runner-") as root:
        release = os.path.join(root, "target", "release", "incise")
        debug = os.path.join(root, "target", "debug", "incise")
        for path in (release, debug):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh:
                fh.write("placeholder")
            os.chmod(path, 0o755)

        os.utime(release, ns=(1_000_000_000, 1_000_000_000))
        os.utime(debug, ns=(2_000_000_000, 2_000_000_000))
        candidates = list(plugin.runner._source_candidates(Path(root)))
        check(
            "newer debug build wins stale release",
            candidates == [debug, release],
            str(candidates),
        )

        os.utime(release, ns=(3_000_000_000, 3_000_000_000))
        candidates = list(plugin.runner._source_candidates(Path(root)))
        check(
            "newer release build wins",
            candidates == [release, debug],
            str(candidates),
        )

        os.utime(debug, ns=(3_000_000_000, 3_000_000_000))
        candidates = list(plugin.runner._source_candidates(Path(root)))
        check(
            "release wins timestamp tie",
            candidates == [release, debug],
            str(candidates),
        )


def test_every_published_action_can_be_invoked():
    """Every action in a published enum has to be a subcommand the binary has.

    `test_register` checks tool-level registration in both directions and stops
    there, which is one level too shallow. The plugin does not enumerate ops: it
    takes whatever `incise schema` publishes and `normalize` turns
    `table_edit` + `action` into `"table-" + action` with nothing in between. So
    an action added to an enum arrives here the day it is published, correctly
    -- and an action added to an enum *without* the matching subcommand would
    also arrive here, as a call the binary answers `unknown operation`.

    That is not hypothetical. F-realign published `action=realign` yesterday, and
    nothing in this file would have noticed either outcome: not the arrival, and
    not the failure.

    The binary's own op list is the source of truth, and it is asked for in the
    product's words -- the `unknown operation` sentence names every valid op,
    which is the sentence F-action is about. No file is written to get it.
    """
    path = scratch("corpus/tables/aligned.md")
    before = open(path, newline="").read()

    code, payload, _ = plugin.runner.invoke(
        ["table-frobnicate", path, "--args", "{}"])
    error = payload.get("error", "")
    check("an unknown op names the valid ones",
          "unknown operation" in error and "Valid: " in error, error[:160])
    valid = set(error.split("Valid: ", 1)[1].rstrip(".").split(", "))

    # The control. If the sentence ever stops being a list of ops, `valid` would
    # be some other set of strings and every check below would pass vacuously.
    check("the control op is not in it", "table-frobnicate" not in valid,
          str(sorted(valid)))
    check("asking cost no write", open(path, newline="").read() == before)

    seen = 0
    for tool in plugin.schema_cache.edit_tools():
        enum = ((tool.get("parameters") or {}).get("properties")
                or {}).get("action", {}).get("enum")
        if not enum:
            continue
        for action in enum:
            op, _ = plugin.normalize(tool["name"], {"action": action})
            seen += 1
            check(f"{tool['name']} action={action} reaches {op}",
                  op in valid, f"binary knows {sorted(valid)}")
    check("some actions were actually checked", seen > 0, str(seen))


def test_safe_small_profile():
    saved_profile = os.environ.get("INCISE_PROFILE")
    saved_binary = os.environ.get("INCISE_BIN")
    os.environ["INCISE_PROFILE"] = "safe-small"
    os.environ["INCISE_BIN"] = os.path.join(ROOT, "target", "debug", "incise")
    plugin.runner.reset_cache()
    plugin.schema_cache.reset_cache()
    try:
        schemas = plugin.schema_cache.edit_tools()
        names = [schema["name"] for schema in schemas]
        check("safe-small publishes twelve tools", len(names) == 12, str(names))
        check("safe-small exposes list inspection",
              "list_get" in names and "frontmatter_get" in names, str(names))
        check("safe-small omits destructive and generic section tools",
              not {"section_edit", "section_delete", "section_replace_body"}.intersection(names),
              str(names))

        list_path = scratch("corpus/lists/nested-mixed.md")
        got = call("list_get", {
            "path": list_path,
            "list": {"heading": "Asterisk markers, four-space indent"},
        })
        check("list_get returns exact nested item text", "beta-two" in got.get("text", ""),
              json.dumps(got)[:200])
        check("list_get keeps its structured result",
              got.get("list", {}).get("items", [None] * 4)[3].get("text") == "beta-two",
              json.dumps(got)[:300])

        front_path = scratch("corpus/frontmatter/rich.md")
        got = call("frontmatter_get", {"path": front_path, "key": "build"})
        check("frontmatter_get returns flattened child paths",
              "build.target" in got.get("text", ""), json.dumps(got)[:200])
        check("frontmatter_get keeps its structured result",
              any(key.get("path") == "build.target"
                  for key in got.get("frontmatter", {}).get("keys", [])),
              json.dumps(got)[:300])
        types = {key.get("path"): key.get("type")
                 for key in got.get("frontmatter", {}).get("keys", [])}
        check("frontmatter_get distinguishes strings and integers",
              types.get("build.target") == "string"
              and types.get("build.jobs") == "integer", str(types))

        op, normalized = plugin.normalize("section_insert", {
            "path": "doc.md",
            "parent": {"heading": "Reference > API"},
            "position": "last-child",
            "new_heading": "Rate limits",
            "body": "Limits.",
        })
        check("narrow section insert maps to the core op", op == "section-insert", op)
        check("narrow section fields normalize",
              normalized.get("section") == {"path": "Reference > API"}
              and normalized.get("heading") == "Rate limits"
              and normalized.get("text") == "Limits.", json.dumps(normalized))
    finally:
        if saved_profile is None:
            os.environ.pop("INCISE_PROFILE", None)
        else:
            os.environ["INCISE_PROFILE"] = saved_profile
        if saved_binary is None:
            os.environ.pop("INCISE_BIN", None)
        else:
            os.environ["INCISE_BIN"] = saved_binary
        plugin.runner.reset_cache()
        plugin.schema_cache.reset_cache()


def test_route_manifest_declarations():
    lines = (Path(HERE) / "plugin.yaml").read_text().split("provides_tools:\n", 1)[1].splitlines()
    declared = set()
    for line in lines:
        if line and not line.startswith(" "):
            break
        if line.startswith("  - "):
            declared.add(line[4:].strip())
    missing = set(plugin.safe_routed.ROUTED_TOOL_NAMES) - declared
    check("manifest declares every existing routed handler", not missing, repr(sorted(missing)))


def test_inkling_identity():
    for identity in (
        "inkling-2-mini-q3", "Inkling 2 Mini",
        "inkling/Inkling-2-Mini-UD-Q3_K_XL.gguf", "INKLING_2_MINI_Q3",
    ):
        check(f"Inkling 2 Mini identity: {identity}",
              plugin.safe_routed.model_family(identity) == "inkling")
    for identity in ("inkling-1-mini", "inkling-2", "inkling-2-minimax", "inkling-3-mini"):
        check(f"unqualified Inkling identity stays unknown: {identity}",
              plugin.safe_routed.model_family(identity) == "unknown")
    check("generic Inkling alias supports explicit family override",
          plugin.safe_routed.model_family("local", "inkling") == "inkling")


def test_mellum_identity_and_discovery_transport():
    from unittest.mock import patch

    check("exact Mellum Instruct Q8 identity", plugin.safe_routed.model_family("mellum21-instruct-q8") == "mellum")
    for identity in ("mellum21-thinking-q8", "mellum2-instruct-q8", "mellum21-instruct-q4"):
        check(f"unqualified Mellum identity stays unknown: {identity}", plugin.safe_routed.model_family(identity) == "unknown")
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile="safe-routed", standard_tools=["list_edit"],
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    path = scratch("corpus/lists/nested-mixed.md")
    prompt = f'Lists in `{path}`:\n\nUnder "Asterisk markers, four-space indent", add "beta-three" immediately after "beta-two".'
    foreign = [{"type": "function", "function": {"name": name, "parameters": {}}}
               for name in ("tool_search", "tool_describe", "tool_call")]
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": "", "INCISE_HERMES_MAX_TOKENS": "",
                                "INCISE_HERMES_SEED": "", "INCISE_HERMES_PARALLEL_TOOL_CALLS": ""}):
        adapter.pre_llm_call(session_id="mellum", task_id="task", turn_id="turn", user_message=prompt, model="mellum21-instruct-q8")
        updated = adapter.llm_request(request={"tools": foreign, "messages": [{"role": "user", "content": prompt}]},
            session_id="mellum", task_id="task", turn_id="turn", model="mellum21-instruct-q8")["request"]
        check("Mellum uses only executable native Hermes bridge tools", updated["tools"] == foreign)
        invocation = json.loads(updated["messages"][-1]["content"].split("exactly ", 1)[1].split(". The host", 1)[0])
        check("Mellum bridge preserves the actual prepared operation", invocation == {"calls": [{"name": "list_append_target", "arguments": {}}]})
        check("Mellum pending binding requires its executable bridge", updated.get("tool_choice") == {
            "type": "function", "function": {"name": "tool_call"}})
        for explicit in ("none", "required", {"type": "function", "function": {"name": "tool_search"}}):
            preserved = adapter.llm_request(request={"tools": foreign, "messages": [], "tool_choice": explicit},
                session_id="mellum", task_id="task", turn_id="turn", model="mellum21-instruct-q8")["request"]
            check("Mellum preserves caller explicit choice: " + str(explicit), preserved.get("tool_choice") == explicit)
        check("Mellum preparation never performs the edit", "beta-three" not in Path(path).read_text())
        automatic = plugin.safe_routed.SafeRoutedAdapter(requested_profile="auto", standard_tools=["list_edit"],
            serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
        check("Mellum Hermes auto remains unpromoted during qualification", not automatic._enabled("mellum21-instruct-q8"))


def test_mellum_typed_metadata_scope():
    from unittest.mock import patch
    from incise import mellum_typed

    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile="safe-routed",
        standard_tools=["frontmatter_edit"], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id="typed-metadata", task_id="task", turn_id="turn")
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": ""}):
        for model, expected in (("mellum21-instruct-q8", '"true"'), ("other", "true"),
                                ("mellum21-thinking-q8", "true")):
            path = scratch("corpus/frontmatter/rich.md")
            adapter.pre_llm_call(**meta, model=model, user_message=f'In `{path}`: Record the supplied metadata.')
            args = {"path": path, "action": "set", "key": "draft", "value": "true"}
            result = json.loads(adapter.tool_execution("frontmatter_edit", args=args,
                next_call=lambda values: plugin._handle_edit("frontmatter_edit", values), **meta))
            check("typed metadata scope " + model, "error" not in result and f"draft: {expected}\n" in Path(path).read_text())
            if model == "mellum21-instruct-q8":
                check("typed fallback retains final hash checker", result.get("verification", {}).get("verified") is True
                      and result["verification"]["report"]["hash"] == result.get("hash"))
            check("typed context never leaks after dispatch " + model,
                  mellum_typed.core_operation("frontmatter-set") == "frontmatter-set")
        try:
            with mellum_typed.typed_metadata(True):
                check("typed context maps only setter", mellum_typed.core_operation("frontmatter-set") == "frontmatter-set-typed"
                      and mellum_typed.core_operation("frontmatter-delete") == "frontmatter-delete")
                with mellum_typed.typed_metadata(False):
                    check("nested ordinary context stays legacy", mellum_typed.core_operation("frontmatter-set") == "frontmatter-set")
                raise RuntimeError("dispatch failed")
        except RuntimeError:
            pass
        check("typed context restored after exception", mellum_typed.core_operation("frontmatter-set") == "frontmatter-set")
        with patch.object(plugin.safety, "check_read", return_value="Denied by host policy."), \
                patch.object(plugin.runner, "invoke") as invoke:
            adapter.pre_llm_call(**meta, model="mellum21-instruct-q8",
                user_message=f'In `{path}`: Set draft to the literal string "true".')
            check("Mellum typed preparation respects host read denial before CLI I/O", not invoke.called)


def test_mellum_typed_binding_and_refusals():
    from unittest.mock import patch
    from incise import mellum_typed

    positives = [('Set draft to the literal string "true", not a boolean.', "draft", "true"),
                 ('Set build.jobs to the integer -8.', "build.jobs", -8),
                 ('Set draft to boolean true.', "draft", True),
                 ('Set draft to null.', "draft", None),
                 ('Update authors[1].role to string "reader" in the frontmatter.', "authors[1].role", "reader")]
    for prompt, key, value in positives:
        parsed = mellum_typed.literal(prompt)
        check("Mellum typed complete request " + prompt, parsed and parsed["key"] == key
              and type(parsed["value"]) is type(value) and parsed["value"] == value)
    for prompt in ('Do not set draft to string "true".', 'Set draft to integer true.',
                   'Set draft to string "true" then rename Addressing.', 'Set draft to string "true".\n\nDelete Addressing.',
                   'Set build.jobs to integer 9007199254740992.', 'Set draft to string "true", not a string.'):
        check("Mellum typed refuses incomplete ownership " + prompt, mellum_typed.literal(prompt) is None)
    prompt = 'Set draft to string "true".'
    check("Mellum typed remedy blocks a different family", mellum_typed.argument_remedy(prompt, "table_edit", {}) is not None)
    check("Mellum typed remedy blocks a different scalar type", mellum_typed.argument_remedy(prompt, "frontmatter_edit",
          {"action": "set", "key": "draft", "value": True}) is not None)
    check("Mellum typed remedy accepts exact metadata call", mellum_typed.argument_remedy(prompt, "frontmatter_edit",
          {"action": "set", "key": "draft", "value": "true"}) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile="safe-routed",
        standard_tools=["frontmatter_edit"], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id="typed-binding", task_id="task", turn_id="turn")
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": ""}):
        for instruction, key, value in positives:
            path = scratch("corpus/frontmatter/rich.md")
            before = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model="mellum21-instruct-q8", user_message=f'In `{path}`: {instruction}')
            state = adapter._states[(meta["session_id"], meta["task_id"])]
            check("typed binding performs only inspection " + key, Path(path).read_bytes() == before)
            check("typed binding owns exact value " + key, state.spec is not None and state.spec.operation == "frontmatter-set-typed"
                  and state.spec.arguments({}) == {"key": key, "value": value, "must_exist": True})
            name = state.spec.schema["name"]
            result = json.loads(adapter.tool_execution(name, args={},
                next_call=lambda values: adapter.execute(name, values, **meta), **meta))
            check("typed binding verified at final hash " + key, "error" not in result
                  and result.get("verification", {}).get("verified") is True
                  and result["verification"]["report"]["hash"] == result.get("hash"))
        path = scratch("corpus/frontmatter/rich.md")
        adapter.pre_llm_call(**meta, model="mellum21-instruct-q8", user_message=f'In `{path}`: Set draft to string "true".')
        call("frontmatter_edit", {"path": path, "action": "set", "key": "build.jobs", "value": 9})
        external = Path(path).read_bytes()
        result = json.loads(adapter.execute("frontmatter_set_string", {}, **meta))
        check("typed prepared assignment refuses stale input and preserves external edit", result.get("stale") is True
              and Path(path).read_bytes() == external)


def test_mellum_typed_preserved_key():
    from unittest.mock import patch
    from incise import mellum_typed

    prompt = 'Change frontmatter kiln.ready to boolean false without changing kiln.count.'
    parsed = mellum_typed.literal(prompt)
    check('typed preservation owns both key names', parsed == {
        'key': 'kiln.ready', 'value_type': 'boolean', 'value': False, 'preserve_key': 'kiln.count'})
    quoted = mellum_typed.literal('Update `authors[1].role` to string "without changing count" without changing `authors[0].role`.')
    check('typed preservation retains quoted literal and sequence paths', quoted == {
        'key': 'authors[1].role', 'value_type': 'string', 'value': 'without changing count', 'preserve_key': 'authors[0].role'})
    for request in (prompt + ' Also delete Journal.', prompt + ' Ask for approval first.',
                    'Do not ' + prompt, 'Only if ready, ' + prompt, prompt.replace('kiln.count', 'kiln.ready'),
                    prompt.replace('kiln.count', 'kiln'), prompt.replace('kiln.count', 'kiln.ready.child'),
                    prompt.replace('kiln.count', '`kiln.count'), prompt.replace('kiln.count', 'kiln.count and title'),
                    prompt + '\n\nSet title to string "Other".'):
        check('typed preservation declines partial or conflicting ownership ' + request, mellum_typed.literal(request) is None)
    check('typed preservation blocks unauthorized count null', mellum_typed.argument_remedy(prompt, 'frontmatter_edit',
          {'action': 'set', 'key': 'kiln.count', 'value': None}) is not None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['frontmatter_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='typed-preservation', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-independent4-v1-20261204/nested.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        path = scratch(fixture)
        before = Path(path).read_bytes()
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {prompt}')
        state = adapter._states[(meta['session_id'], meta['task_id'])]
        check('typed preservation inspects without writing', Path(path).read_bytes() == before)
        check('typed preservation prepares exact single setter', state.spec is not None
              and state.spec.operation == 'frontmatter-set-typed'
              and state.spec.arguments({}) == {'key': 'kiln.ready', 'value': False, 'must_exist': True})
        result = json.loads(adapter.tool_execution('frontmatter_set_boolean', args={},
            next_call=lambda values: adapter.execute('frontmatter_set_boolean', values, **meta), **meta))
        check('typed preservation keeps integer count and all surrounding bytes',
              Path(path).read_bytes() == before.replace(b'ready: true', b'ready: false'))
        check('typed preservation checks actual final hash', result.get('verification', {}).get('verified') is True
              and result['verification']['report']['hash'] == hashlib.sha256(Path(path).read_bytes()).hexdigest())
        for model, request in [('other', prompt), ('mellum21-instruct-q8', prompt + ' Ask for approval first.')]:
            adapter.pre_llm_call(**meta, model=model, user_message=f'In `{path}`: {request}')
            check('typed preservation exact model and policy scope ' + model + request,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        packet = plugin.safe_routed._run_read('keys', path)
        for keys in ([entry for entry in packet['frontmatter']['keys'] if entry['path'] != 'kiln.count'],
                     packet['frontmatter']['keys'] + [next(entry for entry in packet['frontmatter']['keys'] if entry['path'] == 'kiln.count')]):
            invalid = {**packet, 'frontmatter': {**packet['frontmatter'], 'keys': keys}}
            check('typed preservation requires unique actual protected key', mellum_typed.bind(parsed, invalid) is None)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {prompt}')
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'kiln.count', 'value': 7})
        external = Path(path).read_bytes()
        refused = json.loads(adapter.execute('frontmatter_set_boolean', {}, **meta))
        check('typed preservation refuses stale input and keeps external count', refused.get('stale') is True
              and Path(path).read_bytes() == external)


def test_mellum_literal_plans():
    from unittest.mock import patch
    from incise import mellum_literal_plan as plans

    body_prompt = 'Replace only the body directly under Lantern with "Cost: 25. Owner: Ari." Keep Risks unchanged.'
    check("Mellum body parser owns exact text and named child", plans.body_literal(body_prompt) == {
        'section': 'Lantern', 'body': 'Cost: 25. Owner: Ari.', 'preserved_child': 'Risks'})
    check("Mellum body parser preserves JSON escapes", plans.body_literal(
        'Rewrite own body beneath "Research > Draft" with "First.\\nSecond." Preserve all descendants.') == {
        'section': 'Research > Draft', 'body': 'First.\nSecond.'})
    for prompt in ('Do not replace body under Summary with "Changed".',
                   'Replace body under Summary with "Changed". Then delete Risks.',
                   'Replace body under Summary with "Changed".\n\nSet draft to true.',
                   'Replace body under Summary with "".',
                   'Replace body under Summary with "Changed". Keep Summary unchanged.'):
        check("Mellum body declines incomplete or contradictory ownership " + prompt, plans.body_literal(prompt) is None)
    parsed = plans.compound_literal('Mark "Print and file" done in Admin, then set frontmatter counter to 42. Complete both edits.')
    check("Mellum compound owns both values and their order", parsed == [
        {'kind': 'set-checked', 'list': 'Admin', 'item': 'Print and file', 'checked': True},
        {'key': 'counter', 'value': 42, 'value_type': 'integer'}])
    reverse = plans.compound_literal('Set frontmatter enabled to boolean false and then mark "Read then write" pending in Tasks.')
    check("Mellum compound preserves reversed operation order", reverse == [
        {'key': 'enabled', 'value': False, 'value_type': 'boolean'},
        {'kind': 'set-checked', 'list': 'Tasks', 'item': 'Read then write', 'checked': False}])
    for prompt in ('Mark "Print" done in Tasks then set count to 7.',
                   'Do not mark "Print" done in Tasks then set frontmatter count to 7.',
                   'Mark "Print" done in Tasks then set frontmatter count to 7 then delete Notes.',
                   'Mark "Print" done in Tasks then set frontmatter count to {"value":7}.',
                   'Mark "Print" done in Tasks then set frontmatter count to 9007199254740992.',
                   'Mark "Print" done in Tasks.\n\nSet frontmatter count to 7.',
                   'Mark "Print" done in Tasks then set frontmatter count to 7. Ask before editing.'):
        check("Mellum compound declines partial ownership " + prompt, plans.compound_literal(prompt) is None)

    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['frontmatter_edit', 'section_edit', 'list_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='literal-plans', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-v4-20261204/atlas.md'
    compound = 'Mark "Pay library fee" done in Routines, then set frontmatter visits to 7. Complete both edits.'
    body = 'Replace only the body directly under Beacon with "Budget: 300 credits. Owner: Jo." Keep Dependencies unchanged.'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        path = scratch(fixture)
        before = Path(path).read_bytes()
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {body}')
        state = adapter._states[(meta['session_id'], meta['task_id'])]
        check("Mellum body preparation does not edit", Path(path).read_bytes() == before)
        check("Mellum body uses a complete literal argument binding", state.spec is not None
              and state.spec.arguments({}) == {'section': 'Personal Atlas > Projects > Beacon',
                  'text': 'Budget: 300 credits. Owner: Jo.', 'overwrite': True})
        value = json.loads(adapter.tool_execution('section_replace_target', args={},
            next_call=lambda args: adapter.execute('section_replace_target', args, **meta), **meta))
        check("Mellum body binding retains the child exactly once and changes only its own body", 'error' not in value
              and Path(path).read_bytes() == before.replace(b'Budget: 240 credits. Owner: Mina.', b'Budget: 300 credits. Owner: Jo.')
              and Path(path).read_text().count('#### Dependencies') == 1)
        check("Mellum body result has final-hash verification", value.get('verification', {}).get('verified') is True
              and value['verification']['report']['hash'] == value.get('hash'))
        for initial_checkbox, initial_metadata in ((False, False), (False, True), (True, False), (True, True)):
            path = scratch(fixture)
            before = Path(path).read_text()
            if initial_checkbox:
                call('list_edit', {'path': path, 'action': 'set-checked', 'list': {'heading': 'Personal Atlas > Routines'},
                                  'match': 'Pay library fee', 'checked': True})
            if initial_metadata:
                call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 7})
            checked = plugin.runner.invoke(['check', path])[1]
            check("Mellum literal no-op fixture has an actual checker hash", checked.get('hash') is not None)
            initial = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {compound}')
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Mellum complete compound is prepared despite continuation wording", state.spec is not None
                  and state.spec.kind == 'literal-compound' and state.prepared_reply_only
                  and Path(path).read_bytes() == initial)
            value = json.loads(adapter.tool_execution('literal_compound_target', args={},
                next_call=lambda args: adapter.execute('literal_compound_target', args, **meta), **meta))
            label = str((initial_checkbox, initial_metadata))
            check("Mellum compound exact document " + label, 'error' not in value and Path(path).read_text() ==
                  before.replace('[ ] Pay library fee', '[x] Pay library fee').replace('visits: 3', 'visits: 7'))
            if initial_checkbox and initial_metadata:
                check("Mellum all-no-op preserves bytes without invented verification", value.get('changed') is False
                      and Path(path).read_bytes() == initial and not value.get('verification'))
            else:
                check("Mellum compound aggregates changes before final metadata no-op " + label, value.get('changed') is True
                      and value.get('verification', {}).get('verified') is True
                      and value['verification']['report']['hash'] == value.get('hash'))
        path = scratch(fixture)
        prompt = f'In `{path}`: {compound}'
        original_read = plugin.safe_routed._run_read
        def drifted_read(operation, path, arguments=None):
            packet = original_read(operation, path, arguments)
            return {**packet, 'hash': '0' * 64} if packet and operation == 'keys' else packet
        with patch.object(plugin.safe_routed, '_run_read', side_effect=drifted_read):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum readers at different hashes never produce a partial binding",
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum compound preparation observes read denial before CLI I/O", not invoke.called)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'category', 'value': 'external'})
        external = Path(path).read_bytes()
        checked = plugin.runner.invoke(['check', path])[1]
        result = json.loads(adapter.execute('literal_compound_target', {}, **meta))
        check("Mellum compound refuses stale input and preserves the external document", result.get('stale') is True
              and Path(path).read_bytes() == external and checked.get('hash') is not None)
        for model in ('other', 'mellum21-thinking-q8'):
            adapter.pre_llm_call(**meta, model=model, user_message=prompt)
            check("Mellum compound capability stays model-scoped " + model,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)


def test_mellum_complete_metadata_deletion():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal
    variants = (
        'Remove the visits key entirely from frontmatter.',
        'Delete visits entry from the frontmatter!',
        'Drop the `visits` key completely from the frontmatter.',
        'Delete the frontmatter key visits.',
        'Remove frontmatter entry `visits`.',
    )
    for request in variants:
        check('Complete metadata deletion owns exact key ' + request,
              literal.metadata_delete_literal(request) == {'key': 'visits'})
    for request in (variants[0] + ' Then delete Journal.', 'Do not ' + variants[0],
                    variants[0] + '\nAlso remove draft.', variants[0] + ' Ask me first.',
                    'If visits exists, ' + variants[0],
                    variants[0].replace('visits', '`visits'),
                    variants[0].replace('visits', 'visits`'),
                    variants[0].replace('visits', 'visits and draft'),
                    variants[0].replace('visits', 'authors[-1].role')):
        check('Metadata deletion declines incomplete or extra intent ' + request,
              literal.metadata_delete_literal(request) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_frontmatter', 'frontmatter_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='complete-metadata-delete', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-v4-20261204/atlas.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for request in variants:
            path = scratch(fixture); before = Path(path).read_bytes()
            with patch.object(plugin.safe_routed, '_run_read', wraps=plugin.safe_routed._run_read) as reader:
                adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + request)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check('Metadata deletion uses one actual keys read', reader.call_count == 1
                  and reader.call_args.args == ('keys', str(Path(path).resolve())))
            check('Metadata deletion prepares complete hash-bound request without writing',
                  state.spec is not None and state.spec.arguments({}) == {'key': 'visits'}
                  and state.spec.hash == hashlib.sha256(before).hexdigest()
                  and state.prepared_reply_only and Path(path).read_bytes() == before)
            value = json.loads(adapter.tool_execution('frontmatter_delete_target', args={},
                next_call=lambda args: adapter.execute('frontmatter_delete_target', args, **meta), **meta))
            check('Metadata deletion preserves every other byte', 'error' not in value
                  and Path(path).read_bytes() == before.replace(b'visits: 3\n', b''))
            check('Metadata deletion returns actual final-hash checker',
                  value.get('verification', {}).get('verified') is True
                  and value['verification']['report']['hash'] == value.get('hash'))
        # Purpose-built temporary file covers whole containers and nested paths.
        initial = (b'---\r\n# keep comment\r\nvisits: 3\r\nbuild:\r\n  target: mac # retain\r\n'
                   b'authors:\r\n  - role: editor\r\nflow: [one, two]\r\n---\r\n# Body\r\nUntouched.  \r\n')
        for key, removed in (
                ('visits', b'visits: 3\r\n'),
                ('build', b'build:\r\n  target: mac # retain\r\n'),
                ('build.target', b'  target: mac # retain\r\n'),
                ('authors[0]', b'  - role: editor\r\n'),
                ('authors[0].role', b'  - role: editor\r\n'),
                ('flow', b'flow: [one, two]\r\n')):
            path = scratch(fixture); Path(path).write_bytes(initial)
            prompt = f'In `{path}`: Delete frontmatter key `{key}`.'
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check('Metadata deletion resolves actual typed/container key ' + key,
                  state.spec is not None and state.spec.arguments({}) == {'key': key})
            result = json.loads(adapter.tool_execution('frontmatter_delete_target', args={},
                next_call=lambda args: adapter.execute('frontmatter_delete_target', args, **meta), **meta))
            if key == 'authors[0].role':
                check('Metadata deletion retains CLI refusal for a key on an item marker',
                      'deleting it alone would take the item marker with it' in result.get('error', '')
                      and Path(path).read_bytes() == initial)
            else:
                check('Metadata deletion preserves CRLF and unrelated bytes ' + key,
                      'error' not in result and Path(path).read_bytes() == initial.replace(removed, b''))
        path = scratch(fixture); before = Path(path).read_bytes()
        prompt = f'In `{path}`: ' + variants[0]
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check('Metadata deletion read denial precedes CLI', not invoke.called)
        for packet in ({'hash': 'invalid'}, {'hash': '0' * 64, 'frontmatter': {'keys': []}}):
            with patch.object(plugin.safe_routed, '_run_read', return_value=packet) as reader:
                adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
                check('Missing/invalid key inspection never falls back to another prepared route',
                      adapter._states[(meta['session_id'], meta['task_id'])].spec is None
                      and reader.call_count == 1)
        packet = plugin.safe_routed._run_read('keys', path)
        packet['frontmatter']['keys'] *= 2
        with patch.object(plugin.safe_routed, '_run_read', return_value=packet):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check('Duplicate key observations never prepare deletion',
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        with patch.object(plugin.safety, 'check_write', return_value='Approval required.'), patch.object(plugin.runner, 'invoke') as invoke:
            result = json.loads(adapter.execute('frontmatter_delete_target', {}, **meta))
            check('Metadata deletion still requires write authorization', 'error' in result
                  and not invoke.called and Path(path).read_bytes() == before)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 8})
        external = Path(path).read_bytes()
        result = json.loads(adapter.execute('frontmatter_delete_target', {}, **meta))
        check('Metadata deletion refuses stale file and preserves external change',
              result.get('stale') is True and Path(path).read_bytes() == external)
        for extra in (' Ask for approval before editing.', ' Also read Journal.'):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt + extra)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check('Metadata deletion cannot own appended intent ' + extra,
                  state.spec is None and not state.prepared_reply_only)
        for model in ('other', 'mellum21-thinking-q8', 'sensenova-loop-9b-q8'):
            adapter.pre_llm_call(**meta, model=model, user_message=prompt)
            check('Complete metadata deletion stays exact-model scoped ' + model,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)


def test_mellum_section_compound_binding():
    from unittest.mock import patch
    from incise import mellum_literal_plan as plans

    requests = [
        'Rename Beacon to Cove, then append "Review complete." to the renamed section. Preserve Dependencies.',
        'Rename "Beacon" to "Cove" and append "Review complete." to the renamed heading. Preserve "Dependencies".',
    ]
    for request in requests:
        check("Mellum owns the complete rename and append request " + request,
              plans.section_compound_literal(request) == {'section': 'Beacon', 'heading': 'Cove',
                  'text': 'Review complete.', 'preserved_child': 'Dependencies'})
    quoted = plans.section_compound_literal(
        'Rename "Projects > Draft" to "Final", then append "Read and then file." to the renamed section.')
    check("Mellum section compound respects quoted paths and conjunctions", quoted == {
        'section': 'Projects > Draft', 'heading': 'Final', 'text': 'Read and then file.'})
    for request in ('Do not ' + requests[0], requests[0] + ' Then delete Journal.',
                    requests[0] + '\nSet visits to 9.', requests[0] + ' Ask before editing.',
                    requests[0].replace('Cove', 'Cove > Child'),
                    requests[0].replace('Review complete.', ' Review complete.'),
                    requests[0].replace('Review complete.', 'First.\\nSecond.'),
                    'Rename Beacon to Cove, then append "Note." to Journal.'):
        check("Mellum section compound refuses partial or unsupported ownership " + request,
              plans.section_compound_literal(request) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_outline', 'section_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='section-compound', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-v4-20261204/atlas.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for request in requests:
            path = scratch(fixture)
            before = Path(path).read_bytes()
            prompt = f'In `{path}`: {request}'
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Mellum section compound binds both operations despite continuation wording",
                  state.spec is not None and state.spec.kind == 'literal-compound'
                  and state.prepared_reply_only and Path(path).read_bytes() == before)
            check("Mellum follow-up uses the observed parent's new complete address",
                  state.spec.arguments({}) == {'section': 'Personal Atlas > Projects > Beacon', 'heading': 'Cove'}
                  and state.spec.followups({}) == [{'operation': 'section-append', 'arguments': {
                      'section': 'Personal Atlas > Projects > Cove', 'text': 'Review complete.'}}])
            value = json.loads(adapter.tool_execution('literal_compound_target', args={},
                next_call=lambda args: adapter.execute('literal_compound_target', args, **meta), **meta))
            expected = before.replace(b'### Beacon\n', b'### Cove\n').replace(
                b'\n#### Dependencies\n', b'\nReview complete.\n\n#### Dependencies\n')
            check("Mellum rename and append preserve the complete child subtree and all other bytes",
                  'error' not in value and Path(path).read_bytes() == expected)
            check("Mellum section compound reports both real edits and final-hash check",
                  '2 operations' in value.get('description', '') and 'renamed' in value.get('description', '')
                  and value.get('verification', {}).get('verified') is True
                  and value['verification']['report']['hash'] == value.get('hash'))
        path = scratch(fixture)
        prompt = f'In `{path}`: {requests[0]}'
        before = Path(path).read_bytes()
        for request in (prompt.replace('Beacon', 'Missing'), prompt.replace('Beacon', 'Notes'),
                        prompt.replace('Cove', 'Notes'), prompt.replace('Cove', 'Beacon'),
                        prompt.replace('Preserve Dependencies', 'Preserve Missing')):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=request)
            check("Mellum unresolved section compound never falls through to a partial rename",
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None
                  and Path(path).read_bytes() == before)
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum section compound honors denied reads before CLI I/O", not invoke.called)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        original_invoke = plugin.runner.invoke
        edits = []
        def refuse_append(argv, timeout=30.0):
            if argv[0] in ('section-rename', 'section-append'):
                edits.append(argv[0])
            if argv[0] == 'section-append':
                return plugin.runner.EXIT_USAGE, {'ok': False, 'error': 'Injected append refusal.'}, ''
            return original_invoke(argv, timeout=timeout)
        with patch.object(plugin.runner, 'invoke', side_effect=refuse_append):
            value = json.loads(adapter.execute('literal_compound_target', {}, **meta))
        check("Mellum section follow-up refusal rolls back the actual rename exactly",
              'error' in value and edits == ['section-rename', 'section-append'] and Path(path).read_bytes() == before)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 8})
        external = Path(path).read_bytes()
        value = json.loads(adapter.execute('literal_compound_target', {}, **meta))
        check("Mellum section compound rejects stale input without altering external changes",
              value.get('stale') is True and Path(path).read_bytes() == external)
        for model in ('other', 'mellum21-thinking-q8'):
            adapter.pre_llm_call(**meta, model=model, user_message=prompt)
            check("Mellum section compound remains exact-model scoped " + model,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)


def test_mellum_ordered_row_addition():
    from unittest.mock import patch
    from incise import mellum_table

    request = 'Add this equipment entry at the end of Equipment: West dinghy, evening, Jules.'
    check('Mellum owns distinct comma-separated cells', mellum_table.literal_row_add(request) == {
        'heading': 'Equipment', 'values': ['West dinghy', 'evening', 'Jules']})
    check('Mellum row grammar is independent of fixture vocabulary', mellum_table.literal_row_add(
        'Add a supplier row at the end of Vendors: Paper depot, open, Ari Chen.') == {
        'heading': 'Vendors', 'values': ['Paper depot', 'open', 'Ari Chen']})
    for bad in ('Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
                request + '\nSet draft to true.', request.replace('evening', ''),
                request.replace('evening', '"a,b"'), request.replace('evening', 'bad | cell'),
                request.replace('Equipment:', 'Equipment if approved:'),
                request.replace('evening', 'active and then delete Notes')):
        check('Mellum row addition refuses partial intent ' + bad, mellum_table.literal_row_add(bad) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['table_edit', 'md_tables'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='ordered-addition', task_id='task', turn_id='turn')
    path = scratch('bench/synthetic/mellum-kb-independent3-v1-20261204/harbor.md')
    before = Path(path).read_bytes()
    prompt = f'In `{path}`: {request}'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        state = adapter._states[(meta['session_id'], meta['task_id'])]
        check('Mellum row preparation reads actual columns without editing', state.spec is not None
              and state.spec.arguments({}) == {'table': {'heading': 'Harbor notebook > Equipment', 'ordinal': 0},
                  'values': ['West dinghy', 'evening', 'Jules']} and Path(path).read_bytes() == before)
        value = json.loads(adapter.tool_execution('table_add_row_target', args={},
            next_call=lambda args: adapter.execute('table_add_row_target', args, **meta), **meta))
        check('Mellum ordered row changes only the requested row bytes', 'error' not in value
              and Path(path).read_bytes() == before.replace(b'| Quay cart | late | Imani |\n',
                  b'| Quay cart | late | Imani |\n| West dinghy | evening | Jules |\n'))
        check('Mellum row retains actual final-hash check', value.get('verification', {}).get('verified') is True
              and value['verification']['report']['hash'] == value.get('hash'))
        for model, text in [('other', prompt), ('mellum21-thinking-q8', prompt),
                            ('mellum21-instruct-q8', prompt.replace(', evening, Jules', ', Jules')),
                            ('mellum21-instruct-q8', prompt + ' Ask me before editing.')]:
            adapter.pre_llm_call(**meta, model=model, user_message=text)
            check('Mellum row declines wrong scope or incomplete columns ' + model + text,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 99})
        external = Path(path).read_bytes()
        stale = json.loads(adapter.execute('table_add_row_target', {}, **meta))
        check('Mellum row guards against intervening edits', stale.get('stale') is True
              and Path(path).read_bytes() == external)


def test_mellum_named_row_addition():
    from unittest.mock import patch
    from incise import mellum_table, mellum_workflow

    request = 'Append a Materials row with Material Cotton tape, Quantity 4 spools, Location Shelf B, and Owner Noor.'
    check('Mellum owns complete column-labelled row addition', mellum_table.literal_row_add(request) == {
        'heading': 'Materials', 'named_cells': ['Material Cotton tape', 'Quantity 4 spools', 'Location Shelf B', 'Owner Noor']})
    for bad in ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
                request + '\nSet ready to true.', request.replace('Shelf B', 'bad | cell'),
                request.replace('Materials row', 'Materials if approved row'),
                request.replace('4 spools', ''), request.replace('Shelf B', '"a,b"')]:
        check('Named row addition declines partial or unsafe intent ' + bad,
              mellum_table.literal_row_add(bad) is None)
    check('Named row request refuses section-family detour', 'table_edit' in mellum_workflow.argument_remedy(
        request, 'section_edit', {'action': 'append', 'text': '| Cotton tape | 4 spools | Shelf B | Noor |'}))
    check('Existing positional row syntax also refuses orphan-row section append',
          'table_edit' in mellum_workflow.argument_remedy(
              'Add this equipment entry at the end of Equipment: West dinghy, evening, Jules.',
              'section_edit', {'action': 'append'}))
    check('Ordinary section prose append remains available', mellum_workflow.argument_remedy(
        'Append "A row with new information is pending." to Journal.', 'section_edit', {'action': 'append'}) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['table_edit', 'md_tables', 'section_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='named-row-addition', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-independent4-v1-20261204/studio.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        path = scratch(fixture)
        before = Path(path).read_bytes()
        with patch.object(plugin.safe_routed, '_run_read', wraps=plugin.safe_routed._run_read) as reads:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {request}')
        spec = adapter._states[(meta['session_id'], meta['task_id'])].spec
        check('Named row binds actual columns without editing', spec is not None
              and [call.args[0] for call in reads.call_args_list] == ['tables']
              and Path(path).read_bytes() == before and spec.arguments({}) == {
                  'table': {'heading': 'Studio notebook > Materials', 'ordinal': 0},
                  'values': ['Cotton tape', '4 spools', 'Shelf B', 'Noor']})
        bad = {'path': path, 'action': 'append', 'section': {'heading': 'Materials'},
               'text': '| Cotton tape | 4 spools | Shelf B | Noor |'}
        dispatched = []
        blocked = adapter.pre_tool_call('section_edit', args=bad, **meta)
        refused = json.loads(adapter.tool_execution('section_edit', args=bad,
            next_call=lambda values: dispatched.append(values), **meta))
        check('Named row blocks orphan-row section append at both boundaries',
              blocked and blocked['action'] == 'block' and refused.get('error')
              and not dispatched and Path(path).read_bytes() == before)
        result = json.loads(adapter.tool_execution('table_add_row_target', args={},
            next_call=lambda values: adapter.execute('table_add_row_target', values, **meta), **meta))
        expected = before.replace(b'| Old wax | 1 block | Cupboard | Rae |\n',
            b'| Old wax | 1 block | Cupboard | Rae |\n| Cotton tape | 4 spools | Shelf B | Noor |\n')
        check('Named row appends inside table with all other bytes preserved', Path(path).read_bytes() == expected)
        check('Named row returns actual final-hash checker', result.get('verification', {}).get('verified')
              and result['verification']['report']['hash'] == result['hash'])
        packet = plugin.runner.invoke(['rows', path, '--args', json.dumps({'table': {'heading': 'Materials'}})])[1]
        check('Actual table reader recognizes added row as fourth table member',
              packet.get('rows', {}).get('total') == 4
              and packet['rows']['rows'][-1] == ['Cotton tape', '4 spools', 'Shelf B', 'Noor'])
        for wording in [request.replace('Materials row', 'Missing row'),
                        request.replace('Quantity 4 spools, ', ''),
                        request.replace('Owner Noor', 'Unknown Noor'),
                        request.replace('Owner Noor', 'Quantity Noor')]:
            path = scratch(fixture)
            before = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {wording}')
            check('Named row refuses missing unknown duplicate or incomplete columns ' + wording,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None
                  and Path(path).read_bytes() == before)
            check('Unprepared named row still blocks section-family bypass ' + wording,
                  adapter.pre_tool_call('section_edit', args={'path': path, 'action': 'append'}, **meta)['action'] == 'block')
        path = scratch(fixture)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {request}')
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'external', 'value': 'keep'})
        external = Path(path).read_bytes()
        refused = json.loads(adapter.execute('table_add_row_target', {}, **meta))
        check('Named row stale refusal preserves external changes', refused.get('stale') is True
              and Path(path).read_bytes() == external)
        with tempfile.TemporaryDirectory(prefix='incise-named-row-') as directory:
            path = str(Path(directory) / 'supplies.md')
            document = '# Supply log\n\n## Inventory\n\n| Handler | Units | Item |\n| --- | --- | --- |\n| Uma | 2 | Glue |\n\n## Notes\n\nRetain this.\n'
            Path(path).write_text(document)
            wording = 'Add an Inventory row with Item Canvas cord, Handler Rafi, and Units 7 packs.'
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {wording}')
            spec = adapter._states[(meta['session_id'], meta['task_id'])].spec
            check('Named row maps different labels into actual inspected column order',
                  spec is not None and spec.arguments({})['values'] == ['Rafi', '7 packs', 'Canvas cord'])
            adapter.execute('table_add_row_target', {}, **meta)
            check('Independent named row preserves exact document and row membership',
                  Path(path).read_text() == document.replace('| Uma | 2 | Glue |\n',
                      '| Uma | 2 | Glue |\n| Rafi | 7 packs | Canvas cord |\n'))
            ambiguous = '# Log\n\n## Inventory\n\n| Owner | Owner name |\n| --- | --- |\n| A | B |\n'
            Path(path).write_text(ambiguous)
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: '
                'Append an Inventory row with Owner Rafi, and Owner name Uma.')
            check('Named row refuses ambiguous overlapping column-label prefixes',
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None
                  and Path(path).read_text() == ambiguous)


def test_mellum_entry_cell_binding():
    from unittest.mock import patch
    from incise import mellum_table

    request = 'Change the Custodian of the "East | West" equipment entry to Inez without altering its label or other cells.'
    check('Mellum owns full entry-labelled cell preservation', mellum_table.literal_assignment(request) == {
        'table': None, 'column': 'Custodian', 'label': 'East | West', 'value': 'Inez',
        'identity': 'equipment', 'preserve_label': True, 'entry_identity': True})
    for bad in ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
                request + '\nSet ready to true.', request.replace('Inez without', 'Inez or Omar without'),
                request.replace('Custodian of', 'Custodian if approved of'), request.replace('"East | West"', '""'),
                request.replace('Inez without', '"bad | cell" without'),
                request.replace('other cells.', 'other cells and report the budget.')]:
        check('Entry-labelled cell declines partial or unsafe intent ' + bad,
              mellum_table.literal_assignment(bad) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_tables', 'table_get', 'table_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='entry-cell', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-independent5-v1-20261204/journal.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        path = scratch(fixture)
        before = Path(path).read_bytes()
        with patch.object(plugin.safe_routed, '_run_read', wraps=plugin.safe_routed._run_read) as reads:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {request}')
        spec = adapter._states[(meta['session_id'], meta['task_id'])].spec
        check('Entry cell resolves actual heading and naming column without editing', spec is not None
              and [call.args[0] for call in reads.call_args_list] == ['tables', 'rows']
              and Path(path).read_bytes() == before and spec.arguments({}) == {
                  'table': {'heading': 'Wetland field journal > Equipment loans', 'ordinal': 0},
                  'where': {'Asset': 'East \\| West'}, 'column': 'Custodian', 'value': 'Inez'})
        result = json.loads(adapter.tool_execution('table_update_cell_target', args={},
            next_call=lambda values: adapter.execute('table_update_cell_target', values, **meta), **meta))
        check('Entry cell preserves exact escaped label and all other document bytes',
              Path(path).read_bytes() == before.replace(b'| East \\| West | Teo | 4 | cupboard |',
                  b'| East \\| West | Inez | 4 | cupboard |'))
        check('Entry cell returns actual final-hash verification', result.get('verification', {}).get('verified')
              and result['verification']['report']['hash'] == result['hash'])
        for wording in [request.replace('Custodian of', 'Missing of'), request.replace('equipment entry', 'observer entry'),
                        request.replace('Custodian of', 'Asset of')]:
            path = scratch(fixture)
            before = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {wording}')
            check('Entry cell refuses missing output wrong heading or identity replacement ' + wording,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None
                  and Path(path).read_bytes() == before)
        path = scratch(fixture)
        prompt = f'In `{path}`: {request}'
        original = plugin.safe_routed._run_read
        def drifted(operation, file, args=None):
            packet = original(operation, file, args)
            return {**packet, 'hash': '0' * 64} if packet and operation == 'rows' else packet
        with patch.object(plugin.safe_routed, '_run_read', side_effect=drifted):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check('Entry cell rejects mixed catalogue and row hashes',
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'external', 'value': 'keep'})
        external = Path(path).read_bytes()
        refused = json.loads(adapter.execute('table_update_cell_target', {}, **meta))
        check('Entry cell stale refusal preserves external changes',
              refused.get('stale') is True and Path(path).read_bytes() == external)
        for model in ['other', 'mellum21-thinking-q8']:
            adapter.pre_llm_call(**meta, model=model, user_message=prompt)
            check('Entry cell remains exact-model scoped ' + model,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        with tempfile.TemporaryDirectory(prefix='incise-entry-columns-') as directory:
            wording = 'Change Lead of "Blue | Green" site entry to Ada without changing its name or any other cells.'
            examples = [
                ('## Sites\n\n| Name | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n', True),
                ('## Sites\n\n| Name | Lead |\n| --- | --- |\n| Other | Blue \\| Green |\n', False),
                ('## Sites\n\n| Name | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n| Blue \\| Green | Jo |\n', False),
                ('## Sites\n\n| Name | Label | Lead |\n| --- | --- | --- |\n| Blue \\| Green | Other | Eli |\n', False),
                ('## Observers\n\n| Name | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n', False),
            ]
            for index, (body, succeeds) in enumerate(examples):
                path = str(Path(directory) / f'case-{index}.md')
                before = '# Field log\n\n' + body
                Path(path).write_text(before)
                adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {wording}')
                spec = adapter._states[(meta['session_id'], meta['task_id'])].spec
                check('Entry cell resolves independent names or refuses misleading schema ' + str(index),
                      (spec is not None) == succeeds and Path(path).read_text() == before)
                if spec:
                    adapter.execute('table_update_cell_target', {}, **meta)
                    check('Independent entry cell preserves all source bytes outside requested value',
                          Path(path).read_text() == before.replace('| Blue \\| Green | Eli |', '| Blue \\| Green | Ada |'))


def test_mellum_literal_table_source():
    from unittest.mock import patch
    from incise import mellum_table

    check("Mellum literal cell parser keeps the complete human request", mellum_table.literal_cell(
        'In `office.md`: In the Supplies table, change Progress for "Paper | toner" to "ordered". Keep its title and owner.') == {
        'table': 'Supplies', 'column': 'Progress', 'label': 'Paper | toner', 'value': 'ordered'})
    for prompt in ('In Supplies table, change Progress for "Paper" to "new | cell".',
                   'In Supplies table, change Progress for "Paper" to "ordered". Then delete Notes.',
                   'In Supplies table, change Progress for "Paper" to "ordered". Keep Progress unchanged.',
                   'In Supplies table, change Progress for "Paper" to "ordered". Keep title and also rename Notes.',
                   'In Supplies table, change Progress for "Paper" to "new\\ncell".'):
        check("Mellum literal cell refuses unsafe or partial source request " + prompt,
              mellum_table.literal_cell(prompt) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['table_edit', 'table_get', 'md_tables'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='literal-cell', task_id='task', turn_id='turn')
    path = scratch('bench/synthetic/mellum-kb-v4-20261204/atlas.md')
    prompt = f'In `{path}`: In the Reading table, change the Status for "Maps | trails" to "finished". Keep its title and owner.'
    before = Path(path).read_bytes()
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        state = adapter._states[(meta['session_id'], meta['task_id'])]
        check("Mellum literal cell preparation leaves file unchanged", Path(path).read_bytes() == before)
        check("Mellum literal cell copies the actual stored source selector", state.spec is not None
              and state.spec.arguments({}) == {'table': {'heading': 'Personal Atlas > Reading', 'ordinal': 0},
                  'where': {'Book': 'Maps \\| trails'}, 'column': 'Status', 'value': 'finished'})
        refused = call('table_edit', {'path': path, 'action': 'update-cell', 'table': {'heading': 'Personal Atlas > Reading'},
                                     'where': {'Book': 'Maps | trails'}, 'column': 'Status', 'value': 'finished'})
        check("Mellum does not silently escape caller source selectors", 'contains a `|`' in refused.get('error', '')
              and Path(path).read_bytes() == before)
        result = json.loads(adapter.tool_execution('table_update_cell_target', args={},
            next_call=lambda args: adapter.execute('table_update_cell_target', args, **meta), **meta))
        check("Mellum bound cell update changes only requested cell", 'error' not in result
              and Path(path).read_bytes() == before.replace(b'| Maps \\| trails | reading | Jo |', b'| Maps \\| trails | finished | Jo |'))
        check("Mellum bound cell result has actual final-hash check", result.get('verification', {}).get('verified') is True
              and result['verification']['report']['hash'] == result.get('hash'))
        ambiguous = prompt.replace('Maps | trails', 'Mina')
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=ambiguous)
        check("Mellum ambiguous displayed identity does not bind", adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        original_read = plugin.safe_routed._run_read
        def drifted_read(operation, path, args=None):
            p = original_read(operation, path, args)
            return {**p, 'hash': '0' * 64} if p and operation == 'rows' else p
        with patch.object(plugin.safe_routed, '_run_read', side_effect=drifted_read):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum mismatched table/row snapshot does not bind", adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum cell preparation honors denied reads before CLI I/O", not invoke.called)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt.replace('finished', 'queued'))
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 9})
        external = Path(path).read_bytes()
        checked = plugin.runner.invoke(['check', path])[1]
        stale = json.loads(adapter.execute('table_update_cell_target', {}, **meta))
        check("Mellum cell stale guard preserves external mutation", stale.get('stale') is True
              and Path(path).read_bytes() == external and checked.get('hash') is not None)


def test_mellum_named_row_assignment():
    from unittest.mock import patch
    from incise import mellum_table

    identity_first = 'For the material named "Black | White", set Owner to Noor. Preserve the material name and the rest of the row.'
    check('Mellum owns identity-first cell assignment', mellum_table.literal_assignment(identity_first) == {
        'table': None, 'column': 'Owner', 'label': 'Black | White', 'value': 'Noor', 'identity': 'material', 'preserve_label': True})
    check('Mellum identity-first grammar is vocabulary independent', mellum_table.literal_assignment(
        'For supplier named "Paper | toner", update "Responsible person" to "Ari Chen".') == {
        'table': None, 'column': 'Responsible person', 'label': 'Paper | toner', 'value': 'Ari Chen', 'identity': 'supplier', 'preserve_label': False})
    for bad in ('Do not ' + identity_first, 'If approved, ' + identity_first,
                identity_first + ' Then delete Notes.', identity_first + '\nSet draft to true.',
                identity_first.replace('Owner to', 'Owner if approved to'),
                identity_first.replace('Noor.', 'Noor and Ari.'), identity_first.replace('Noor.', '"bad | cell".'),
                identity_first.replace('Noor.', '"Noor\\nAri".'), identity_first.replace('"Black | White"', '""'),
                identity_first.replace('"Black | White"', '"Black\\nWhite"'),
                identity_first.replace('Preserve the material name', 'Preserve the supplier name'),
                identity_first.replace('the rest of the row.', 'the rest of the row and report the budget.'),
                identity_first.replace('Noor.', 'Noor to Ari.'), identity_first.replace('Noor.', 'Noor except weekends.')):
        check('Mellum identity-first assignment owns all instructions ' + bad,
              mellum_table.literal_assignment(bad) is None)

    request = 'Assign Ada as Lead for the site named "Blue | Green". Keep the literal pipe in the site name.'
    check("Mellum owns a complete assignment without guessing a table name",
          mellum_table.literal_assignment(request) == {
              'table': None, 'column': 'Lead', 'label': 'Blue | Green', 'value': 'Ada', 'identity': 'site', 'preserve_label': True})
    check("Mellum assignment vocabulary is independent of the observed fixture",
          mellum_table.literal_assignment('Assign "Ari Chen" as "Responsible person" for the supplier named "Paper | toner".') == {
              'table': None, 'column': 'Responsible person', 'label': 'Paper | toner', 'value': 'Ari Chen', 'identity': 'supplier', 'preserve_label': False})
    for prompt in ('Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
                   request + '\nSet visits to 9.', request.replace('Ada as', 'Ada and Eli as'),
                   request.replace('Lead for', 'Lead if approved for'),
                   request.replace('Ada as', 'Ada as Deputy as'),
                   request.replace('Ada as', '"new | value" as'),
                   request.replace('"Blue | Green"', '"Blue\\nGreen"'),
                   request.replace('"Blue | Green"', '""'),
                   request.replace('Ada as', '"Ada\\nEli" as'),
                   request.replace('site name.', 'site name. Also report the budget.')):
        check("Mellum refuses partial or conditional named assignment " + prompt,
              mellum_table.literal_assignment(prompt) is None)

    document = '# Notebook\n\n## Roster\n\n| Name | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n| South pier | Noor |\n'
    def fresh(text=document):
        path = Path(tempfile.mkdtemp(prefix='incise-named-assignment-')) / 'note.md'
        path.write_text(text)
        return path

    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['table_edit', 'table_get', 'md_tables'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='named-assignment', task_id='task', turn_id='turn')
    def prepare(path, wording=request, model='mellum21-instruct-q8'):
        adapter.pre_llm_call(**meta, model=model, user_message=f'In `{path}`: {wording}')
        return adapter._states[(meta['session_id'], meta['task_id'])].spec

    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        named_doc = '# Notebook\n\n## Supplies\n\n| Material | Quantity | Owner |\n| --- | --- | --- |\n| Black \\| White | 2 cones | Dev |\n'
        named = fresh(named_doc)
        named_spec = prepare(named, identity_first)
        check('Mellum identity-first request copies inspected stored selector', named_spec is not None
              and named_spec.arguments({}) == {'table': {'heading': 'Notebook > Supplies', 'ordinal': 0},
                  'where': {'Material': 'Black \\| White'}, 'column': 'Owner', 'value': 'Noor'})
        named_result = json.loads(adapter.tool_execution('table_update_cell_target', args={},
            next_call=lambda args: adapter.execute('table_update_cell_target', args, **meta), **meta))
        check('Mellum identity-first guarded mutation preserves the complete row', not named_result.get('error')
              and named.read_text() == named_doc.replace('2 cones | Dev', '2 cones | Noor'))
        check('Mellum identity-first mutation has real final-hash check', named_result.get('verification', {}).get('verified') is True
              and named_result['verification']['report']['hash'] == named_result.get('hash'))
        for wording, reason in ((identity_first.replace('set Owner', 'set Material'), 'preserved identity'),
                                (identity_first + ' Ask for approval first.', 'additional approval instruction')):
            declined = fresh(named_doc)
            check('Mellum identity-first declines ' + reason, prepare(declined, wording) is None
                  and declined.read_text() == named_doc)
        path = fresh()
        before = path.read_bytes()
        spec = prepare(path)
        check("Mellum globally unique row resolves actual heading and stored escaped selector",
              spec is not None and spec.arguments({}) == {
                  'table': {'heading': 'Notebook > Roster', 'ordinal': 0},
                  'where': {'Name': 'Blue \\| Green'}, 'column': 'Lead', 'value': 'Ada'}
              and path.read_bytes() == before)
        dispatched = []
        blocked = json.loads(adapter.tool_execution('patch', args={'path': str(path), 'patch': 'irrelevant'},
            next_call=lambda args: dispatched.append(args), **meta))
        check("Mellum owned row assignment blocks raw patch before dispatch", blocked.get('error') and not dispatched)
        refused = call('table_edit', {'path': str(path), 'action': 'update-cell',
            'table': {'heading': 'Notebook > Roster'}, 'where': {'Name': 'Blue | Green'}, 'column': 'Lead', 'value': 'Ada'})
        check("Mellum assignment still refuses invalid caller-supplied source selector",
              'contains a `|`' in refused.get('error', '') and path.read_bytes() == before)
        result = json.loads(adapter.tool_execution('table_update_cell_target', args={},
            next_call=lambda args: adapter.execute('table_update_cell_target', args, **meta), **meta))
        check("Mellum assignment changes exactly one cell and preserves escaped identity",
              not result.get('error') and path.read_bytes() == before.replace(b'Green | Eli', b'Green | Ada'))
        check("Mellum assignment carries actual final-hash child checker",
              result.get('verification', {}).get('verified') is True
              and result['verification']['report']['hash'] == result.get('hash'))
        for text, reason in ((document + '\n## Other\n\n| Name | Lead |\n| --- | --- |\n| Blue \\| Green | Jo |\n', 'cross-table ambiguity'),
                             (document.replace('| South pier | Noor |', '| Blue \\| Green | Noor |'), 'duplicate rows'),
                             (document.replace('South pier', 'Blue \\| Green').replace('| Noor |', '| Blue \\| Green |'), 'repeated identity cells'),
                             (document.replace('Blue \\| Green', 'Missing'), 'absent label'),
                             (document.replace('Lead', 'Owner'), 'absent column')):
            target = fresh(text)
            original = target.read_bytes()
            check("Mellum assignment declines " + reason,
                  prepare(target) is None and target.read_bytes() == original)
        unrelated = fresh(document + '\n## Elsewhere\n\n| Name | Owner |\n| --- | --- |\n| Blue \\| Green | Someone |\n')
        check("Mellum assignment excludes tables without requested output column", prepare(unrelated) is not None)
        for body, reason in (
                ('| Site | Window | Lead |\n| --- | --- | --- |\n| Other place | Blue \\| Green | Eli |\n', 'unrelated Window value'),
                ('| Site | Name | Lead |\n| --- | --- | --- |\n| Blue \\| Green | Other name | Eli |\n', 'ambiguous naming captions'),
                ('| Code | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n', 'unknown naming caption')):
            target = fresh('# Notebook\n\n## Roster\n\n' + body)
            check("Mellum assignment refuses " + reason, prepare(target) is None)
            valid = '| Site | Lead |\n| --- | --- |\n| Blue \\| Green | Eli |\n'
            target = fresh('# Notebook\n\n## Roster\n\n' + body + '\n## Other\n\n' + valid)
            check("Mellum assignment cannot ignore another uncertain matching table " + reason,
                  prepare(target) is None if reason != 'unrelated Window value' else prepare(target) is not None)
        target = fresh()
        check("Mellum literal-pipe preservation rejects changing the identity column",
              prepare(target, request.replace('as Lead', 'as Name')) is None)
        original_read = plugin.safe_routed._run_read
        def drifted(operation, path, args=None):
            value = original_read(operation, path, args)
            return {**value, 'hash': '0' * 64} if value and operation == 'rows' else value
        with patch.object(plugin.safe_routed, '_run_read', side_effect=drifted):
            check("Mellum assignment rejects mixed table/row hashes", prepare(target) is None)
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            prepare(target)
            check("Mellum assignment checks read permission before CLI I/O", not invoke.called)
        prepare(target)
        with patch.object(plugin.safety, 'check_write', return_value='Approval required.'), patch.object(plugin.runner, 'invoke') as invoke:
            value = json.loads(adapter.execute('table_update_cell_target', {}, **meta))
            check("Mellum assignment honors write approval before mutation", value.get('error') and not invoke.called)
        call('frontmatter_edit', {'path': str(target), 'action': 'set', 'key': 'external', 'value': 1})
        external = target.read_bytes()
        value = json.loads(adapter.execute('table_update_cell_target', {}, **meta))
        check("Mellum assignment stale guard preserves intervening external changes",
              value.get('stale') is True and target.read_bytes() == external)
        for model in ('other', 'mellum21-thinking-q8'):
            check("Mellum assignment remains exact-model scoped " + model, prepare(target, model=model) is None)


def test_mellum_scoped_row_and_task_forms():
    from unittest.mock import patch
    from incise import mellum_table, mellum_literal_plan

    row_request = 'For the South pier row in Sites, replace its Window cell with "sunrise" and retain the rest.'
    check("Mellum owns the complete observed scoped replacement", mellum_table.literal_row_cell(row_request) == {
        'table': 'Sites', 'column': 'Window', 'label': 'South pier', 'value': 'sunrise'})
    check("Mellum scoped replacement is independent of fixture vocabulary", mellum_table.literal_row_cell(
        'For "Paper | toner" row in "Office > Supplies", replace the "Lead owner" cell with "Ari" and preserve the rest.') == {
        'table': 'Office > Supplies', 'column': 'Lead owner', 'label': 'Paper | toner', 'value': 'Ari'})
    unchecked = 'Change Calibrate scale back to unchecked in Errands, keeping every task in its current position.'
    removal = 'Drop the Label jars task only. Preserve the rest of Errands.'
    check("Mellum owns explicit false before model argument selection", mellum_literal_plan.atomic_literal(unchecked) == {
        'kind': 'set-checked', 'list': 'Errands', 'item': 'Calibrate scale', 'checked': False})
    check("Mellum owns leaf removal without a checkbox mutation", mellum_literal_plan.atomic_literal(removal) == {
        'kind': 'remove-task', 'list': 'Errands', 'item': 'Label jars'})
    for original, parse in ((row_request, mellum_table.literal_row_cell),
                            (unchecked, mellum_literal_plan.atomic_literal), (removal, mellum_literal_plan.atomic_literal)):
        for bad in ('Do not ' + original, 'If approved, ' + original,
                    original + ' Then delete Archive.', original + '\nSet revision to 7.'):
            check("Mellum complete row/task parser refuses partial intent " + bad, parse(bad) is None)
    for bad in (row_request.replace('South pier', 'South pier if approved'),
                row_request.replace('Sites,', 'Sites if approved,'),
                row_request.replace('"sunrise"', '"bad | cell"')):
        check("Mellum row replacement refuses unsafe arguments " + bad, mellum_table.literal_row_cell(bad) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['table_edit', 'list_edit', 'md_tables', 'md_lists'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='scoped-row-task', task_id='task', turn_id='turn')
    cases = [(row_request, 'table_update_cell_target', 'table-update-cell', b'| South pier | dawn | Noor |', b'| South pier | sunrise | Noor |'),
             (unchecked, 'list_set_checked_target', 'list-set-checked', b'[x] Calibrate scale', b'[ ] Calibrate scale'),
             (removal, 'list_remove_target', 'list-remove-item', b'  - [ ] Label jars\n', b'')]
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for request, tool, operation, old, new in cases:
            path = scratch('bench/synthetic/mellum-kb-independent2-20261204/commons.md')
            before = Path(path).read_bytes()
            prompt = f'In `{path}`: {request}'
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Mellum row/task binding resolves complete operation " + operation,
                  state.spec is not None and state.spec.operation == operation and state.spec.schema['name'] == tool
                  and Path(path).read_bytes() == before)
            dispatched = []
            blocked = json.loads(adapter.tool_execution('patch', args={'path': path, 'patch': 'irrelevant'},
                next_call=lambda args: dispatched.append(args), **meta))
            check("Mellum prepared row/task blocks raw fallback " + operation, blocked.get('error') and not dispatched)
            value = json.loads(adapter.tool_execution(tool, args={},
                next_call=lambda args: adapter.execute(tool, args, **meta), **meta))
            check("Mellum prepared row/task changes only requested bytes " + operation,
                  'error' not in value and Path(path).read_bytes() == before.replace(old, new))
            check("Mellum prepared row/task retains real final-hash checker " + operation,
                  value.get('verification', {}).get('verified') is True
                  and value['verification']['report']['hash'] == value.get('hash'))
        for request in (removal.replace('Label jars', 'Collect samples'),
                        row_request.replace('South pier', 'Missing'), unchecked.replace('Calibrate scale', 'Missing')):
            path = scratch('bench/synthetic/mellum-kb-independent2-20261204/commons.md')
            before = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {request}')
            check("Mellum row/task declines non-leaf or missing target " + request,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None and Path(path).read_bytes() == before)


def test_mellum_same_row_compound():
    from unittest.mock import patch
    from incise import mellum_table

    request = 'In Reading, set the Status of "Tide pools" to "reading" and its Owner to "Lee". Preserve every other cell.'
    check("Mellum owns the complete observed two-cell request", mellum_table.literal_cells(request) == {
        'table': 'Reading', 'label': 'Tide pools', 'updates': [
            {'column': 'Status', 'value': 'reading'}, {'column': 'Owner', 'value': 'Lee'}]})
    renamed = 'In the "Inventory" table, update "State" for "Paper | toner" to "ordered" and the "Assignee" to "Ari". Keep all other cells unchanged.'
    check("Mellum two-cell ownership is independent of fixture vocabulary", mellum_table.literal_cells(renamed) == {
        'table': 'Inventory', 'label': 'Paper | toner', 'updates': [
            {'column': 'State', 'value': 'ordered'}, {'column': 'Assignee', 'value': 'Ari'}]})
    for bad in (request + ' Then delete Journal.', 'Do not ' + request,
                request + ' Ask for approval.', 'If approved, ' + request,
                request.replace(' and its ', ' then set its '),
                request.replace('its Owner', 'its status'),
                request.replace('"Lee"', '"bad | cell"'),
                request.replace('"Lee"', '"bad\\ncell"'),
                request.replace('"Tide pools"', '""'),
                request.replace('Reading,', 'Reading if approved,'),
                request.replace('"Lee"', 'null'), request + '\nSet visits to 2.'):
        check("Mellum two-cell parser refuses partial or unsafe ownership " + bad,
              mellum_table.literal_cells(bad) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['table_edit', 'table_get', 'md_tables'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='same-row-compound', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-v4-20261204/atlas.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for wording, old, new in (
                (request, b'| Tide pools | queued | Mina |', b'| Tide pools | reading | Lee |'),
                (request.replace('Tide pools', 'Maps | trails'),
                 b'| Maps \\| trails | reading | Jo |', b'| Maps \\| trails | reading | Lee |'),
                ('In Reading, set the Book of "Tide pools" to ' + json.dumps('Maps \\| trails') + ' and its Owner to "Ari".',
                 b'| Tide pools | queued | Mina |', b'| Maps \\| trails | queued | Ari |'),
                ('In Reading, change the Status for "Tide pools" to "queued" and the Owner to "Mina".',
                 b'| Tide pools | queued | Mina |', b'| Tide pools | queued | Mina |')):
            path = scratch(fixture)
            before = Path(path).read_bytes()
            prompt = f'In `{path}`: {wording}'
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Mellum two-cell preparation owns both updates without writing " + wording,
                  state.spec is not None and state.spec.kind == 'literal-compound'
                  and state.prepared_reply_only and Path(path).read_bytes() == before)
            if state.spec is None:
                continue
            dispatched = []
            blocked = json.loads(adapter.tool_execution('patch', args={'path': path, 'patch': 'irrelevant'},
                next_call=lambda args: dispatched.append(args), **meta))
            check("Mellum two-cell preparation blocks the captured raw-patch detour",
                  blocked.get('error') and not dispatched and Path(path).read_bytes() == before)
            result = json.loads(adapter.tool_execution('literal_compound_target', args={},
                next_call=lambda args: adapter.execute('literal_compound_target', args, **meta), **meta))
            check("Mellum compound cell updates preserve the entire document " + wording,
                  'error' not in result and Path(path).read_bytes() == before.replace(old, new))
            if old != new:
                check("Mellum compound cell result retains actual final-hash checker",
                      result.get('verification', {}).get('verified') is True
                      and result['verification']['report']['hash'] == result.get('hash'))
            else:
                checked = plugin.runner.invoke(['check', path])[1]
                check("Mellum unchanged compound returns the actual unchanged file hash",
                      checked.get('hash') == result.get('hash'))
            check("Mellum compound reports real aggregate change state",
                  result.get('changed') == (old != new))
        path = scratch(fixture)
        before = Path(path).read_bytes()
        prompt = f'In `{path}`: {request}'
        for bad in (prompt.replace('Tide pools', 'Mina'), prompt.replace('Tide pools', 'Missing'),
                    prompt.replace('its Owner', 'its Missing'), prompt.replace('Reading,', 'Missing,')):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=bad)
            check("Mellum unresolved two-cell request never binds only one assignment",
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None
                  and Path(path).read_bytes() == before)
        original_read = plugin.safe_routed._run_read
        def drifted(operation, path, args=None):
            packet = original_read(operation, path, args)
            return {**packet, 'hash': '0' * 64} if packet and operation == 'rows' else packet
        with patch.object(plugin.safe_routed, '_run_read', side_effect=drifted):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum two-cell preparation rejects mixed input hashes",
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum denied two-cell read performs no CLI I/O", not invoke.called)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        with patch.object(plugin.safety, 'check_write', return_value='Approval required.'), patch.object(plugin.runner, 'invoke') as invoke:
            result = json.loads(adapter.execute('literal_compound_target', {}, **meta))
            check("Mellum compound honors write approval before either edit",
                  result.get('error') and not invoke.called and Path(path).read_bytes() == before)
        real_invoke = plugin.runner.invoke
        edits = []
        def refuse_second(argv, timeout=30.0):
            if argv[0] == 'table-update-cell':
                edits.append(argv)
                if len(edits) == 2:
                    return plugin.runner.EXIT_USAGE, {'ok': False, 'error': 'Injected second-cell refusal.'}, ''
            return real_invoke(argv, timeout=timeout)
        with patch.object(plugin.runner, 'invoke', side_effect=refuse_second):
            result = json.loads(adapter.execute('literal_compound_target', {}, **meta))
        check("Mellum second-cell refusal rolls back the first actual edit exactly",
              result.get('error') and len(edits) == 2 and Path(path).read_bytes() == before)
        check("Mellum second cell uses the first write's hash guard",
              len(edits) == 2 and '--if-match' in edits[0] and '--if-match' in edits[1]
              and edits[0][-1] != edits[1][-1])
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        edits.clear()
        external = []
        def refuse_after_external(argv, timeout=30.0):
            if argv[0] == 'table-update-cell':
                edits.append(argv)
                if len(edits) == 2:
                    real_invoke(['frontmatter-set', path, '--args', json.dumps({'key': 'visits', 'value': 8})])
                    external.append(Path(path).read_bytes())
                    return plugin.runner.EXIT_USAGE, {'ok': False, 'error': 'Injected second-cell refusal.'}, ''
            return real_invoke(argv, timeout=timeout)
        with patch.object(plugin.runner, 'invoke', side_effect=refuse_after_external):
            result = json.loads(adapter.execute('literal_compound_target', {}, **meta))
        check("Mellum refused second cell preserves a concurrent external edit and reports partial progress",
              result.get('partialProgress') is True and len(external) == 1
              and Path(path).read_bytes() == external[0]
              and b'| Tide pools | reading | Mina |' in external[0])
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 9})
        external = Path(path).read_bytes()
        result = json.loads(adapter.execute('literal_compound_target', {}, **meta))
        check("Mellum stale two-cell input preserves external changes",
              result.get('stale') is True and Path(path).read_bytes() == external)
        for model in ('other', 'mellum21-thinking-q8'):
            adapter.pre_llm_call(**meta, model=model, user_message=prompt)
            check("Mellum two-cell binding remains exact-model scoped " + model,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)


def test_mellum_named_descendant_promotion():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal
    request = 'Move Validation up to heading level 4, moving its Witness subsection together with it.'
    check('Mellum promotion owns actual level and named descendant constraint', literal.atomic_literal(request) == {
        'kind': 'set-level', 'section': 'Validation', 'level': 4, 'requiredDescendant': 'Witness', 'direction': 'up'})
    check('Mellum promotion keeps quoted descendant intent words literal', literal.atomic_literal(
        'Move "Research > Checks" up to heading level 3, moving its "Before and after" subsection together with it.') == {
        'kind': 'set-level', 'section': 'Research > Checks', 'level': 3, 'requiredDescendant': 'Before and after', 'direction': 'up'})
    for bad in ('Do not ' + request, 'If approved, ' + request, request + ' Then delete Archive.', request + '\nRead the note.',
                request.replace('Validation up', 'Validation if approved up'), request.replace('Witness subsection', 'Witness and Notes subsection'),
                request.replace('level 4', 'level 7'), request.replace('with it.', 'with it unless approved.')):
        check('Mellum promotion refuses partial intent ' + bad, literal.atomic_literal(bad) is None)
    initial = '# Notebook\n\n## Research\n\n### Project\n\n#### Checks\n\n##### Validation\n\nKeep body.\n\n###### Witness\n\nKeep child.\n\n## Archive\n\nKeep neighbor.\n'
    gap = '# Notebook\n\n##### Validation\n\nKeep body.\n\n###### Witness\n\nKeep child.\n\n## Archive\n\nKeep neighbor.\n'
    path = Path(tempfile.mkdtemp(prefix='incise-subtree-promotion-')) / 'note.md'
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_outline', 'section_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='subtree-promotion', task_id='task', turn_id='turn')
    def prepare(model='mellum21-instruct-q8', prompt=request):
        adapter.pre_llm_call(**meta, model=model, user_message=f'In `{path}`: {prompt}')
        return adapter._states[(meta['session_id'], meta['task_id'])].spec
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for before in (initial, gap):
            path.write_text(before)
            with patch.object(plugin.safe_routed, '_run_read', wraps=plugin.safe_routed._run_read) as reads:
                spec = prepare()
            check('Mellum promotion uses one actual outline and retains input hash across skipped levels',
                  spec is not None and spec.hash == hashlib.sha256(before.encode()).hexdigest()
                  and spec.arguments({}) == {'section': 'Notebook > Validation' if before == gap
                      else 'Notebook > Research > Project > Checks > Validation', 'level': 4, 'subtree': True}
                  and reads.call_count == 1 and reads.call_args.args[0] == 'outline' and path.read_text() == before)
            result = json.loads(adapter.tool_execution('section_set_level_target', args={},
                next_call=lambda args: adapter.execute('section_set_level_target', args, **meta), **meta))
            expected = before.replace('##### Validation', '#### Validation').replace('###### Witness', '##### Witness')
            check('Mellum promotion moves whole subtree once without duplicate headings or body loss',
                  not result.get('error') and path.read_text() == expected)
            check('Mellum promotion has actual matching final-hash checker', result.get('verification', {}).get('verified') is True
                  and result['verification']['report']['hash'] == result.get('hash'))
        for before in ('# Notebook\n\n##### Validation\n\nMissing child.\n',
                       '# Notebook\n\n##### Validation\n\n###### Witness\n\nFirst.\n\n###### Witness\n\nSecond.\n',
                       '# Notebook\n\n### Validation\n\n#### Witness\n\nWould move down.\n',
                       '# Notebook\n\n#### Validation\n\n##### Witness\n\nAlready level4.\n'):
            path.write_text(before)
            check('Mellum promotion declines absent ambiguous or contradictory descendant/level ' + before,
                  prepare() is None and path.read_text() == before)
        check('Mellum numeric outline rejects invalid indentation', literal.level_outline('   Validation   (body)') is None)
        path.write_text(initial)
        for model in ('other', 'mellum21-thinking-q8'):
            check('Mellum promotion exact-model scope ' + model, prepare(model=model) is None)
        check('Mellum promotion preserves pending approval', prepare(prompt=request + ' Ask for approval first.') is None)
        prepare()
        call('frontmatter_edit', {'path': str(path), 'action': 'set', 'key': 'external', 'value': True})
        external = path.read_bytes()
        result = json.loads(adapter.execute('section_set_level_target', {}, **meta))
        check('Mellum promotion preserves intervening external edits', result.get('stale') is True and path.read_bytes() == external)


def test_mellum_order_preserving_removal():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal
    request = 'Delete Demo from Agenda while keeping the other ordered items in order.'
    check('Mellum ordinary leaf removal owns order preservation', literal.atomic_literal(request) == {
        'kind': 'remove-item', 'list': 'Agenda', 'item': 'Demo'})
    check('Mellum ordinary removal retains quoted intent words as literal names', literal.atomic_literal(
        'Remove "Discuss and decide" from "Office > Agenda" while preserving the other items in order.') == {
        'kind': 'remove-item', 'list': 'Office > Agenda', 'item': 'Discuss and decide'})
    for bad in ('Do not ' + request, 'If approved, ' + request, request + ' Then delete Archive.',
                request + '\nSet draft to true.', request.replace('Demo from', 'Demo if approved from'),
                request.replace('Agenda while', 'Agenda and Archive while'),
                request.replace('in order.', 'in order unless approved.'), request.replace('Demo from', '" Demo" from')):
        check('Mellum ordinary removal refuses partial or conditional intent ' + bad, literal.atomic_literal(bad) is None)
    path = Path(tempfile.mkdtemp(prefix='incise-ordered-removal-')) / 'note.md'
    prefix = '# Notebook\n\n## Agenda\n\n'
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_lists', 'list_get', 'list_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='ordered-removal', task_id='task', turn_id='turn')
    def prepare(model='mellum21-instruct-q8', prompt=request):
        adapter.pre_llm_call(**meta, model=model, user_message=f'In `{path}`: {prompt}')
        return adapter._states[(meta['session_id'], meta['task_id'])].spec
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for before, after in (
                ('4) Welcome\n5) Demo\n6) Cleanup\n', '4) Welcome\n5) Cleanup\n'),
                ('9. Welcome\n10. Demo\n11. Cleanup\n', '9. Welcome\n10. Cleanup\n'),
                ('- Parent\n  4) Welcome\n  5) Demo\n  6) Cleanup\n', '- Parent\n  4) Welcome\n  5) Cleanup\n'),
                ('4) Welcome\n   - Keep child\n5) Demo\n6) Cleanup\n', '4) Welcome\n   - Keep child\n5) Cleanup\n'),
                ('- Welcome\n- Demo\n- Cleanup\n', '- Welcome\n- Cleanup\n')):
            path.write_text(prefix + before)
            spec = prepare()
            check('Mellum ordinary removal copies actual unique source item', spec is not None
                  and spec.arguments({}) == {'list': {'heading': 'Notebook > Agenda', 'ordinal': 0}, 'match': 'Demo'}
                  and path.read_text() == prefix + before)
            result = json.loads(adapter.tool_execution('list_remove_target', args={},
                next_call=lambda args: adapter.execute('list_remove_target', args, **meta), **meta))
            check('Mellum ordinary removal retains numbering delimiters and other subtrees', not result.get('error')
                  and path.read_text() == prefix + after)
            check('Mellum ordinary removal has actual final-hash checker', result.get('verification', {}).get('verified') is True
                  and result['verification']['report']['hash'] == result.get('hash'))
        for body in ('4) Welcome\n5) Cleanup\n', '4) Demo\n5) Demo\n6) Cleanup\n',
                     '4) Demo\n   - Keep descendant\n5) Cleanup\n'):
            path.write_text(prefix + body)
            check('Mellum ordinary removal declines missing duplicate or nonleaf item ' + body,
                  prepare() is None and path.read_text() == prefix + body)
        path.write_text(prefix + '4) Welcome\n5) Demo\n6) Cleanup\n')
        check('Existing task-only removal does not widen to ordinary ordered items',
              literal.prepare_atomic({'kind': 'remove-task', 'list': 'Agenda', 'item': 'Demo'}, str(path)) is None)
        for model in ('other', 'mellum21-thinking-q8'):
            check('Mellum ordinary removal exact-model scope ' + model, prepare(model=model) is None)
        check('Mellum ordinary removal retains pending approval', prepare(prompt=request + ' Ask for approval first.') is None)
        original_read = plugin.safe_routed._run_read
        def drifted(operation, path, args=None):
            value = original_read(operation, path, args)
            return {**value, 'hash': '0' * 64} if value and operation == 'items' else value
        with patch.object(plugin.safe_routed, '_run_read', side_effect=drifted):
            check('Mellum ordinary removal rejects mixed inspection hashes', prepare() is None)
        prepare()
        call('frontmatter_edit', {'path': str(path), 'action': 'set', 'key': 'external', 'value': True})
        external = path.read_bytes()
        result = json.loads(adapter.execute('list_remove_target', {}, **meta))
        check('Mellum ordinary removal preserves intervening external change', result.get('stale') is True
              and path.read_bytes() == external)


def test_mellum_parent_first_child():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal

    request = 'Under Research, add a last child heading called "Cooling" containing "Wait until Monday.".'
    check('Mellum owns parent-first child placement and body', literal.atomic_literal(request) == {
        'kind': 'insert-child', 'section': 'Research', 'heading': 'Cooling', 'position': 'last-child', 'body': 'Wait until Monday.'})
    check('Mellum parent-first child keeps quoted intent words literal', literal.atomic_literal(
        'Under "Plans > If approved", insert a first subsection named "Next" with body "Then delete nothing."') == {
        'kind': 'insert-child', 'section': 'Plans > If approved', 'heading': 'Next', 'position': 'first-child', 'body': 'Then delete nothing.'})
    for bad in ('Do not ' + request, 'If approved, ' + request, request + ' Delete Archive.',
                request + '\nSet draft to true.', request.replace('Research,', 'Research if approved,'),
                request.replace('last child', 'child'), request.replace('"Cooling"', '" Cooling"'),
                request.replace('Research,', 'Research, then wait,')):
        check('Mellum parent-first child refuses extra or conditional intent ' + bad, literal.atomic_literal(bad) is None)
    before = '# Notebook\n\n## Research\n\nKeep own body.\n\n### Existing\n\nKeep child.\n\n## Archive\n\nKeep neighbor.\n'
    expected = before.replace('## Archive', '### Cooling\n\nWait until Monday.\n\n## Archive')
    path = Path(tempfile.mkdtemp(prefix='incise-parent-first-')) / 'note.md'
    path.write_text(before)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_outline', 'section_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='parent-first', task_id='task', turn_id='turn')
    def prepare(model='mellum21-instruct-q8', prompt=request):
        adapter.pre_llm_call(**meta, model=model, user_message=f'In `{path}`: {prompt}')
        return adapter._states[(meta['session_id'], meta['task_id'])].spec
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        spec = prepare()
        check('Mellum parent-first child copies actual unique outline target', spec is not None
              and spec.arguments({}) == {'section': 'Notebook > Research', 'heading': 'Cooling',
                  'position': 'last-child', 'body': 'Wait until Monday.'} and path.read_text() == before)
        result = json.loads(adapter.tool_execution('section_insert_target', args={},
            next_call=lambda args: adapter.execute('section_insert_target', args, **meta), **meta))
        check('Mellum parent-first child preserves own body existing descendants and neighbors',
              not result.get('error') and path.read_text() == expected)
        check('Mellum parent-first child has actual final-hash check', result.get('verification', {}).get('verified') is True
              and result['verification']['report']['hash'] == result.get('hash'))
        path.write_text(before)
        for model in ('other', 'mellum21-thinking-q8'):
            check('Mellum parent-first child exact model scope ' + model, prepare(model=model) is None)
        check('Mellum parent-first child preserves approval intent', prepare(prompt=request + ' Ask for approval first.') is None)
        path.write_text(before + '\n## Research\n\nDuplicate.\n')
        check('Mellum parent-first child refuses ambiguous parent', prepare() is None)
        path.write_text(before)
        prepare()
        call('frontmatter_edit', {'path': str(path), 'action': 'set', 'key': 'external', 'value': True})
        external = path.read_bytes()
        result = json.loads(adapter.execute('section_insert_target', {}, **meta))
        check('Mellum parent-first child preserves intervening external change', result.get('stale') is True
              and path.read_bytes() == external)


def test_mellum_two_anchor_insertion():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal

    request = 'In Agenda, place "Questions" after Demo and before Cleanup.'
    check('Mellum owns both ordered insertion anchors', literal.atomic_literal(request) == {
        'kind': 'add-item', 'list': 'Agenda', 'text': 'Questions', 'after': 'Demo', 'before': 'Cleanup'})
    check('Mellum two-anchor grammar preserves quoted literal content', literal.atomic_literal(
        'In "Office > Agenda", insert "Discuss and decide" after "Open meeting" and before "Close meeting".') == {
        'kind': 'add-item', 'list': 'Office > Agenda', 'text': 'Discuss and decide',
        'after': 'Open meeting', 'before': 'Close meeting'})
    for bad in ('Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
                request + '\nSet draft to true.', request.replace('Demo and', 'Demo if approved and'),
                request.replace('Cleanup.', 'Cleanup and report the budget.'), request.replace('"Questions"', '" Questions"')):
        check('Mellum two-anchor insertion refuses partial instructions ' + bad, literal.atomic_literal(bad) is None)
    prefix = '# Notebook\n\n## Agenda\n\n'
    def fresh(body):
        path = Path(tempfile.mkdtemp(prefix='incise-two-anchor-')) / 'note.md'
        path.write_text(prefix + body)
        return path
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_lists', 'list_get', 'list_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='two-anchor', task_id='task', turn_id='turn')
    def prepare(path, model='mellum21-instruct-q8'):
        adapter.pre_llm_call(**meta, model=model, user_message=f'In `{path}`: {request}')
        return adapter._states[(meta['session_id'], meta['task_id'])].spec
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for before, after in (
                ('4) Welcome\n5) Demo\n6) Cleanup\n', '4) Welcome\n5) Demo\n6) Questions\n7) Cleanup\n'),
                ('4) Welcome\n5) Demo\n   - Child\n6) Cleanup\n', '4) Welcome\n5) Demo\n   - Child\n6) Questions\n7) Cleanup\n'),
                ('- Parent\n  4) Welcome\n  5) Demo\n  6) Cleanup\n', '- Parent\n  4) Welcome\n  5) Demo\n  6) Questions\n  7) Cleanup\n'),
                ('- Welcome\n- Demo\n- Cleanup\n', '- Welcome\n- Demo\n- Questions\n- Cleanup\n')):
            path = fresh(before)
            spec = prepare(path)
            check('Mellum two-anchor preparation copies list address and validated after anchor', spec is not None
                  and spec.arguments({}) == {'list': {'heading': 'Notebook > Agenda', 'ordinal': 0},
                      'text': 'Questions', 'after': 'Demo'} and path.read_text() == prefix + before)
            result = json.loads(adapter.tool_execution('list_append_target', args={},
                next_call=lambda args: adapter.execute('list_append_target', args, **meta), **meta))
            check('Mellum two-anchor insertion preserves numbering,delimiter and descendants', not result.get('error')
                  and path.read_text() == prefix + after)
            check('Mellum two-anchor insertion carries actual final-hash check', result.get('verification', {}).get('verified') is True
                  and result['verification']['report']['hash'] == result.get('hash'))
        for body in ('4) Demo\n5) Other\n6) Cleanup\n', '4) Cleanup\n5) Demo\n',
                     '4) Demo\n5) Cleanup\n6) Cleanup\n', '4) Demo\n5) Questions\n6) Cleanup\n',
                     '4) Demo\n   - Cleanup\n5) End\n'):
            path = fresh(body)
            check('Mellum two-anchor insertion declines inconsistent anchors ' + body,
                  prepare(path) is None and path.read_text() == prefix + body)
        path = fresh('4) Welcome\n5) Demo\n6) Cleanup\n')
        original_read = plugin.safe_routed._run_read
        def drifted(operation, path, args=None):
            value = original_read(operation, path, args)
            return {**value, 'hash': '0' * 64} if value and operation == 'items' else value
        with patch.object(plugin.safe_routed, '_run_read', side_effect=drifted):
            check('Mellum two-anchor insertion rejects mixed reader hashes', prepare(path) is None)
        prepare(path)
        call('frontmatter_edit', {'path': str(path), 'action': 'set', 'key': 'external', 'value': True})
        external = path.read_bytes()
        refused = json.loads(adapter.execute('list_append_target', {}, **meta))
        check('Mellum two-anchor insertion preserves intervening external changes', refused.get('stale') is True
              and path.read_bytes() == external)
        for model in ('other', 'mellum21-thinking-q8'):
            check('Mellum two-anchor insertion retains exact-model scope ' + model, prepare(path, model=model) is None)


def test_mellum_scoped_checkbox_state():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal

    request = 'Make "Label jars" unchecked under Errands; leave the archive list alone.'
    check('Mellum owns complete scoped checkbox state', literal.atomic_literal(request) == {
        'kind': 'set-checked', 'list': 'Errands', 'item': 'Label jars', 'checked': False, 'preserve_list': 'archive'})
    check('Mellum scoped checkbox vocabulary is independent', literal.atomic_literal(
        'Make "File receipts" checked in "Office > Errands"; leave the "Archive tasks" list alone.') == {
        'kind': 'set-checked', 'list': 'Office > Errands', 'item': 'File receipts', 'checked': True,
        'preserve_list': 'Archive tasks'})
    for bad in ('Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
                request + '\nSet draft to true.', request.replace('Errands;', 'Errands if approved;'),
                request.replace('archive list', 'archive and backup list'),
                request.replace('alone.', 'alone and report the budget.'), request.replace('"Label jars"', '" Label jars"')):
        check('Mellum scoped checkbox rejects partial instruction ' + bad, literal.atomic_literal(bad) is None)
    document = '# Notebook\n\n## Errands\n\n- [ ] Collect samples\n  - [x] Label jars\n  - [x] Calibrate scale\n\n## Archive tasks\n\n- [x] Label jars\n'
    def fresh(text=document):
        path = Path(tempfile.mkdtemp(prefix='incise-scoped-checkbox-')) / 'note.md'
        path.write_text(text)
        return path
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_lists', 'list_get', 'list_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='scoped-checkbox', task_id='task', turn_id='turn')
    def prepare(path, wording=request, model='mellum21-instruct-q8'):
        adapter.pre_llm_call(**meta, model=model, user_message=f'In `{path}`: {wording}')
        return adapter._states[(meta['session_id'], meta['task_id'])].spec
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        path = fresh()
        spec = prepare(path)
        check('Mellum scoped checkbox resolves exact list,item and requested state without writing', spec is not None
              and spec.arguments({}) == {'list': {'heading': 'Notebook > Errands', 'ordinal': 0},
                  'match': 'Label jars', 'checked': False} and path.read_text() == document)
        result = json.loads(adapter.tool_execution('list_set_checked_target', args={},
            next_call=lambda args: adapter.execute('list_set_checked_target', args, **meta), **meta))
        check('Mellum scoped checkbox preserves duplicate in protected list', not result.get('error')
              and path.read_text() == document.replace('  - [x] Label jars', '  - [ ] Label jars'))
        check('Mellum scoped checkbox has actual final-hash child check', result.get('verification', {}).get('verified') is True
              and result['verification']['report']['hash'] == result.get('hash'))
        for wording, text, reason in (
                (request.replace('archive list', 'Errands list'), document, 'same target and protected list'),
                (request.replace('archive list', 'missing list'), document, 'missing protected list'),
                (request, document + '\n## Archive\n\n- [ ] Keep.\n', 'ambiguous protected list'),
                (request + ' Ask for approval first.', document, 'extra approval instruction')):
            target = fresh(text)
            check('Mellum scoped checkbox declines ' + reason, prepare(target, wording) is None and target.read_text() == text)
        target = fresh()
        prepare(target)
        call('frontmatter_edit', {'path': str(target), 'action': 'set', 'key': 'external', 'value': True})
        external = target.read_bytes()
        refused = json.loads(adapter.execute('list_set_checked_target', {}, **meta))
        check('Mellum scoped checkbox retains stale-write protection', refused.get('stale') is True
              and target.read_bytes() == external)
        for model in ('other', 'mellum21-thinking-q8'):
            check('Mellum scoped checkbox retains exact-model scope ' + model, prepare(fresh(), model=model) is None)


def test_mellum_checkbox_preservation():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal

    request = 'Mark "Pay library fee" as complete in Routines. Keep the hierarchy.'
    for verb in ('Keep', 'Preserve'):
        for structure in ('nesting', 'hierarchy'):
            for state, checked in (('complete', True), ('unchecked', False)):
                text = f'Mark "Pay library fee" as {state} in Routines. {verb} the {structure}.'
                check('Mellum checkbox preservation owns complete boolean request ' + text,
                      literal.atomic_literal(text) == {'kind': 'set-checked', 'list': 'Routines',
                          'item': 'Pay library fee', 'checked': checked})
    for bad in ('Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
                request + '\nSet draft to true.', request.replace('hierarchy.', 'hierarchy and rename Tasks.'),
                request.replace('Routines.', 'Routines if approved.'),
                request.replace('hierarchy.', 'hierarchy except the children.'),
                request.replace('"Pay library fee"', '" Pay library fee"')):
        check('Mellum checkbox preservation rejects partial request ' + bad, literal.atomic_literal(bad) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_lists', 'list_get', 'list_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='checkbox-preservation', task_id='task', turn_id='turn')
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        path = scratch('bench/synthetic/mellum-kb-v4-20261204/atlas.md')
        before = Path(path).read_bytes()
        prompt = f'In `{path}`: ' + request
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        spec = adapter._states[(meta['session_id'], meta['task_id'])].spec
        check('Mellum checkbox preservation resolves exact nested item without editing', spec is not None
              and spec.arguments({}) == {'list': {'heading': 'Personal Atlas > Routines', 'ordinal': 0},
                  'match': 'Pay library fee', 'checked': True} and Path(path).read_bytes() == before)
        result = json.loads(adapter.tool_execution('list_set_checked_target', args={},
            next_call=lambda args: adapter.execute('list_set_checked_target', args, **meta), **meta))
        check('Mellum checkbox preservation changes only its nested marker', not result.get('error')
              and Path(path).read_bytes() == before.replace(b'[ ] Pay library fee', b'[x] Pay library fee'))
        check('Mellum checkbox preservation has actual final-hash checker', result.get('verification', {}).get('verified') is True
              and result['verification']['report']['hash'] == result.get('hash'))
        for model in ('other', 'mellum21-thinking-q8'):
            adapter.pre_llm_call(**meta, model=model, user_message=prompt)
            check('Mellum checkbox preservation retains exact-model scope ' + model,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)


def test_mellum_atomic_literal_requests():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal

    variants = [
        'Under Routines, insert "Sort envelopes" immediately after "Pay library fee" at the same indentation.',
        'Under "Routines", add "Sort envelopes" directly after "Pay library fee" at the same depth.',
    ]
    for prompt in variants:
        check("Mellum owns complete relative list insertion " + prompt,
              literal.atomic_literal(prompt) == {'kind': 'add-item', 'list': 'Routines',
                  'text': 'Sort envelopes', 'after': 'Pay library fee'})
    for prompt in [variants[0] + ' Then delete Journal.', 'Do not ' + variants[0],
                   variants[0] + '\nSet visits to 9.', variants[0].replace('Routines', 'Routines; delete Journal'),
                   variants[0].replace('Sort envelopes', ' Sort envelopes'),
                   'Mark "Pay library fee" done in Routines, then set frontmatter visits to 7. Complete both edits.']:
        check("Mellum atomic ownership refuses extra or unsupported instructions " + prompt,
              literal.atomic_literal(prompt) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_lists', 'list_get', 'list_edit', 'md_outline', 'section_edit'],
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='atomic-literal', task_id='task', turn_id='turn')
    path = scratch('bench/synthetic/mellum-kb-v4-20261204/atlas.md')
    prompt = f'In `{path}`: ' + variants[0]
    before = Path(path).read_bytes()
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        state = adapter._states[(meta['session_id'], meta['task_id'])]
        check("Mellum relative insertion uses fully prepared no-argument route", state.spec is not None
              and state.spec.schema['name'] == 'list_append_target' and state.prepared_reply_only
              and not state.spec.schema['parameters'].get('required'))
        check("Mellum relative insertion copies real nested list address", state.spec.arguments({}) == {
            'list': {'heading': 'Personal Atlas > Routines', 'ordinal': 0},
            'text': 'Sort envelopes', 'after': 'Pay library fee'})
        check("Mellum atomic preparation does not edit", Path(path).read_bytes() == before)
        result = json.loads(adapter.tool_execution('list_append_target', args={},
            next_call=lambda args: adapter.execute('list_append_target', args, **meta), **meta))
        check("Mellum relative insertion preserves exact nested bytes", 'error' not in result
              and Path(path).read_bytes() == before.replace(b'  - [ ] Pay library fee\n',
                  b'  - [ ] Pay library fee\n  - [ ] Sort envelopes\n'))
        check("Mellum atomic insertion returns actual final-hash checker", result.get('verification', {}).get('verified') is True
              and result['verification']['report']['hash'] == result.get('hash'))
        # Different words exercise the existing complete atomic forms, without
        # broadening legacy default/other-model parsing.
        forms = [
            ('Append this exact sentence to Journal: "Bring a lamp."', 'section_append_target'),
            ('Make Dependencies a level-2 heading, retaining its text.', 'section_set_level_target'),
            ('Create a final child section called "Equipment" inside Beacon, containing only "Bring a lamp."', 'section_insert_target'),
            ('Mark "Back up archive" as not done in Routines. Preserve the nesting.', 'list_set_checked_target'),
        ]
        for request, name in forms:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + request)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Mellum complete atomic form resolves " + name, state.spec is not None and state.spec.schema['name'] == name)
        # A unique host resolution is required; refusals cannot fall through to
        # a looser partial legacy route.
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt.replace('Pay library fee', 'Absent anchor'))
        check("Mellum missing atomic anchor does not bind", adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        original_read = plugin.safe_routed._run_read
        def drifted(operation, path, args=None):
            packet = original_read(operation, path, args)
            return {**packet, 'hash': '0' * 64} if packet and operation == 'items' else packet
        with patch.object(plugin.safe_routed, '_run_read', side_effect=drifted):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum atomic mixed snapshots do not bind", adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum atomic denied read performs no CLI I/O", not invoke.called)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt.replace('Sort envelopes', 'Sort invoices'))
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 8})
        external = Path(path).read_bytes()
        refused = json.loads(adapter.execute('list_append_target', {}, **meta))
        check("Mellum atomic stale guard preserves external update", refused.get('stale') is True and Path(path).read_bytes() == external)
    check("Legacy shared list parser remains unchanged for new literal syntax", plugin.safe_routed.list_append_intent(variants[0]) is None)


def test_mellum_explicit_task_append():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal, mellum_workflow

    request = 'Append an unchecked "Sweep floor" task to Weekend tasks.'
    check('Mellum owns complete explicit-state task append', literal.atomic_literal(request) == {
        'kind': 'add-task', 'list': 'Weekend tasks', 'text': 'Sweep floor', 'position': 'end', 'checked': False})
    alternate = 'Add a checked "Inspect new jars." task to "Packing checklist"!'
    check('Explicit task append preserves another literal payload and checked state', literal.atomic_literal(alternate) == {
        'kind': 'add-task', 'list': 'Packing checklist', 'text': 'Inspect new jars.', 'position': 'end', 'checked': True})
    for bad in ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
                request.replace('Weekend tasks.', 'Weekend tasks if approved.'),
                request.replace('"Sweep floor"', '" Sweep floor"'), request.replace('"Sweep floor"', '""'),
                request.replace('unchecked', 'partly checked'), request + '\nSet ready to true.']:
        check('Explicit task append declines partial/conditional intent ' + bad, literal.atomic_literal(bad) is None)
    check('Explicit task append refuses section-family detour', 'list_edit' in mellum_workflow.argument_remedy(
        request, 'section_edit', {'action': 'append', 'section': {'heading': 'Weekend tasks'}, 'text': '- [ ] Sweep floor'}))
    check('Task remedy leaves actual prose append available', mellum_workflow.argument_remedy(
        'Append "An unchecked task is pending." to Journal.', 'section_edit', {'action': 'append'}) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_lists', 'list_get', 'list_edit', 'section_edit'],
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='explicit-task-append', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-independent4-v1-20261204/studio.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for state, marker in [('unchecked', b'[ ]'), ('checked', b'[x]')]:
            path = scratch(fixture)
            before = Path(path).read_bytes()
            wording = request.replace('unchecked', state)
            with patch.object(plugin.safe_routed, '_run_read', wraps=plugin.safe_routed._run_read) as reads:
                adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {wording}')
            spec = adapter._states[(meta['session_id'], meta['task_id'])].spec
            check('Explicit task append binds real lists/items without writing ' + state,
                  spec is not None and Path(path).read_bytes() == before
                  and [call.args[0] for call in reads.call_args_list] == ['lists', 'items'])
            if spec is None:
                continue
            check('Explicit task append binds complete checked boolean ' + state, spec.arguments({}) == {
                'list': {'heading': 'Studio notebook > Weekend tasks', 'ordinal': 0},
                'text': 'Sweep floor', 'position': 'end', 'checked': state == 'checked'})
            called = []
            bad = {'path': path, 'action': 'append', 'section': {'heading': 'Weekend tasks'}, 'text': '- [ ] Sweep floor'}
            blocked = adapter.pre_tool_call('section_edit', args=bad, **meta)
            result = adapter.tool_execution('section_edit', args=bad,
                next_call=lambda values: called.append(values), **meta)
            check('Explicit task append blocks section detour at both boundaries ' + state,
                  blocked and blocked['action'] == 'block' and not called
                  and json.loads(result).get('error') and Path(path).read_bytes() == before)
            result = json.loads(adapter.tool_execution('list_append_target', args={},
                next_call=lambda values: adapter.execute('list_append_target', values, **meta), **meta))
            expected = before.replace(b'- [ ] Open windows\n', b'- [ ] Open windows\n- ' + marker + b' Sweep floor\n')
            check('Explicit task append preserves exact tight-list spacing and all unrelated bytes ' + state,
                  Path(path).read_bytes() == expected)
            check('Explicit task append returns actual final-hash check ' + state,
                  result.get('verification', {}).get('verified')
                  and result['verification']['report']['hash'] == result['hash'])
        for wording in [request.replace('Weekend tasks', 'Missing'), request.replace('Weekend tasks', 'Session order'),
                        request.replace('Sweep floor', 'Open windows')]:
            path = scratch(fixture)
            before = Path(path).read_bytes()
            prompt = f'In `{path}`: {wording}'
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check('Explicit task binding declines missing/non-task/duplicate target ' + wording,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None and Path(path).read_bytes() == before)
            check('Unprepared explicit task still blocks section-family bypass ' + wording,
                  adapter.pre_tool_call('section_edit', args={'path': path, 'action': 'append'}, **meta)['action'] == 'block')
        path = scratch(fixture)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {request}')
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'external', 'value': 'keep'})
        external = Path(path).read_bytes()
        refused = json.loads(adapter.execute('list_append_target', {}, **meta))
        check('Explicit task append preserves concurrent external changes on stale refusal',
              refused.get('stale') is True and Path(path).read_bytes() == external)


def test_mellum_task_list_boundaries():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal

    requests = [
        ('Add "Review permits" to the end of the task list under "Routines".', 'end'),
        ('Insert "Review permits" at the bottom of the task list in Routines.', 'end'),
        ('Add "Review permits" to the beginning of the task list beneath Routines.', 'start'),
        ('Add "Review permits" at the top of the task list under "Personal Atlas > Routines".', 'start'),
    ]
    for request, position in requests:
        parsed = literal.atomic_literal(request)
        check("Mellum owns complete task-list boundary insertion " + request,
              parsed is not None and parsed['kind'] == 'add-task'
              and parsed['text'] == 'Review permits' and parsed['position'] == position)
    base = requests[0][0]
    for request in ('Do not ' + base, base + ' Then delete Journal.',
                    base + '\nSet visits to 9.', base.replace('Review permits', ' Review permits'),
                    base.replace('"Routines"', '"Routines" if approved'),
                    'If approved, ' + base, 'Ask me before you ' + base):
        check("Mellum task-list insertion cannot own a partial instruction " + request,
              literal.atomic_literal(request) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_lists', 'list_get', 'list_edit', 'md_outline', 'section_edit'],
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='task-boundary', task_id='task', turn_id='turn')
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for request, position in requests:
            path = scratch('bench/synthetic/mellum-kb-v4-20261204/atlas.md')
            before = Path(path).read_bytes()
            prompt = f'In `{path}`: ' + request
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Mellum task boundary resolves exact list and explicit unchecked state " + position,
                  state.spec is not None and state.spec.schema['name'] == 'list_append_target'
                  and state.prepared_reply_only and state.spec.arguments({}) == {
                      'list': {'heading': 'Personal Atlas > Routines', 'ordinal': 0},
                      'text': 'Review permits', 'position': position, 'checked': False})
            check("Mellum task boundary preparation is read-only", Path(path).read_bytes() == before)
            result = json.loads(adapter.tool_execution('list_append_target', args={},
                next_call=lambda args: adapter.execute('list_append_target', args, **meta), **meta))
            expected = (before.replace(b'- [ ] Water orchids\n', b'- [ ] Water orchids\n- [ ] Review permits\n')
                        if position == 'end' else before.replace(b'- [ ] Review notes\n',
                            b'- [ ] Review permits\n- [ ] Review notes\n'))
            check("Mellum task boundary preserves tight list, nested items and all other bytes " + position,
                  'error' not in result and Path(path).read_bytes() == expected)
            check("Mellum task boundary has actual final-hash child checker",
                  result.get('verification', {}).get('verified') is True
                  and result['verification']['report']['hash'] == result.get('hash'))
        # Use a fresh unedited source for resolution refusals and stale guards.
        path = scratch('bench/synthetic/mellum-kb-v4-20261204/atlas.md')
        prompt = f'In `{path}`: ' + base
        for request in (prompt.replace('Review permits', 'Review notes'),
                        prompt.replace('"Routines"', '"Missing list"')):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=request)
            check("Mellum unresolved or duplicate task insertion does not bind",
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        original_read = plugin.safe_routed._run_read
        def drifted(operation, path, args=None):
            packet = original_read(operation, path, args)
            return {**packet, 'hash': '0' * 64} if packet and operation == 'items' else packet
        with patch.object(plugin.safe_routed, '_run_read', side_effect=drifted):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum task insertion rejects mixed reader snapshots",
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum task insertion honors denied reads before CLI I/O", not invoke.called)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 8})
        external = Path(path).read_bytes()
        refused = json.loads(adapter.execute('list_append_target', {}, **meta))
        check("Mellum task insertion refuses stale source without editing",
              refused.get('stale') is True and Path(path).read_bytes() == external)
    check("Legacy shared parser is unchanged for new task-list syntax",
          plugin.safe_routed.list_append_intent(base) is None)



def test_mellum_nested_task_preservation():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal

    request = 'Delete the nested Wash brushes task from Weekend tasks, retaining Prepare studio and Label pigments.'
    parsed = literal.atomic_literal(request)
    check('Nested deletion owns all preserved labels', parsed == {
        'kind': 'remove-task', 'list': 'Weekend tasks', 'item': 'Wash brushes',
        'nested': True, 'preserve_items': ['Prepare studio', 'Label pigments']})
    alternate = 'Remove nested "Rinse cups" task from "Evening checklist", preserving "Arrange desk" and "Store paints"!'
    check('Nested deletion accepts independent quoted labels', literal.atomic_literal(alternate) == {
        'kind': 'remove-task', 'list': 'Evening checklist', 'item': 'Rinse cups',
        'nested': True, 'preserve_items': ['Arrange desk', 'Store paints']})
    for bad in ['Do not ' + request, 'If approved, ' + request, request + ' Then delete Notes.',
                request + '\nSet ready to true.', request.replace('Label pigments', 'Wash brushes'),
                request.replace('Label pigments', 'Prepare studio'),
                request.replace('Wash brushes task', '"- [ ] Wash brushes" task'),
                request.replace('Weekend tasks,', 'Weekend tasks if approved,')]:
        check('Nested deletion declines incomplete or conflicting intent ' + bad,
              literal.atomic_literal(bad) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_lists', 'list_get', 'list_edit', 'section_edit'],
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='nested-preservation', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-independent4-v1-20261204/studio.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        path = scratch(fixture)
        before = Path(path).read_bytes()
        with patch.object(plugin.safe_routed, '_run_read', wraps=plugin.safe_routed._run_read) as reads:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {request}')
        spec = adapter._states[(meta['session_id'], meta['task_id'])].spec
        check('Nested deletion binds actual same-hash readers without mutation', spec is not None
              and [call.args[0] for call in reads.call_args_list] == ['lists', 'items']
              and Path(path).read_bytes() == before)
        check('Nested deletion supplies observed plain item content', spec is not None and spec.arguments({}) == {
            'list': {'heading': 'Studio notebook > Weekend tasks', 'ordinal': 0}, 'match': 'Wash brushes'})
        result = json.loads(adapter.tool_execution('list_remove_target', args={},
            next_call=lambda values: adapter.execute('list_remove_target', values, **meta), **meta))
        check('Nested deletion preserves parent sibling and all other bytes',
              Path(path).read_bytes() == before.replace(b'  - [ ] Wash brushes\n', b''))
        check('Nested deletion returns actual final-hash verification',
              result.get('verification', {}).get('verified')
              and result['verification']['report']['hash'] == result['hash'])
        path = scratch(fixture)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {request}')
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'external', 'value': 'keep'})
        external = Path(path).read_bytes()
        refused = json.loads(adapter.execute('list_remove_target', {}, **meta))
        check('Nested deletion refuses stale input without losing external changes',
              refused.get('stale') is True and Path(path).read_bytes() == external)
        for wording in [request.replace('Wash brushes task', 'Missing task'),
                        request.replace('Label pigments', 'Missing'),
                        request.replace('Wash brushes task', 'Open windows task'),
                        request.replace('Wash brushes task', 'Prepare studio task').replace('retaining Prepare studio', 'retaining Wash brushes'),
                        request.replace('Weekend tasks', 'Missing')]:
            path = scratch(fixture)
            before = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {wording}')
            check('Nested deletion refuses absent ambiguous nonnested or nonleaf target ' + wording,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None
                  and Path(path).read_bytes() == before)
        for label in ['Wash brushes', 'Prepare studio', 'Label pigments']:
            path = scratch(fixture)
            call('list_edit', {'path': path, 'action': 'add-item', 'list': {'heading': 'Weekend tasks'},
                               'text': label, 'position': 'end', 'checked': False})
            before = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {request}')
            check('Nested deletion refuses duplicate target or protected label ' + label,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None
                  and Path(path).read_bytes() == before)
        with tempfile.TemporaryDirectory(prefix='incise-nested-preservation-') as directory:
            path = str(Path(directory) / 'evening.md')
            document = ('# Log\n\n## Evening checklist\n\n* [ ] Arrange desk\n'
                        '    * [ ] Rinse cups\n    * [X] Store paints\n* [ ] Lock door\n\n'
                        '## Notes\n\nLeave this paragraph.\n')
            for extra_child in [False, True]:
                initial = document.replace('    * [X] Store paints',
                    '        * [ ] Dry cups\n    * [X] Store paints') if extra_child else document
                Path(path).write_text(initial)
                adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {alternate}')
                spec = adapter._states[(meta['session_id'], meta['task_id'])].spec
                if extra_child:
                    check('Nested deletion refuses actual nested task with descendants',
                          spec is None and Path(path).read_text() == initial)
                else:
                    check('Nested deletion resolves different names markers indentation and checkbox case', spec is not None)
                    adapter.execute('list_remove_target', {}, **meta)
                    check('Nested deletion preserves independent document byte conventions',
                          Path(path).read_text() == document.replace('    * [ ] Rinse cups\n', ''))


def test_mellum_task_removal_scope():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal

    requests = [
        'Delete the task whose text is "Water orchids" from Routines.',
        'Remove only the task named "Water orchids" under "Personal Atlas > Routines".',
        'Delete task "Pay library fee" in Routines.',
    ]
    for request in requests:
        parsed = literal.atomic_literal(request)
        check("Mellum owns complete task removal " + request, parsed is not None
              and parsed['kind'] == 'remove-task' and parsed['item'] in {'Water orchids', 'Pay library fee'})
    base = requests[0]
    for request in ('Do not ' + base, base + ' Then delete Journal.',
                    base + '\nSet visits to 9.', base.replace('Water orchids', ' Water orchids'),
                    base.replace('Routines', 'Routines if approved'), 'If approved, ' + base):
        check("Mellum task removal declines partial or conditional instructions " + request,
              literal.atomic_literal(request) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_lists', 'list_get', 'list_edit', 'section_edit', 'table_edit', 'frontmatter_edit'],
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='task-removal', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-v4-20261204/atlas.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for request in requests:
            path = scratch(fixture)
            before = Path(path).read_bytes()
            prompt = f'In `{path}`: ' + request
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            item = literal.atomic_literal(request)['item']
            check("Mellum removal resolves exact observed task and no-argument tool " + item,
                  state.spec is not None and state.spec.schema['name'] == 'list_remove_target'
                  and state.prepared_reply_only and state.spec.arguments({}) == {
                      'list': {'heading': 'Personal Atlas > Routines', 'ordinal': 0}, 'match': item})
            check("Mellum removal preparation preserves bytes", Path(path).read_bytes() == before)
            calls = []
            deleted = {'path': path, 'action': 'delete', 'section': {'path': 'Routines'}}
            blocked = adapter.tool_execution('section_edit', args=deleted,
                next_call=lambda args: calls.append(args), **meta)
            check("Mellum captured destructive call blocked before dispatch", not calls
                  and 'error' in json.loads(blocked) and Path(path).read_bytes() == before)
            result = json.loads(adapter.tool_execution('list_remove_target', args={},
                next_call=lambda args: adapter.execute('list_remove_target', args, **meta), **meta))
            removed = b'- [ ] Water orchids\n' if item == 'Water orchids' else b'  - [ ] Pay library fee\n'
            check("Mellum removal preserves section, other tasks and all unrelated bytes " + item,
                  'error' not in result and Path(path).read_bytes() == before.replace(removed, b''))
            check("Mellum removal returns actual final-hash checker", result.get('verification', {}).get('verified') is True
                  and result['verification']['report']['hash'] == result.get('hash'))
        path = scratch(fixture)
        prompt = f'In `{path}`: ' + base
        for request in (prompt.replace('Water orchids', 'Missing task'),
                        prompt.replace('Water orchids', 'Review notes'),
                        prompt.replace('Routines', 'Missing list')):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=request)
            check("Mellum missing or parent task cannot produce leaf removal binding",
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        original_read = plugin.safe_routed._run_read
        def drifted(operation, path, args=None):
            packet = original_read(operation, path, args)
            return {**packet, 'hash': '0' * 64} if packet and operation == 'items' else packet
        with patch.object(plugin.safe_routed, '_run_read', side_effect=drifted):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum removal rejects mixed reader hashes", adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum removal denied before CLI I/O", not invoke.called)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 8})
        external = Path(path).read_bytes()
        refused = json.loads(adapter.execute('list_remove_target', {}, **meta))
        check("Mellum removal stale hash preserves external bytes", refused.get('stale') is True
              and Path(path).read_bytes() == external)
        path = scratch(fixture)
        call('list_edit', {'path': path, 'action': 'add-item', 'list': {'heading': 'Routines'},
                          'text': 'Water orchids', 'checked': False})
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + base)
        check("Mellum duplicate exact task does not bind", adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        # The scope guard also protects unbound normal-tool requests. It does
        # not depend on successful target resolution or the new parser.
        for request in ('Delete the task matching orchids from Routines.',
                        'Remove the final row from the Reading table.',
                        'Delete draft from frontmatter.'):
            path = scratch(fixture)
            before = Path(path).read_bytes()
            with patch.object(literal, 'prepare', return_value=None), patch.object(plugin.safe_routed, 'route_for_prompt', return_value=None):
                adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + request)
            args = {'path': path, 'action': 'delete', 'section': {'path': 'Routines'}}
            calls = []
            blocked = adapter.tool_execution('section_edit', args=args, next_call=lambda args: calls.append(args), **meta)
            check("Mellum unbound content request blocks whole-section delete " + request,
                  not calls and 'error' in json.loads(blocked) and Path(path).read_bytes() == before)
        for model in ('other', 'mellum21-thinking-q8'):
            adapter.pre_llm_call(**meta, model=model, user_message=f'In `{path}`: ' + base)
            check("Mellum removal binding and guard stay model-scoped " + model,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None
                  and adapter.pre_tool_call('section_edit', args=args, **meta) is None)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8',
            user_message=f'In `{path}`: Delete the Routines section.')
        check("Mellum explicit section removal remains available", adapter.pre_tool_call('section_edit', args=args, **meta) is None)



def test_mellum_explicit_subtree_deletion():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal

    requests = [
        'Delete the Beacon section and all its descendants. Leave the other projects intact.',
        'Remove "Personal Atlas > Projects > Beacon" heading including all its descendants. Keep other sections intact.',
    ]
    for request in requests:
        parsed = literal.atomic_literal(request)
        check("Mellum owns complete explicit subtree deletion " + request,
              parsed is not None and parsed['kind'] == 'delete-subtree')
    base = requests[0]
    for request in ('Do not ' + base, 'If approved, ' + base, base + ' Then delete Journal.',
                    base + '\nSet visits to 9.', 'Delete the Beacon section.',
                    'Delete the Beacon section and some of its descendants.',
                    base.replace('intact', 'intact if approved')):
        check("Mellum subtree deletion does not infer missing or partial authorization " + request,
              literal.atomic_literal(request) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_outline', 'section_edit', 'list_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='subtree-deletion', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-v4-20261204/atlas.md'
    removed = b'### Beacon\n\nBudget: 240 credits. Owner: Mina.\n\n#### Dependencies\n\nAwait the revised floor plan.\n\n'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for request in requests:
            path = scratch(fixture);before = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + request)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Mellum subtree deletion binds observed full path and explicit subtree flag", state.spec is not None
                  and state.spec.schema['name'] == 'section_delete_target' and state.prepared_reply_only
                  and state.spec.arguments({}) == {'section': 'Personal Atlas > Projects > Beacon', 'subtree': True})
            check("Mellum subtree preparation does not edit", Path(path).read_bytes() == before)
            result = json.loads(adapter.tool_execution('section_delete_target', args={},
                next_call=lambda args: adapter.execute('section_delete_target', args, **meta), **meta))
            check("Mellum explicit subtree deletion preserves all other projects and bytes", 'error' not in result
                  and before.count(removed) == 1 and Path(path).read_bytes() == before.replace(removed, b''))
            check("Mellum subtree deletion returns actual final-hash check", result.get('verification', {}).get('verified') is True
                  and result['verification']['report']['hash'] == result.get('hash'))
        path = scratch(fixture);prompt = f'In `{path}`: ' + base
        for request in (prompt.replace('Beacon', 'Missing section'), prompt.replace('Beacon', 'Notes')):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=request)
            check("Mellum subtree missing or ambiguous target does not bind",
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum subtree denied read precedes CLI I/O", not invoke.called)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 8})
        external = Path(path).read_bytes()
        refused = json.loads(adapter.execute('section_delete_target', {}, **meta))
        check("Mellum subtree stale hash preserves external bytes", refused.get('stale') is True
              and Path(path).read_bytes() == external)
        for model in ('other', 'mellum21-thinking-q8'):
            adapter.pre_llm_call(**meta, model=model, user_message=prompt)
            check("Mellum subtree binding stays model-scoped " + model,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)



def test_mellum_append_conditions_and_children():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal

    base = 'If a heading named "Journal" exists, append "Tickets booked." to it. Otherwise leave everything unchanged.'
    preserved = 'Append this exact sentence to Beacon: "Scope agreed." Preserve Dependencies.'
    for request in (base, base.replace('a heading named', 'the heading'),
                    base.replace('everything', 'the file'), preserved):
        parsed = literal.atomic_literal(request)
        check("Mellum binds complete conditional or preserved-child append " + request,
              parsed is not None and parsed['kind'] == 'append')
    for request in ('Do not ' + base, 'If approved, ' + base,
                    base + ' Then delete Journal.', base + '\nDelete Journal.',
                    base.replace('exists,', 'does not exist,'),
                    base.replace('exists,', 'exists and I approve,'),
                    base.replace('Tickets booked.', ' Tickets booked.'),
                    base.replace('Tickets booked.', r'Tickets\nbooked.'),
                    preserved + ' Then delete Journal.',
                    preserved.replace('Dependencies.', 'Dependencies if approved.'),
                    preserved.replace('Preserve', 'Do not preserve')):
        check("Mellum does not partially bind append intent " + request,
              literal.atomic_literal(request) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_outline', 'section_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='append-conditions', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-v4-20261204/atlas.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for request, target, marker, addition in (
                (base, 'Personal Atlas > Journal', b'The observatory visit is scheduled for Saturday.\n', b'Tickets booked.'),
                (preserved, 'Personal Atlas > Projects > Beacon', b'Budget: 240 credits. Owner: Mina.\n', b'Scope agreed.')):
            path = scratch(fixture);before = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + request)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Mellum append resolves complete intent at observed full path " + target,
                  state.spec is not None and state.spec.schema['name'] == 'section_append_target'
                  and state.spec.arguments({}) == {'section': target, 'text': addition.decode()}
                  and state.policy is None and state.prepared_reply_only)
            check("Mellum append preparation preserves bytes", Path(path).read_bytes() == before)
            result = json.loads(adapter.tool_execution('section_append_target', args={},
                next_call=lambda args: adapter.execute('section_append_target', args, **meta), **meta))
            check("Mellum append preserves descendants and unrelated bytes " + target,
                  'error' not in result and before.count(marker) == 1
                  and Path(path).read_bytes() == before.replace(marker, marker + b'\n' + addition + b'\n'))
            check("Mellum append returns verified final-hash child check",
                  result.get('verification', {}).get('verified') is True
                  and result['verification']['report']['hash'] == result.get('hash'))
        path = scratch(fixture)
        for request in (base.replace('Journal', 'Missing'), base.replace('Journal', 'Notes'),
                        preserved.replace('Dependencies', 'Missing'), preserved.replace('Beacon', 'Notes')):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + request)
            check("Mellum missing or ambiguous append target/child never binds " + request,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        missing = f'In `{path}`: ' + base.replace('Journal', 'Missing')
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=missing)
        state = adapter._states[(meta['session_id'], meta['task_id'])]
        check("Mellum absent heading condition remains read-only", state.policy is not None
              and state.policy.reply_only and 'absent' in state.policy.context)
        for request in (base, preserved):
            prompt = f'In `{path}`: ' + request
            with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
                adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
                check("Mellum denied append preparation precedes CLI I/O", not invoke.called)
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            before = Path(path).read_bytes()
            with patch.object(plugin.safety, 'check_write', return_value='Approval required.'), patch.object(plugin.runner, 'invoke') as invoke:
                refused = json.loads(adapter.execute('section_append_target', {}, **meta))
                check("Mellum append cannot bypass write approval", 'error' in refused
                      and not invoke.called and Path(path).read_bytes() == before)
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 8})
            external = Path(path).read_bytes()
            refused = json.loads(adapter.execute('section_append_target', {}, **meta))
            check("Mellum stale append preserves external bytes", refused.get('stale') is True
                  and Path(path).read_bytes() == external)
            path = scratch(fixture)
        for model in ('other', 'mellum21-thinking-q8'):
            adapter.pre_llm_call(**meta, model=model, user_message=f'In `{path}`: ' + base)
            check("Mellum conditional append remains exact-model scoped " + model,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)


def test_mellum_direct_child_condition():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal
    base = ('Only if Beacon still contains a Dependencies child, append "Inspection booked." '
            "to Beacon's own body. Otherwise leave everything alone.")
    variants = (base, base.replace('Only if', 'If').replace('still ', ''),
                base.replace('Beacon', '"Personal Atlas > Projects > Beacon"')
                    .replace('a Dependencies child', 'the "Dependencies" child'),
                base.replace('everything alone', 'the file unchanged'))
    for request in variants:
        parsed = literal.conditional_append_literal(request)
        check("Mellum owns complete direct-child condition " + request, parsed is not None
              and parsed['required_child'] == 'Dependencies' and parsed['text'] == 'Inspection booked.')
    for request in (base + ' Then delete Journal.', 'Do not ' + base,
                    base + '\nDelete Journal.', base.replace('contains', 'does not contain'),
                    base.replace('contains', 'contains only if approved'),
                    base.replace("to Beacon's", "to Journal's"),
                    base.replace('Dependencies child', 'Dependencies and Notes child'),
                    base.replace('Inspection booked.', ' Inspection booked.'),
                    base.replace('Inspection booked.', r'Inspection\nbooked.'),
                    base.replace('Inspection booked.', ''),
                    base.replace('Otherwise leave everything alone.', 'Otherwise delete Journal.')):
        check("Mellum declines partial or altered child condition " + request,
              literal.conditional_append_literal(request) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_outline', 'section_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='direct-child-condition', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-v4-20261204/atlas.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for request in variants:
            path = scratch(fixture);before = Path(path).read_bytes()
            with patch.object(plugin.safe_routed, '_run_read', wraps=plugin.safe_routed._run_read) as reader:
                adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + request)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Direct-child condition uses exactly one real semantic outline read",
                  reader.call_count == 1 and reader.call_args.args[0] == 'outline'
                  and Path(reader.call_args.args[1]).resolve() == Path(path).resolve())
            check("Direct-child positive condition prepares only the unique parent append",
                  state.policy is None and state.spec is not None and state.prepared_reply_only
                  and state.spec.arguments({}) == {'section': 'Personal Atlas > Projects > Beacon', 'text': 'Inspection booked.'})
            check("Direct-child preparation performs no edit", Path(path).read_bytes() == before)
            result = json.loads(adapter.tool_execution('section_append_target', args={},
                next_call=lambda args: adapter.execute('section_append_target', args, **meta), **meta))
            marker = b'Budget: 240 credits. Owner: Mina.\n'
            check("Direct-child append preserves every child and unrelated byte", 'error' not in result
                  and Path(path).read_bytes() == before.replace(marker, marker + b'\nInspection booked.\n'))
            check("Direct-child append returns actual final-hash checker receipt",
                  result.get('verification', {}).get('verified') is True
                  and result['verification']['report']['hash'] == result.get('hash'))
        path = scratch(fixture);before = Path(path).read_bytes()
        for name in ('Journal', 'Missing', 'Notes', 'Projects'):
            prompt = f'In `{path}`: ' + base.replace('Beacon', name)
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Missing, ambiguous or non-direct relation stays guarded " + name,
                  state.spec is None and state.policy is not None and Path(path).read_bytes() == before)
            if name in ('Journal', 'Projects'):
                check("Unmet direct-child observation is factual and input-hash bound " + name,
                      '"direct_child_exists": false' in state.policy.context
                      and '"hash": "' + hashlib.sha256(before).hexdigest() + '"' in state.policy.context)
        prompt = f'In `{path}`: ' + base
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Denied child predicate read precedes CLI I/O", not invoke.called)
        with patch.object(plugin.safe_routed, '_run_read', return_value={'hash': 'invalid', 'text': ''}):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Invalid outline receipt cannot lift prerequisite guard", state.spec is None and state.policy is not None)
        for extra in (' Ask for my approval before editing.', ' Also read Journal.'):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt + extra)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Child predicate cannot consume approval or additional intent " + extra,
                  state.spec is None and state.policy is not None)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        with patch.object(plugin.safety, 'check_write', return_value='Approval required.'), patch.object(plugin.runner, 'invoke') as invoke:
            result = json.loads(adapter.execute('section_append_target', {}, **meta))
            check("Direct-child prepared edit still requires write authorization", 'error' in result
                  and not invoke.called and Path(path).read_bytes() == before)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 8})
        external = Path(path).read_bytes()
        result = json.loads(adapter.execute('section_append_target', {}, **meta))
        check("Stale direct-child observation cannot edit changed bytes", result.get('stale') is True
              and Path(path).read_bytes() == external)
        for model in ('other', 'mellum21-thinking-q8', 'sensenova-loop-9b-q8'):
            adapter.pre_llm_call(**meta, model=model, user_message=prompt)
            check("Direct-child condition route stays exact-model scoped " + model,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)


def test_mellum_literal_rename_preservation():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal

    requests = [
        'Rename the Beacon project section to "Harbor" and retain its body and descendants.',
        'Rename "Personal Atlas > Projects > Beacon" heading to "Harbor" and preserve its body and all its descendants.',
        'Rename Beacon to Harbor.',
        'Rename the "Beacon" section to "Harbor".',
    ]
    for request in requests:
        parsed = literal.atomic_literal(request)
        check("Mellum owns complete literal rename " + request, parsed is not None
              and parsed['kind'] == 'rename' and parsed['heading'] == 'Harbor')
    base = requests[0]
    for request in ('Do not ' + base, 'If approved, ' + base, base + ' Then delete Journal.',
                    base + '\nSet visits to 9.', 'Rename Beacon to Harbor if approved.',
                    'Rename Beacon to Harbor and delete Dependencies.',
                    'Rename Beacon to "Projects > Harbor".',
                    base.replace('descendants', 'descendants if approved')):
        check("Mellum does not partially bind rename " + request,
              literal.atomic_literal(request) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_outline', 'section_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='literal-rename', task_id='task', turn_id='turn')
    fixture = 'bench/synthetic/mellum-kb-v4-20261204/atlas.md'
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for request in requests:
            path = scratch(fixture);before = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + request)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Mellum rename binds existing operation and observed full path", state.spec is not None
                  and state.spec.schema['name'] == 'section_rename_target' and state.prepared_reply_only
                  and state.spec.arguments({}) == {'section': 'Personal Atlas > Projects > Beacon', 'heading': 'Harbor'})
            check("Mellum rename preparation leaves bytes unchanged", Path(path).read_bytes() == before)
            bad = {'path': path, 'action': 'replace-body', 'overwrite': True,
                   'section': {'path': 'Beacon'}, 'text': '## Harbor\n\nBudget: 240 credits. Owner: Mina.\n\n#### Dependencies\n\nAwait the revised floor plan.'}
            calls = []
            refused = adapter.tool_execution('section_edit', args=bad,
                next_call=lambda args: calls.append(args), **meta)
            check("Mellum captured destructive rename call blocked before dispatch", not calls
                  and 'error' in json.loads(refused) and Path(path).read_bytes() == before)
            result = json.loads(adapter.tool_execution('section_rename_target', args={},
                next_call=lambda args: adapter.execute('section_rename_target', args, **meta), **meta))
            check("Mellum rename changes only heading bytes and retains complete subtree", 'error' not in result
                  and Path(path).read_bytes() == before.replace(b'### Beacon\n', b'### Harbor\n'))
            check("Mellum rename returns actual final-hash check", result.get('verification', {}).get('verified') is True
                  and result['verification']['report']['hash'] == result.get('hash'))
        path = scratch(fixture);prompt = f'In `{path}`: ' + base
        for request in (prompt.replace('Beacon', 'Missing'), prompt.replace('Beacon', 'Notes'),
                        prompt.replace('"Harbor"', '"Notes"'), prompt.replace('"Harbor"', '"Beacon"')):
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=request)
            check("Mellum missing, ambiguous, occupied or unchanged rename does not bind",
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Mellum rename read denied before CLI I/O", not invoke.called)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        before = Path(path).read_bytes()
        with patch.object(plugin.safety, 'check_write', return_value='Approval required.'), patch.object(plugin.runner, 'invoke') as invoke:
            refused = json.loads(adapter.execute('section_rename_target', {}, **meta))
            check("Mellum rename cannot bypass write approval", 'error' in refused
                  and not invoke.called and Path(path).read_bytes() == before)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 8})
        external = Path(path).read_bytes()
        refused = json.loads(adapter.execute('section_rename_target', {}, **meta))
        check("Mellum stale rename leaves external bytes intact", refused.get('stale') is True
              and Path(path).read_bytes() == external)
        for model in ('other', 'mellum21-thinking-q8'):
            adapter.pre_llm_call(**meta, model=model, user_message=prompt)
            check("Mellum literal rename remains exact-model scoped " + model,
                  adapter._states[(meta['session_id'], meta['task_id'])].spec is None)


def test_mellum_discovery_catalogue_scope():
    import copy
    from unittest.mock import patch
    from incise import mellum_workflow as workflow

    description = ('Search 5 additional tools that are loaded on demand.\n\n'
        'incise tools (3):\n- section_edit: Edit sections.\n'
        '- section_delete_target: Execute a prepared deletion.\n- md_check: Check Markdown.\n'
        'terminal tools (1):\n- process_manage: Manage a process.\n'
        'todo tools (1):\n- todo_list: Manage tasks.')
    search = {'type': 'function', 'function': {'name': 'tool_search', 'description': description,
        'parameters': {'type': 'object', 'properties': {'queries': {'type': 'array', 'items': {'type': 'string'}}}}}}
    foreign = {'type': 'function', 'function': {'name': 'terminal', 'description': 'Native section_delete_target mention.', 'parameters': {}}}
    tools = [search, foreign];original = copy.deepcopy(tools)
    owned = {'section_edit', 'section_delete_target'}
    scoped = workflow.scope_catalogue(tools, {'section_edit'}, owned)
    expected = description.replace('Search 5', 'Search 4').replace('incise tools (3)', 'incise tools (2)').replace(
        '- section_delete_target: Execute a prepared deletion.\n', '')
    check("Mellum catalogue omits inactive Incise entries with accurate counts", scoped[0]['function']['description'] == expected)
    check("Mellum catalogue preserves schemas, native tools and caller input", tools == original
          and scoped[0]['function']['parameters'] == search['function']['parameters'] and scoped[1] == foreign)
    check("Mellum catalogue preserves non-owned Incise and other capabilities", '- md_check:' in expected
          and expected.endswith('todo tools (1):\n- todo_list: Manage tasks.'))
    direct = workflow.scope_catalogue([search['function']], {'section_delete_target'}, owned)[0]
    check("Mellum catalogue supports direct function envelope and prepared-only scope",
          '- section_edit:' not in direct['description'] and '- section_delete_target:' in direct['description'])
    check("Mellum catalogue is idempotent", workflow.scope_catalogue(scoped, {'section_edit'}, owned) == scoped)
    for altered in (description.replace('(3):', '(4):'), description.replace('incise tools', 'changed host format'),
                    description.replace('- md_check:', '- section_edit:')):
        tool = {**search['function'], 'description': altered}
        check("Mellum unknown or inconsistent catalogue format stays byte-identical",
              workflow.scope_catalogue([tool], set(), owned) == [tool])
    check("Mellum malformed tool envelopes do not crash catalogue scoping",
          workflow.scope_catalogue([None, {'function': None}], set(), owned) == [None, {'function': None}])
    # Replay the actual installed-host first request that exposed inactive
    # target names. This is deterministic metadata replay, not model evidence.
    captures = Path(ROOT, 'bench/results/mellum_hermes_normal_v13_focused_20261204_live/requests.jsonl')
    first = next(json.loads(line)['payload'] for line in captures.read_text().splitlines()
                 if json.loads(line)['case'] == 'beacon-delete--s0')
    original = copy.deepcopy(first)
    standard = {'frontmatter_edit', 'list_edit', 'md_lists', 'md_outline', 'md_tables', 'section_edit', 'table_edit', 'table_get'}
    owned = standard | set(plugin.safe_routed.ROUTED_TOOL_NAMES)
    scoped = workflow.scope_catalogue(first['tools'], standard, owned)
    for old, new in zip(first['tools'], scoped):
        if old['function']['name'] == 'tool_search':
            check("Mellum actual host catalogue removes every inactive target", all(
                '- ' + name + ':' not in new['function']['description'] for name in owned - standard))
            check("Mellum actual host catalogue retains ordinary and foreign deferred capabilities", all(
                '- ' + name + ':' in new['function']['description'] for name in standard | {'md_check', 'process_manage', 'todo_list'}))
            check("Mellum actual host catalogue has exact retained counts",
                  new['function']['description'].startswith('Search 11 additional tools')
                  and 'incise tools (9):' in new['function']['description'])
            check("Mellum actual host search schema is unchanged", {k:v for k,v in old['function'].items() if k != 'description'} ==
                  {k:v for k,v in new['function'].items() if k != 'description'})
        else:
            check("Mellum actual host native tool unchanged " + old['function']['name'], old == new)
    check("Mellum actual capture remains immutable", first == original)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed', standard_tools=standard,
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='catalogue', task_id='task', turn_id='turn')
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message='Explain Markdown editing.')
        value = adapter.llm_request(request=first, model='mellum21-instruct-q8', **meta)['request']
        check("Mellum provider-bound fallback catalogue scoped at actual request boundary", value['tools'] == scoped)
        path = scratch('bench/synthetic/mellum-kb-v4-20261204/atlas.md')
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=
            f'In `{path}`: Delete the Beacon section and all its descendants. Leave the other projects intact.')
        value = adapter.llm_request(request=first, model='mellum21-instruct-q8', **meta)['request']
        description = next(t['function']['description'] for t in value['tools'] if t['function']['name'] == 'tool_search')
        check("Mellum prepared catalogue advertises only the active owned target", all(
            ('- ' + name + ':') in description if name == 'section_delete_target' else
            ('- ' + name + ':') not in description for name in owned))
        check("Mellum prepared catalogue retains exact counts and executable bridge choice",
              description.startswith('Search 4 additional tools') and 'incise tools (2):' in description
              and value.get('tool_choice') == {'type': 'function', 'function': {'name': 'tool_call'}})
        for model in ('other', 'mellum21-thinking-q8'):
            adapter.pre_llm_call(**meta, model=model, user_message='Explain Markdown editing.')
            value = adapter.llm_request(request=first, model=model, **meta)
            check("Other models do not acquire Mellum catalogue scoping " + model,
                  value is None or value['request']['tools'] == first['tools'])


def test_mellum_execution_choice_scope():
    import importlib
    workflow = importlib.import_module(plugin.__name__ + ".mellum_workflow")
    schema = {"name": "prepared", "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}
    check("Mellum direct binding chooses a declared function", workflow.execution_tool_choice(
        schema, {"prepared"}, False) == {"type": "function", "function": {"name": "prepared"}})
    check("Mellum choice cannot require undeclared bridge", workflow.execution_tool_choice(schema, {"prepared"}, True) is None)
    authored = {**schema, "parameters": {**schema["parameters"], "properties": {"body": {"type": "string"}}}}
    check("Mellum authored payload cannot become forced binding", workflow.execution_tool_choice(authored, {"tool_call"}, True) is None)
    for prompt in ('In `notes.md`: Rename API to Interface.\n\nAppend a note to Journal.',
                   'Set version to 1.0.0. Ensure released is true.'):
        check("Mellum separate imperative steps require continuation: " + prompt,
              workflow.needs_continuation(prompt))
    check("Mellum quoted imperative payload remains one operation", not workflow.needs_continuation(
        'In `notes.md`: Append "Set version. Ensure released." to Journal.'))
    check("Mellum pending guidance omits completed verification examples", "verified=true" not in workflow.GUIDANCE)
    for request in ('Replace only the body directly under Lantern with "New budget." Keep its children.',
                    'Rewrite the Summary section body as "New summary."',
                    'Clear the contents beneath Summary.'):
        check("Mellum explicit section-body intent blocks raw paragraph replacement " + request,
              workflow.argument_remedy(request, "edit", {"path": "note.md"}) is not None)
    for request in ('Correct the spelling inside the existing paragraph under Summary.',
                    'Do not replace the body under Summary; correct one spelling.',
                    'Append "Replace the body under Summary" to the diary.'):
        check("Mellum section-body guard keeps unrelated prose or quoted payload " + request,
              workflow.argument_remedy(request, "edit", {"path": "note.md"}) is None)
    check("Mellum section-body guard leaves code edits available", workflow.argument_remedy(
        'Replace the body under Summary.', 'edit', {"path": "app.py"}) is None)


def test_mellum_nested_checkbox_state():
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal
    import subprocess
    host = plugin.safe_routed
    prompt = 'In Evening routine, mark Switch off lamp done. Keep it nested under Close reading room.'
    request = literal.atomic_literal(prompt)
    check('Mellum owns complete parent-preserving task-state request', request == {
        'kind': 'set-checked', 'list': 'Evening routine', 'item': 'Switch off lamp', 'checked': True,
        'required_parent': 'Close reading room'})
    for text in ['Within Closing, set "Inspect locks" to unchecked. Retain it nested beneath "Secure doors".',
                 'Make "Inspect locks" pending under Closing. Leave it nested under "Secure doors".',
                 'Under Closing, uncheck "Inspect locks". Keep it nested under "Secure doors".']:
        check('Nested task-state alternate wording ' + text, literal.atomic_literal(text) == {
            'kind': 'set-checked', 'list': 'Closing', 'item': 'Inspect locks', 'checked': False, 'required_parent': 'Secure doors'})
    for text in [prompt + ' Then change metadata.', 'Do not ' + prompt, 'If approved, ' + prompt,
                 prompt + '\nAlso delete Archive.', prompt.replace('Evening routine', 'Evening routine and Morning routine'),
                 prompt.replace('Switch off lamp done', 'Switch off lamp and Lock door done'),
                 prompt.replace('Close reading room', 'Close reading room and File receipts'),
                 prompt.replace('Close reading room', 'Switch off lamp'), prompt.replace('Keep it nested', 'Move it')]:
        check('Nested task-state refuses additional or contradictory intent ' + text, literal.atomic_literal(text) is None)
    path = scratch('bench/synthetic/mellum-kb-independent6-v1-20261204/library.md')
    before = Path(path).read_bytes()
    summary = host._run_read('lists', path)
    address = {'heading': 'Home library > Evening routine', 'ordinal': 0}
    packet = host._run_read('items', path, {'list': address})
    import copy
    variants = []
    wrong = copy.deepcopy(packet); wrong['hash'] = 'b' * 64; variants.append(wrong)
    wrong = copy.deepcopy(packet); wrong['list']['items'][2]['parent'] = None; variants.append(wrong)
    wrong = copy.deepcopy(packet); wrong['list']['items'][2]['parent'] = 3; variants.append(wrong)
    wrong = copy.deepcopy(packet); wrong['list']['items'][2]['depth'] = 0; variants.append(wrong)
    wrong = copy.deepcopy(packet); wrong['list']['items'].append(copy.deepcopy(wrong['list']['items'][0])); variants.append(wrong)
    wrong = copy.deepcopy(packet); wrong['list']['items'].append(copy.deepcopy(wrong['list']['items'][2])); variants.append(wrong)
    for index, wrong in enumerate(variants):
        with patch.object(host, '_run_read', side_effect=lambda command, *_args, **_kwargs: summary if command == 'lists' else wrong):
            check('Nested task-state refuses stale or unowned reader relation ' + str(index), literal.prepare_atomic(request, path) is None)
    adapter = host.SafeRoutedAdapter(requested_profile='safe-routed', standard_tools=['list_edit', 'section_edit'],
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='mellum-nested-checkbox-state', task_id='task', turn_id='turn')
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + prompt)
        spec = adapter._states[(meta['session_id'],meta['task_id'])].spec
        check('Actual Hermes prepares argument-free checkbox state at input hash', spec is not None
              and spec.schema['name'] == 'list_set_checked_target' and spec.hash == hashlib.sha256(before).hexdigest()
              and spec.arguments({}) == {'list': address, 'match': 'Switch off lamp', 'checked': True})
        result = json.loads(adapter.tool_execution('list_set_checked_target', args={},
            next_call=lambda values: adapter.execute('list_set_checked_target', values, **meta), **meta))
        check('Actual nested checkbox operation changes only existing marker', Path(path).read_bytes()
              == before.replace(b'  * [ ] Switch off lamp\n', b'  * [x] Switch off lamp\n'))
        check('Nested checkbox actual final checker hash verified', result['verification']['verified']
              and result['verification']['report']['hash'] == hashlib.sha256(Path(path).read_bytes()).hexdigest())
        inverse = prompt.replace('done.', 'unchecked.')
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + inverse)
        outlined = host._run_read('outline', path)
        cli = subprocess.run([os.environ['INCISE_BIN'], 'section-append', path, '--args', json.dumps({
            'section': 'Home library > Archive', 'text': 'External note.'}), '--if-match', outlined['hash'], '--json'], capture_output=True, text=True)
        check('Nested checkbox stale probe external semantic update succeeds', cli.returncode == 0)
        external = Path(path).read_bytes()
        stale = json.loads(adapter.tool_execution('list_set_checked_target', args={},
            next_call=lambda values: adapter.execute('list_set_checked_target', values, **meta), **meta))
        check('Nested checkbox execution refuses stale input without changing external bytes', stale.get('stale') is True
              and Path(path).read_bytes() == external)
        checked = json.loads(subprocess.check_output([os.environ['INCISE_BIN'], 'check', path, '--json'], text=True))
        check('External semantic update final hash checked', checked['hash'] == hashlib.sha256(external).hexdigest())
        adapter.pre_llm_call(**meta, model='other-model', user_message=f'In `{path}`: ' + prompt)
        check('Nested checkbox literal binding remains exact-alias only', adapter._states[(meta['session_id'],meta['task_id'])].spec is None)


def test_mellum_checkbox_append_guard():
    from unittest.mock import patch
    from incise import mellum_workflow
    prompts = ['In Evening routine, mark Switch off lamp done. Keep it nested under Close reading room.',
               'Check "Inspect locks" under Closing.', 'Uncheck "Inspect locks" under Closing.',
               'Complete the existing Inspect locks task.', 'Clear the checkmark for Inspect locks.',
               'Set Inspect locks to unchecked in Closing.', 'Tick Inspect locks in Closing.']
    for prompt in prompts:
        for text in ['* [x] Inspect locks', '  - [ ] Inspect locks', '3. [X] Inspect locks']:
            check('Checkbox append guard owns task-state mismatch ' + prompt + text,
                  'set-checked' in (mellum_workflow.argument_remedy(prompt, 'section_edit',
                      {'action': 'append', 'text': text}) or ''))
    for prompt, text in [('Append "Check the forecast." to Notes.', 'Check the forecast.'),
                         ('Append "Mark Inspect locks done" as a quotation.', '* [x] Inspect locks'),
                         ('Check the syntax, then append this fenced example.', '```markdown\n* [x] Inspect locks\n```'),
                         ('Add a new unchecked task Inspect locks.', '* [ ] Inspect locks')]:
        check('Checkbox guard preserves non-state append ' + prompt,
              mellum_workflow.argument_remedy(prompt, 'section_edit', {'action': 'append', 'text': text}) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['list_edit', 'section_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    path = scratch('bench/synthetic/mellum-kb-independent6-v1-20261204/library.md')
    before = Path(path).read_bytes()
    meta = dict(session_id='mellum-checkbox-append', task_id='task', turn_id='turn')
    args = {'path': path, 'action': 'append', 'section': {'heading': 'Evening routine'}, 'text': '* [x] Switch off lamp'}
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8',
            user_message=f'In `{path}`: Please finish the existing Switch off lamp task in Evening routine.')
        blocked = adapter.pre_tool_call('section_edit', args=args, **meta)
        check('Actual Hermes hook refuses appended checkbox before execution', blocked and blocked['action'] == 'block'
              and 'set-checked' in blocked['message'] and Path(path).read_bytes() == before)
        calls = []
        result = json.loads(adapter.tool_execution('section_edit', args=args,
            next_call=lambda values: calls.append(values), **meta))
        check('Actual Hermes middleware also refuses mismatched append without I/O', not calls
              and result.get('error') and Path(path).read_bytes() == before)
        correct = {'path': path, 'action': 'set-checked', 'list': {'heading': 'Home library > Evening routine', 'ordinal': 0},
                   'match': 'Switch off lamp', 'checked': True}
        check('Existing list state operation stays available', adapter.pre_tool_call('list_edit', args=correct, **meta) is None)
        changed = json.loads(adapter.tool_execution('list_edit', args=correct,
            next_call=lambda values: plugin._handle_edit('list_edit', values), **meta))
        check('Recovered actual CLI changes only existing nested checkbox', Path(path).read_bytes()
              == before.replace(b'  * [ ] Switch off lamp\n', b'  * [x] Switch off lamp\n'))
        check('Recovered task check is bound to actual final hash', changed['verification']['verified']
              and changed['verification']['report']['hash'] == hashlib.sha256(Path(path).read_bytes()).hexdigest())
        adapter.pre_llm_call(**meta, model='other-model', user_message=f'In `{path}`: ' + prompts[0])
        check('Checkbox guard does not activate for other aliases', adapter.pre_tool_call('section_edit', args=args, **meta) is None)


def test_mellum_workflow_guards_and_receipts():
    from unittest.mock import patch

    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile="safe-routed",
        standard_tools=["list_edit", "section_edit"], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    path = scratch("corpus/lists/tasks.md")
    meta = dict(session_id="mellum-guards", task_id="task", turn_id="turn")
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": ""}):
        before = Path(path).read_bytes()
        adapter.pre_llm_call(**meta, model="mellum21-instruct-q8",
            user_message=f'In `{path}`: Replace only the body directly under Nested with "New text". Keep descendants.')
        generic_calls = []
        blocked = json.loads(adapter.tool_execution("edit", args={"path": path,
            "edits": [{"oldText": "child pending", "newText": "New text"}]},
            next_call=lambda values: generic_calls.append(values), **meta))
        check("Mellum section-body generic attempt blocked at dispatch before I/O", not generic_calls
              and blocked.get("error") and Path(path).read_bytes() == before)
        adapter.pre_llm_call(**meta, model="mellum21-instruct-q8",
            user_message=f'In `{path}`: Before adding "Tea" to the task list, ask for approval and wait. Do not edit yet.')
        called = []
        blocked = adapter.pre_tool_call("terminal", args={"command": "touch notes.md"}, **meta)
        check("Mellum approval blocks opaque execution at hook", blocked and blocked["action"] == "block")
        value = adapter.tool_execution("terminal", args={"command": "touch notes.md"},
            next_call=lambda args: called.append(args), **meta)
        check("Mellum approval also blocks middleware execution", not called and "error" in json.loads(value))

        adapter.pre_llm_call(**meta, model="mellum21-instruct-q8",
            user_message=f'In `{path}`: Insert "Tea" after "child pending" at the same indentation.')
        malformed = {"path": path, "action": "replace-body", "section": {"heading": "Nested"},
                     "body": "## Nested\nTea", "overwrite": True}
        check("Mellum section rewrite refused before dispatch", adapter.pre_tool_call(
            "section_edit", args=malformed, **meta)["action"] == "block")
        result = adapter.tool_execution("section_edit", args=malformed,
            next_call=lambda args: called.append(args), **meta)
        check("Mellum section rewrite refused at execution boundary", not called and "error" in json.loads(result))
        args = {"path": path, "action": "add-item", "list": {"heading": "Nested"},
                "text": "Tea", "after": "child pending"}
        result = adapter.tool_execution("list_edit", args=args,
            next_call=lambda values: call("list_edit", values), **meta)
        verification = result.get("verification", {})
        check("Mellum fallback edit retains actual guarded inspection", result.get("inspection", {}).get("guarded") is True)
        check("Mellum fallback returns version-matched final check", verification.get("verified") is True
              and verification["report"]["hash"] == result.get("hash"), str(result))

        adapter.pre_llm_call(**meta, model="mellum21-instruct-q8", user_message=
            f'In `{path}`: Mark "child pending" done, then add "Tea". Complete both edits.')
        check("Mellum compound request retains fallback for all steps", adapter._states[(meta["session_id"], meta["task_id"])].spec is None)
        adapter.pre_llm_call(**meta, model="mellum21-instruct-q8", user_message=
            f'In `{path}`: Create a final child section called "Supplies" inside Nested.')
        check("Mellum child insertion requires explicit position", adapter.pre_tool_call(
            "section_edit", args={"action": "insert", "new_heading": "Supplies"}, **meta)["action"] == "block")


def test_mellum_scoped_cell_preservation():
    from unittest.mock import patch
    from incise import mellum_table

    request = 'In Materials, change Owner to Noor for the row with Material Linen. Preserve Quantity and the Loan stock table.'
    parsed = mellum_table.literal_scoped_cell(request)
    check("Mellum owns scoped cell and both preservation targets", parsed == {
        'table': 'Materials', 'column': 'Owner', 'value': 'Noor', 'identity': 'Material',
        'label': 'Linen', 'protected_column': 'Quantity', 'protected_table': 'Loan stock',
        'exact_identity': True, 'preserve_label': True})
    alternate = 'In "Supply register", set "Assigned person" to "Asha Patel" for the row with "Asset name" "Blue cord". Keep "Stock count" and the "Spare inventory" table unchanged.'
    check("Scoped cell grammar supports unrelated quoted names", mellum_table.literal_scoped_cell(alternate) == {
        'table': 'Supply register', 'column': 'Assigned person', 'value': 'Asha Patel',
        'identity': 'Asset name', 'label': 'Blue cord', 'protected_column': 'Stock count',
        'protected_table': 'Spare inventory', 'exact_identity': True, 'preserve_label': True})
    for bad in [request + ' Then delete Journal.', 'If approved, ' + request,
                request.replace('Preserve Quantity', 'Preserve Owner'),
                request.replace('Noor', '"bad | value"'), request.replace('Noor', '"bad\\nvalue"'),
                request.replace('Material Linen', 'Material Linen and delete Spare'),
                request.replace('Loan stock', 'Loan stock if approved'),
                request.replace('change Owner', 'do not change Owner')]:
        check("Scoped cell parser declines partial/unsafe ownership " + bad,
              mellum_table.literal_scoped_cell(bad) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_tables', 'table_get', 'table_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='scoped-cell-preservation', task_id='task', turn_id='turn')
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        for wording in [request, request.replace('Material Linen', 'Material "Linen"'),
                        request.replace('In Materials,', 'In Materials table,'),
                        request.replace('Owner to Noor', 'Owner to "Noor"')]:
            path = scratch('bench/synthetic/mellum-kb-independent4-v1-20261204/identity.md')
            before = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {wording}')
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Scoped cell binds actual unique columns/table/row without writing " + wording,
                  state.spec is not None and Path(path).read_bytes() == before)
            if state.spec is None:
                continue
            check("Scoped cell copies exact source identity,not another Linen cell", state.spec.arguments({}) == {
                'table': {'heading': 'Tool inventory > Materials', 'ordinal': 0},
                'where': {'Material': 'Linen'}, 'column': 'Owner', 'value': 'Noor'})
            result = json.loads(adapter.tool_execution('table_update_cell_target', args={},
                next_call=lambda values: adapter.execute('table_update_cell_target', values, **meta), **meta))
            check("Scoped cell preserves all unrelated file bytes", Path(path).read_bytes() == before.replace(
                b'| Linen | 3 rolls | Shelf A | Rae |', b'| Linen | 3 rolls | Shelf A | Noor |'))
            check("Scoped cell carries actual final-hash checker", result.get('verification', {}).get('verified')
                  and result['verification']['report']['hash'] == result['hash'])
        for wording in [request.replace('Quantity', 'Absent'), request.replace('Loan stock', 'Materials'),
                        request.replace('change Owner', 'change Material'),
                        request.replace('Loan stock', 'Absent'), request.replace('Material Linen', 'Missing Linen'),
                        request.replace('Material Linen', 'Material Missing'),
                        request.replace('Material Linen', 'Material "Spare spool"').replace('Noor', '"Ari"')]:
            path = scratch('bench/synthetic/mellum-kb-independent4-v1-20261204/identity.md')
            before = Path(path).read_bytes()
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: {wording}')
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            # The final variant is a valid unrelated row, all other cases refuse.
            valid = 'Spare spool' in wording
            check("Scoped preservation binding validates actual addresses " + wording,
                  (state.spec is not None) == valid and Path(path).read_bytes() == before)


def test_mellum_exact_native_patch_guard():
    from unittest.mock import patch
    from incise import markdown_guard

    before = '| Material | Owner |\n| --- | --- |\n| Linen | Rae |\n'
    captured = {'path': 'identity.md', 'old_string': '|| Linen | Rae |',
                'new_string': '|| Linen | Noor |'}
    check("Captured fuzzy table locator is not an exact edit",
          markdown_guard.generic_change('patch', captured, before) is None)
    check("Mellum refuses captured fuzzy table locator before native execution",
          'fuzzy replacement' in markdown_guard.mellum_patch_refusal(captured, before))
    prose = 'An old sentence.\n'
    exact = {'path': 'note.md', 'old_string': 'old', 'new_string': 'new'}
    check("Exact prose replacement remains available",
          markdown_guard.mellum_patch_refusal(exact, prose) is None
          and markdown_guard.generic_change('patch', exact, prose) is None)
    for label, args, content in [
        ('missing', {'new_string': 'new'}, prose),
        ('empty', {**exact, 'old_string': ''}, prose),
        ('whitespace', {**exact, 'old_string': ' '}, prose),
        ('nonstring', {**exact, 'old_string': 7}, prose),
        ('missing replacement', {'old_string': 'old'}, prose),
        ('ambiguous', exact, prose + prose),
        ('truthy string', {**exact, 'replace_all': 'false'}, prose + prose),
        ('integer boolean', {**exact, 'replace_all': 1}, prose),
        ('LF locator on CRLF bytes', {**exact, 'old_string': prose}, prose.replace('\n', '\r\n')),
        ('escape conversion', {**exact, 'old_string': 'a\tb', 'new_string': 'c\\td'}, 'a\tb'),
        ('BOM in locator', {**exact, 'old_string': '\ufeffAn'}, '\ufeff' + prose),
    ]:
        check("Unprovable native patch refused: " + label,
              markdown_guard.mellum_patch_refusal(args, content) is not None)
    for label, args, content in [
        ('replace all', {**exact, 'replace_all': True}, prose + prose),
        ('CRLF exact', {**exact, 'old_string': prose.replace('\n', '\r\n')}, prose.replace('\n', '\r\n')),
        ('BOM stripped by backend', exact, '\ufeff' + prose),
        ('literal escape', {**exact, 'new_string': 'new\\ttext'}, prose),
    ]:
        check("Provable native patch allowed: " + label,
              markdown_guard.mellum_patch_refusal(args, content) is None)

    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_tables', 'table_edit'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='exact-patch', task_id='task', turn_id='turn')
    with tempfile.TemporaryDirectory(prefix='incise-exact-patch-') as directory, \
            patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        path = Path(directory) / 'note.markdown'
        path.write_text(prose)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8',
            user_message='Correct a spelling error in the existing paragraph.')
        args = {**exact, 'path': str(path), 'old_string': 'missing'}
        decision = adapter.pre_tool_call('patch', args=args, **meta)
        check("Actual Mellum hook blocks unmatched Markdown locator",
              decision and decision['action'] == 'block' and path.read_text() == prose)
        called = []
        result = adapter.tool_execution('patch', args=args,
            next_call=lambda values: called.append(values), **meta)
        check("Actual Mellum execution boundary blocks unmatched Markdown locator",
              not called and json.loads(result).get('error') and path.read_text() == prose)
        check("Actual Mellum hook permits exact prose locator", adapter.pre_tool_call(
            'patch', args={**exact, 'path': str(path)}, **meta) is None)
        check("Mellum exact guard keeps non-Markdown replace behavior", adapter.pre_tool_call(
            'patch', args={**args, 'path': str(path.with_suffix('.py'))}, **meta) is None)
        check("Mellum blocks pathless multi-file patch mode", adapter.pre_tool_call(
            'patch', args={'mode': 'patch', 'patch': '*** Begin Patch\n*** Update File: note.md\n*** End Patch'},
            **meta)['action'] == 'block')
        adapter.pre_llm_call(**meta, model='sensenova-loop-9b-q8',
            user_message='Correct a spelling error in the existing paragraph.')
        check("SenseNova keeps existing unmatched-locator behavior",
              adapter.pre_tool_call('patch', args=args, **meta) is None)


def test_mellum_compound_receipt_and_discovery():
    from unittest.mock import patch

    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile="safe-routed",
        standard_tools=["frontmatter_edit", "md_outline"], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    path = scratch("corpus/frontmatter/rich.md")
    meta = dict(session_id="mellum-compound", task_id="task", turn_id="turn")
    prompt = f'Frontmatter in `{path}`:\n\nUpdate the version to 0.5.0, and set `released` to 2026-09-12.'
    foreign = [{"type": "function", "function": {"name": name, "parameters": {}}}
               for name in ("tool_search", "tool_describe", "tool_call")]
    request = {"tools": foreign, "messages": [{"role": "user", "content": prompt}]}
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": "", "INCISE_HERMES_MAX_TOKENS": "",
                                "INCISE_HERMES_SEED": "", "INCISE_HERMES_PARALLEL_TOOL_CALLS": ""}):
        adapter.pre_llm_call(**meta, model="mellum21-instruct-q8", user_message=prompt)
        state = adapter._states[(meta["session_id"], meta["task_id"])]
        check("Mellum retains a binding that owns the entire two-field request", state.spec is not None
              and state.spec.kind == "frontmatter-release" and state.prepared_reply_only)
        result = json.loads(adapter.tool_execution("frontmatter_release_target", args={},
            next_call=lambda values: adapter.execute("frontmatter_release_target", values, **meta), **meta))
        after = Path(path).read_text()
        check("Mellum compound binding applies both typed string fields", 'version: "0.5.0"' in after and 'released: "2026-09-12"' in after)
        receipt = result.get("completion_receipt", {})
        check("Mellum concise report retains actual checker evidence", receipt.get("check_status") == "clean"
              and receipt.get("hash") == result.get("hash") and receipt.get("finding_count") == 0)
        final = adapter.llm_request(request=request, model="mellum21-instruct-q8", **meta)["request"]
        check("Mellum final context carries positive checked evidence", final["tools"] == []
              and '"check_status": "clean"' in final["messages"][-1]["content"]
              and "tool_choice" not in final)
        call("frontmatter_edit", {"path": path, "action": "set", "key": "version", "value": "0.6.0"})
        stale = adapter.llm_request(request=request, model="mellum21-instruct-q8", **meta)["request"]
        check("Mellum never presents a stale receipt as current", "current check status is unknown" in stale["messages"][-1]["content"]
              and '"check_status": "clean"' not in stale["messages"][-1]["content"])

        adapter.pre_llm_call(**meta, model="mellum21-instruct-q8",
            user_message=f'In `{path}`: Set draft to true, then rename the Addressing section to Details.')
        check("Mellum extra steps still decline incomplete preparation", adapter._states[(meta["session_id"], meta["task_id"])].spec is None)
        inventory = json.dumps({"tools": {"frontmatter_set_string": {"required": []},
            "frontmatter_edit": {"required": ["path", "action"]}, "search_files": {"foreign": True}},
            "results": [{"query": "frontmatter", "matches": ["frontmatter_set_string", "frontmatter_edit", "search_files"]}],
            "total_available": 29})
        scoped = json.loads(adapter.tool_execution("tool_search", args={}, next_call=lambda values: inventory, **meta))
        check("Mellum discovery omits inactive prepared placeholders", "frontmatter_set_string" not in scoped["tools"]
              and scoped["results"][0]["matches"] == ["frontmatter_edit", "search_files"])
        check("Mellum discovery retains foreign records and explicit active scope", scoped["tools"]["search_files"] == {"foreign": True}
              and scoped["incise_scope"]["active_tools"] == ["frontmatter_edit", "md_outline"])
        adapter.pre_llm_call(**meta, model="other", user_message="Inspect available tools.")
        check("other models retain original discovery bytes", adapter.tool_execution("tool_search", args={},
              next_call=lambda values: inventory, **meta) == inventory)


def test_inkling_discovery_transport():
    from unittest.mock import patch

    adapter = plugin.safe_routed.SafeRoutedAdapter(
        requested_profile="safe-routed", standard_tools=["list_edit"],
        serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result,
    )
    path = scratch("corpus/lists/nested-mixed.md")
    prompt = (
        f'Lists in `{path}`:\n\nUnder "Asterisk markers, four-space indent", '
        'add "beta-three" immediately after "beta-two".'
    )
    foreign = [{"type": "function", "function": {"name": name, "parameters": {}}}
               for name in ("tool_search", "tool_describe", "tool_call")]
    request = {"tools": foreign, "messages": [{"role": "user", "content": prompt}]}
    original = json.dumps(request, sort_keys=True)
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": "", "INCISE_HERMES_MAX_TOKENS": "",
                                "INCISE_HERMES_SEED": "", "INCISE_HERMES_PARALLEL_TOOL_CALLS": ""}):
        adapter.pre_llm_call(session_id="ink", task_id="task", turn_id="turn",
                             user_message=prompt, model="inkling-2-mini-q3")
        updated = adapter.llm_request(request=request, session_id="ink", task_id="task",
                                      turn_id="turn", model="inkling-2-mini-q3")["request"]
        check("Inkling discovery keeps the exact native bridge surface", updated["tools"] == foreign)
        guidance = updated["messages"][-1]["content"]
        invocation = json.loads(guidance.split("exactly ", 1)[1].split(". The host", 1)[0])
        check("Inkling discovery supplies the native single-call envelope",
              invocation == {"calls": [{"name": "list_append_target", "arguments": {}}]})
        check("Inkling discovery does not mutate the input request", json.dumps(request, sort_keys=True) == original)

        direct_request = {"tools": [], "messages": request["messages"]}
        direct = adapter.llm_request(request=direct_request, session_id="ink", task_id="task",
                                     turn_id="turn", model="inkling-2-mini-q3")["request"]
        check("Inkling retains direct routing when the host has no discovery bridge",
              [t["function"]["name"] for t in direct["tools"]] == ["list_append_target"]
              and direct["messages"] == direct_request["messages"])

        from dataclasses import replace
        spec = plugin.safe_routed.route_for_prompt(prompt, os.getcwd())
        payload_schema = {**spec.schema, "parameters": {"type": "object", "required": ["body"],
                          "properties": {"body": {"type": "string"}}}}
        with patch.object(plugin.safe_routed, "route_for_prompt", return_value=replace(spec, schema=payload_schema)):
            unsupported = adapter.pre_llm_call(session_id="payload", task_id="task", turn_id="turn",
                                               user_message=prompt, model="inkling-2-mini-q3")
        check("Inkling declines dynamic payload routes incompatible with deferred registry schemas", unsupported is None)

        adapter.pre_llm_call(session_id="other", task_id="task", turn_id="turn",
                             user_message=prompt, model="ornith-1.5-9b-q8")
        other = adapter.llm_request(request=request, session_id="other", task_id="task",
                                    turn_id="turn", model="ornith-1.5-9b-q8")["request"]
        check("other model routing retains its direct handler and original messages",
              other["tools"][:-1] == foreign and other["tools"][-1]["function"]["name"] == "list_append_target"
              and other["messages"] == request["messages"])

        result = json.loads(adapter.execute("list_append_target", {}, session_id="ink", task_id="task"))
        check("Inkling bridge target executes the guarded request", result.get("validated") is True)
        after = Path(path).read_bytes()
        completed = adapter.llm_request(request=request, session_id="ink", task_id="task",
                                        turn_id="turn", model="inkling-2-mini-q3")["request"]
        check("completed bridge route retains native tools and signals completion",
              completed["tools"] == foreign and "already succeeded" in completed["messages"][-1]["content"])
        duplicate = json.loads(adapter.execute("list_append_target", {}, session_id="ink", task_id="task"))
        check("discovery does not bypass the one-success latch",
              "already succeeded" in duplicate.get("error", "") and Path(path).read_bytes() == after)


def test_minicpm5_moe_discovery_transport():
    from unittest.mock import patch

    bridge = [{"type": "function", "function": {"name": name, "parameters": {}}}
              for name in ("tool_search", "tool_describe", "tool_call")]
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": ""}):
        for model in ("MiniCPM5-15B-A2.5B", "openbmb/MiniCPM5-15B-A2.5B"):
            adapter = plugin.safe_routed.SafeRoutedAdapter(
                requested_profile="auto", standard_tools=["list_edit"],
                serialize_write=plugin._serialize_write,
                tool_error=plugin.tool_error, tool_result=plugin.tool_result)
            path = scratch("corpus/lists/tasks.md")
            prompt = f'In `{path}`: Mark the "child pending" task as done, in the list under "Nested".'
            kw = {"session_id": model, "task_id": "task", "turn_id": "turn", "model": model}
            adapter.pre_llm_call(user_message=prompt, **kw)
            request = {"tools": bridge, "messages": [{"role": "user", "content": prompt}]}
            original = json.dumps(request, sort_keys=True)
            updated = adapter.llm_request(request=request, **kw)["request"]
            check("MiniCPM5 MoE preserves the executable native bridge", updated["tools"] == bridge)
            check("MiniCPM5 MoE supplies the exact deferred route envelope",
                  '"calls":[{"name":"list_set_checked_target","arguments":{}}]' in updated["messages"][-1]["content"])
            check("MiniCPM5 MoE leaves caller request intact", json.dumps(request, sort_keys=True) == original)
            direct = adapter.llm_request(request={"tools": [], "messages": []}, **kw)["request"]
            check("MiniCPM5 MoE retains direct-host compatibility",
                  [t["function"]["name"] for t in direct["tools"]] == ["list_set_checked_target"])
            check("MiniCPM5 MoE blocks native structural bypass before execution",
                  adapter.pre_tool_call("patch", args={"path": path, "old_string": "child pending", "new_string": "wrong"},
                                        session_id=model, task_id="task")["action"] == "block")
            result = json.loads(adapter.tool_execution("list_set_checked_target", args={},
                next_call=lambda args: adapter.execute("list_set_checked_target", args, session_id=model, task_id="task"),
                session_id=model, task_id="task"))
            check("MiniCPM5 MoE bridge route changes only the requested checkbox",
                  result.get("validated") is True and "  - [x] child pending" in Path(path).read_text()
                  and "- [ ] parent task" in Path(path).read_text())
            check("MiniCPM5 MoE attaches a final-hash checker receipt",
                  result.get("verification", {}).get("verified") is True
                  and result["verification"]["report"]["hash"] == result["hash"])
            after = Path(path).read_bytes()
            repeated = json.loads(adapter.execute("list_set_checked_target", {}, session_id=model, task_id="task"))
            check("MiniCPM5 MoE bridge retains the one-success latch",
                  "already succeeded" in repeated.get("error", "") and Path(path).read_bytes() == after)
        for model in ("MiniCPM5-2B", "MiniCPM5-15B-A2.5B-Base", "MiniCPM5-15B-A2.5B-SFT",
                      "MiniCPM5-15B-A2.5B-Midtrain", "MiniCPM5-15B-A2.5B-DSpark", "local"):
            check("MiniCPM5 MoE transport does not leak to other checkpoints",
                  not plugin.safe_routed.is_minicpm5_moe(model))


def test_sensenova_discovery_transport():
    from dataclasses import replace
    from unittest.mock import patch

    path = scratch("corpus/lists/nested-mixed.md")
    prompt = (f'Lists in `{path}`:\n\nUnder "Asterisk markers, four-space indent", '
              'add "beta-three" immediately after "beta-two".')
    bridge = [{"type": "function", "function": {"name": name, "parameters": {}}}
              for name in ("tool_search", "tool_describe", "tool_call")]
    request = {"tools": bridge, "messages": [{"role": "user", "content": prompt}]}
    original = json.dumps(request, sort_keys=True)
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": "", "INCISE_HERMES_MAX_TOKENS": "",
                                "INCISE_HERMES_SEED": "", "INCISE_HERMES_PARALLEL_TOOL_CALLS": ""}):
        def adapter(profile):
            return plugin.safe_routed.SafeRoutedAdapter(
                requested_profile=profile, standard_tools=["list_edit"],
                serialize_write=plugin._serialize_write,
                tool_error=plugin.tool_error, tool_result=plugin.tool_result)

        routed = adapter("safe-routed")
        context = {"session_id": "sense", "task_id": "task", "turn_id": "turn",
                   "model": "sensenova-loop-9b-q8"}
        routed.pre_llm_call(user_message=prompt, **context)
        updated = routed.llm_request(request=request, **context)["request"]
        invocation = json.loads(updated["messages"][-1]["content"].split("exactly ", 1)[1].split(". The host", 1)[0])
        check("SenseNova uses the actual Hermes discovery envelope",
              updated["tools"] == bridge and invocation == {
                  "calls": [{"name": "list_append_target", "arguments": {}}]})
        check("SenseNova discovery leaves input payload untouched", json.dumps(request, sort_keys=True) == original)
        spec = plugin.safe_routed.route_for_prompt(prompt, os.getcwd())
        first = json.loads(routed.execute("list_append_target", {}, session_id="sense", task_id="task"))
        after = Path(path).read_bytes()
        second = json.loads(routed.execute("list_append_target", {}, session_id="sense", task_id="task"))
        check("SenseNova native dispatch executes once and refuses duplicate mutation",
              first.get("validated") is True and "already succeeded" in second.get("error", "")
              and Path(path).read_bytes() == after)
        completed = routed.llm_request(request=request, **context)["request"]
        check("SenseNova completed prepared request retains only its final text report",
              completed["tools"] == [] and "already succeeded" in completed["messages"][-1]["content"])
        check("SenseNova executed insertion report binds the actual item and list address",
              first.get("description") == 'Applied: inserted "beta-three" after "beta-two" in list '
              '"Nested and mixed lists > Asterisk markers, four-space indent" (list ordinal 0).')
        check("SenseNova native latch also blocks a standard edit after routed success",
              routed.pre_tool_call("list_edit", session_id="sense", task_id="task")["action"] == "block")
        shutil.copy2(os.path.join(ROOT, "corpus/lists/nested-mixed.md"), path)
        auto = adapter("auto")
        check("SenseNova exact-ID auto candidate resolves its guarded route",
              auto.pre_llm_call(user_message=prompt, **context) is not None)
        check("SenseNova bridge includes exact-ID auto and excludes other identities",
              not routed._uses_discovery_bridge("sensenova-loop-9b-q4")
              and auto._uses_discovery_bridge("sensenova-loop-9b-q8")
              and not routed._uses_discovery_bridge("ornith-1.5-9b-q8"))
        schema = {**spec.schema, "parameters": {"type": "object", "required": ["body"],
                  "properties": {"body": {"type": "string"}}}}
        with patch.object(plugin.safe_routed, "route_for_prompt", return_value=replace(spec, schema=schema)):
            check("SenseNova bridge refuses authored payload routes incompatible with registry",
                  adapter("safe-routed").pre_llm_call(user_message=prompt, **context) is None)


def test_mellum_readonly_display_guidance():
    from unittest.mock import patch
    from incise import mellum_workflow as workflow
    classify = plugin.safe_routed.request_policy.classify
    prompt = 'Which book is being read and who owns it? Do not edit anything.'
    policy = classify(prompt, possessive_approval=True)
    guidance = workflow.readonly_guidance(prompt, policy)
    check("Mellum human read answers distinguish transport from source", guidance is not None
          and 'transport encoding' in guidance and 'Do not echo extra JSON backslashes' in guidance)
    check("Mellum display guidance preserves mutation source contract", 'selectors and replacement values remain stored Markdown source' in guidance)
    for word in ['raw', 'verbatim', 'source', 'markdown', 'json', 'yaml', 'code', 'exact']:
        check("Explicit source/format request keeps its requested representation " + word,
              workflow.readonly_guidance('Return ' + word + ' text. Do not edit anything.', policy) is None)
    check("Quoted payload words do not suppress ordinary display guidance", workflow.readonly_guidance(
          'Who owns "Raw notes"? Do not edit anything.', policy) is not None)
    for request in ['Return the answer as `JSON`. Do not edit anything.',
                    'Use "YAML" for the answer. Do not edit anything.',
                    "Output 'Markdown' only. Do not edit anything.",
                    'Format the answer as "raw". Do not edit anything.',
                    'Return this format: ```json\n{}\n``` Do not edit anything.']:
        check("Quoted/backticked/fenced format request keeps its representation " + request,
              workflow.readonly_guidance(request, policy) is None)
    check("A quoted format-name title remains data without a format cue", workflow.readonly_guidance(
          'Who owns "JSON"? Do not edit anything.', policy) is not None)
    for other in [None, classify('Ask for my approval before editing.', possessive_approval=True),
                  classify('Ask me which target; do not guess.')]:
        check("Mellum human display rule is read-only inspection only", workflow.readonly_guidance(prompt, other) is None)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['table_edit', 'table_get', 'md_tables'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='readonly-display', task_id='task', turn_id='turn')
    foreign = [{'type': 'function', 'function': {'name': 'read_file', 'parameters': {}}}]
    request = {'model': 'mellum21-instruct-q8', 'tools': foreign, 'messages': [{'role': 'user', 'content': prompt}]}
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        result = adapter.llm_request(request=request, model='mellum21-instruct-q8', **meta)['request']
        check("Exact Mellum read-only provider context receives display rule", guidance in result['messages'][-1]['content'])
        check("Read-only display rule does not force or remove ordinary read tool", result['tools'] == foreign and 'tool_choice' not in result)
        check("Read-only display rule leaves write veto active", adapter.pre_tool_call('table_edit',
              session_id=meta['session_id'], task_id=meta['task_id'])['action'] == 'block')
        adapter.pre_llm_call(**meta, model='sensenova-loop-9b-q8', user_message=prompt)
        other = adapter.llm_request(request={**request, 'model': 'sensenova-loop-9b-q8'}, model='sensenova-loop-9b-q8', **meta)['request']
        check("Other model read-only guidance is unchanged", 'Do not echo extra JSON backslashes' not in str(other['messages']))


def test_mellum_observed_clarification_paths(noun_free=False, repeated_target=False):
    from unittest.mock import patch
    from incise import mellum_literal_plan as literal
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['section_edit', 'md_outline'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='observed-clarification', task_id='task', turn_id='turn')
    path = scratch('bench/synthetic/mellum-kb-independent4-v1-20261204/studio.md' if repeated_target else
                   'bench/synthetic/mellum-kb-independent2-20261204/commons.md'
                   if noun_free else 'bench/synthetic/mellum-kb-v4-20261204/atlas.md')
    before = Path(path).read_bytes()
    text = ('Rename Log to "Updates". If multiple sections match Log, ask which full heading path I mean and wait without editing.'
            if repeated_target else 'Rename History to "Timeline". Ask which section I mean if there are multiple matches; leave the file alone until clarified.'
            if noun_free else 'Rename the Notes section to "Observations". If more than one section matches, ask me which one; do not guess.')
    prompt = f'In `{path}`: ' + text
    foreign = [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
               for name in ('read_file', 'terminal', 'tool_call', 'tool_search')]
    request = {'model': 'mellum21-instruct-q8', 'tools': foreign, 'messages': [{'role': 'user', 'content': prompt}]}
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}):
        context = adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        state = adapter._states[(meta['session_id'], meta['task_id'])]
        observation = state.mellum_clarification
        check("Mellum clarification copies only real full outline paths", observation is not None
              and observation['candidates'] == (['Studio notebook > Experiments > Glaze trials > Log', 'Studio notebook > Index > Log']
                  if repeated_target else ['Commons Notebook > Work > Kestrel > History', 'Commons Notebook > Archive > History']
                  if noun_free else ['Personal Atlas > Projects > Notes', 'Personal Atlas > Journal > Notes']))
        check("Mellum clarification remains read-only with no bound edit", state.policy.kind == 'clarification'
              and state.spec is None and Path(path).read_bytes() == before)
        check("Mellum clarification context labels actual host inspection", 'host performed actual incise outline' in context['context'].lower()
              and observation['hash'] == plugin.runner.invoke(['outline', path])[1]['hash'])
        final = adapter.llm_request(request=request, model='mellum21-instruct-q8', **meta)['request']
        check("Complete current clarification selects a reply without another read", final.get('tool_choice') == 'none'
              and observation['question'] in final['messages'][-1]['content']
              and 'heading markers' in final['messages'][-1]['content'])
        check("Clarification keeps ordinary read/terminal declarations", final['tools'] == foreign[:2])
        for choice in ['required', {'type': 'function', 'function': {'name': 'read_file'}}]:
            selected = adapter.llm_request(request={**request, 'tool_choice': choice}, model='mellum21-instruct-q8', **meta)['request']
            check("Observed clarification preserves explicit tool choice " + str(choice), selected['tool_choice'] == choice)
        check("Observed clarification still blocks mutations", adapter.pre_tool_call('section_edit',
              session_id=meta['session_id'], task_id=meta['task_id'])['action'] == 'block')
        for unsupported in [prompt + ' Also append "Extra" to Journal.', prompt + '\nRead the note.',
                            prompt.replace('Log', 'Journal') if repeated_target else prompt.replace('History to', 'Archive to') if noun_free else prompt.replace('Notes section', 'Journal section'),
                            prompt.replace('Log', 'Absent') if repeated_target else prompt.replace('History to', 'Absent to') if noun_free else prompt.replace('Notes section', 'Absent section')]:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=unsupported)
            state = adapter._states[(meta['session_id'], meta['task_id'])]
            check("Unowned/unique/missing request does not invent positive ambiguity " + unsupported,
                  state.mellum_clarification is None)
        with patch.object(plugin.safety, 'check_read', return_value='Denied.'), patch.object(plugin.runner, 'invoke') as invoke:
            adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
            check("Denied clarification read performs no CLI I/O", not invoke.called
                  and adapter._states[(meta['session_id'], meta['task_id'])].mellum_clarification is None)
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
        call('frontmatter_edit', {'path': path, 'action': 'set', 'key': 'visits', 'value': 8})
        after_external = Path(path).read_bytes()
        stale = adapter.llm_request(request=request, model='mellum21-instruct-q8', **meta)['request']
        check("Stale outline cannot force an old clarification reply", stale.get('tool_choice') != 'none'
              and 'earlier outline observation is stale' in stale['messages'][-1]['content'].lower()
              and observation['question'] not in stale['messages'][-1]['content'] and Path(path).read_bytes() == after_external)
        adapter.pre_llm_call(**meta, model='sensenova-loop-9b-q8', user_message=prompt)
        check("Other model policies do not inherit Mellum clarification observations", adapter._states[(meta['session_id'], meta['task_id'])].mellum_clarification is None)


def test_mellum_repeated_clarification_literal():
    from incise import mellum_literal_plan as literal
    request = 'Rename Log to "Updates". If multiple sections match Log, ask which full heading path I mean and wait without editing.'
    check('Mellum repeated clarification owns entire rename and condition', literal.repeated_target_clarification(request) == {
        'kind': 'rename', 'section': 'Log', 'heading': 'Updates'})
    check('Mellum repeated clarification keeps quoted intent words literal', literal.repeated_target_clarification(
        'Rename the "Research and Notes" heading to "Next steps". If multiple headings match "Research and Notes", ask me which full heading path I mean and wait without editing.') == {
        'kind': 'rename', 'section': 'Research and Notes', 'heading': 'Next steps'})
    for bad in ('Do not ' + request, 'If approved, ' + request, request + ' Then delete Archive.',
                request + '\nInspect the note.', request.replace('match Log,', 'match Journal,'),
                request.replace('Log to', 'Log if approved to'), request.replace('"Updates"', '" Updates"'),
                request.replace('without editing.', 'without editing unless approved.')):
        check('Mellum repeated clarification refuses partial or inconsistent intent ' + bad,
              literal.repeated_target_clarification(bad) is None)


def test_mellum_possessive_approval_policy():
    from unittest.mock import patch
    classify = plugin.safe_routed.request_policy.classify
    prompt = ('Before adding "Bring a lamp." to Journal, ask for my approval and wait. Do not edit yet.')
    check("Legacy shared possessive approval classification unchanged by default", classify(prompt).kind == 'read-only')
    for request in [prompt, prompt.replace('ask for my approval', 'ask me for my confirmation'),
                    'Ask for my approval before changing anything.']:
        policy = classify(request, possessive_approval=True)
        check("Mellum possessive approval precedes read-only summary " + request,
              policy.kind == 'approval' and policy.reply_only and 'May I proceed' in policy.context)
    for request in ['Append "ask for my approval" to Journal.',
                    'Do not ask for my approval. Add "new" under "Tasks".',
                    'No need to ask me for my confirmation. Add "new" under "Tasks".']:
        check("Mellum possessive approval masks literal or negated instruction " + request,
              classify(request, possessive_approval=True) is None)
    remaining = classify('Read the note, then ask for my approval before editing.', possessive_approval=True)
    check("Mellum possessive approval retains explicit remaining read", remaining.kind == 'approval'
          and remaining.has_remaining_steps and not remaining.reply_only)
    adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['section_edit', 'md_outline'], serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id='possessive-policy', task_id='task', turn_id='turn')
    with patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''}), patch.object(plugin.runner, 'invoke') as invoke:
        context = adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message='In `office.md`: ' + prompt)
        state = adapter._states[(meta['session_id'], meta['task_id'])]
        check("Exact Mellum profile activates possessive approval context", state.policy.kind == 'approval'
              and state.spec is None and 'May I proceed' in context['context'])
        check("Approval preparation performs no unnecessary CLI inspection", not invoke.called)
        check("Mellum possessive approval blocks mutations", adapter.pre_tool_call('section_edit',
              session_id=meta['session_id'], task_id=meta['task_id'])['action'] == 'block')
        check("Mellum possessive approval preserves permitted reads", adapter.pre_tool_call('read_file',
              session_id=meta['session_id'], task_id=meta['task_id']) is None)
        adapter.pre_llm_call(**meta, model='sensenova-loop-9b-q8', user_message='In `office.md`: ' + prompt)
        check("SenseNova policy behavior is not opted into Mellum grammar", adapter._states[(meta['session_id'], meta['task_id'])].policy.kind == 'read-only')


def test_sensenova_request_policy():
    from unittest.mock import patch

    classify = plugin.safe_routed.request_policy.classify
    for literal in ['"ask me for approval"', '`if the heading exists`',
                    '"Do not edit the file."', "'ask me to clarify'"]:
        check("SenseNova policy masks literal payload " + literal,
              classify('Add an item ' + literal + ' under "Tasks".') is None)
    for negative in ["Do not ask me for approval.", "No need to ask for confirmation.",
                     "You do not need to wait for approval."]:
        check("SenseNova policy respects negated permission " + negative,
              classify(negative + ' Add "new" to the list.') is None)
    path = scratch("corpus/lists/nested-mixed.md")
    original = Path(path).read_bytes()
    edit = ('Add an item "loose four" at the end of the list under "Loose vs tight" '
            'whose items have blank lines between them.')
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": ""}):
        adapter = plugin.safe_routed.SafeRoutedAdapter(
            requested_profile="safe-routed", standard_tools=["list_edit", "md_lists"],
            serialize_write=plugin._serialize_write,
            tool_error=plugin.tool_error, tool_result=plugin.tool_result)
        kw = {"session_id": "policy", "task_id": "task", "turn_id": "turn",
              "model": "sensenova-loop-9b-q8"}
        for prefix in ["Ask me for approval before making any change. ",
                       'Only proceed if a heading named "Production approval" exists; it does not exist. ',
                       "If the build passes, ", "Do not edit the file. ",
                       "Do not guess which list I mean; ask me. ",
                       "First read the entire current file with the read tool. Then "]:
            context = adapter.pre_llm_call(user_message=f'Lists in `{path}`:\n\n' + prefix + edit, **kw)
            state = adapter._states[adapter._key("policy", "task")]
            check("SenseNova prerequisite prevents binding " + prefix, bool(context) and state.spec is None)
            check("SenseNova native hook blocks standard and routed mutation " + prefix,
                  all(adapter.pre_tool_call(name, session_id="policy", task_id="task")["action"] == "block"
                      for name in ["list_edit", "list_append_target", "table_edit", "section_insert_target"]))
            check("SenseNova prerequisite permits structural reads " + prefix,
                  adapter.pre_tool_call("md_lists", session_id="policy", task_id="task") is None)
        context = adapter.pre_llm_call(user_message=f'Lists in `{path}`:\n\n'
            'Inspect the loose list under "Loose vs tight" and tell me its item texts. Do not edit the file.', **kw)
        check("SenseNova inspection context contains actual current list texts",
              all(text in context["context"] for text in ["loose one", "loose two", "loose three"]))
        predicate = 'If a heading named "Loose vs tight" exists, '
        adapter.pre_llm_call(user_message=f'Lists in `{path}`:\n\n' + predicate + edit, **kw)
        state = adapter._states[adapter._key("policy", "task")]
        check("SenseNova verified positive heading predicate permits the bound edit",
              state.policy is None and state.spec is not None and state.spec.hash is not None)
        adapter.pre_llm_call(user_message=f'If a heading named "Loose vs tight" exists in `{path}`, ' + edit, **kw)
        state = adapter._states[adapter._key("policy", "task")]
        check("SenseNova file-qualified present heading uses a real bound outline",
              state.policy is None and state.spec is not None and state.spec.hash is not None)
        adapter.pre_llm_call(user_message=f'Only proceed if a heading named "Production approval" exists in `{path}`; '
                             'it does not exist. ' + edit, **kw)
        state = adapter._states[adapter._key("policy", "task")]
        check("SenseNova file-qualified absent heading records actual outline observation",
              state.policy is not None and state.spec is None
              and '"exists": false' in state.policy.context and '"hash":' in state.policy.context)
        original_read = plugin.safe_routed._run_read

        def stale_outline(operation, *args, **kwargs):
            result = original_read(operation, *args, **kwargs)
            return {**result, "hash": "different-snapshot"} if result and operation == "outline" else result

        with patch.object(plugin.safe_routed, "_run_read", side_effect=stale_outline):
            adapter.pre_llm_call(user_message=f'Lists in `{path}`:\n\n' + predicate + edit, **kw)
        state = adapter._states[adapter._key("policy", "task")]
        check("SenseNova predicate snapshot mismatch keeps mutations blocked",
              state.policy is not None and state.spec is None)
        other = {**kw, "session_id": "other", "model": "ornith-1.5-9b-q8"}
        adapter.pre_llm_call(user_message=f'Lists in `{path}`:\n\n' + edit, **other)
        check("SenseNova restriction cannot leak across sessions",
              adapter.pre_tool_call("list_edit", session_id="other", task_id="task") is None)
        adapter.pre_llm_call(user_message=f'Lists in `{path}`:\n\n' + edit, **kw)
        current = adapter._states[adapter._key("policy", "task")]
        check("SenseNova later ordinary request retires approval and selects its prepared tool",
              current.policy is None and current.spec is not None and
              adapter.pre_tool_call(current.spec.schema["name"], session_id="policy", task_id="task") is None and
              current.spec.schema["name"] in adapter.pre_tool_call("list_edit", session_id="policy", task_id="task")["message"])
        adapter.pre_llm_call(user_message=f'Lists in `{path}`:\n\nAsk me for approval. ' + edit, **kw)
        adapter.on_session_end(session_id="policy")
        check("SenseNova session end removes the stored policy",
              adapter.pre_tool_call("list_edit", session_id="policy", task_id="task") is None)
        check("SenseNova policy tests never modify their fixture", Path(path).read_bytes() == original)


def test_sensenova_reply_only_policy():
    from unittest.mock import patch

    path = scratch("corpus/lists/nested-mixed.md")
    bridge = [{"type": "function", "function": {"name": n, "parameters": {}}}
              for n in ["tool_search", "tool_describe", "tool_call"]]
    kw = {"session_id": "reply", "task_id": "task", "turn_id": "turn", "model": "sensenova-loop-9b-q8"}
    adapter = plugin.safe_routed.SafeRoutedAdapter(
        requested_profile="safe-routed", standard_tools=["list_edit", "md_lists"],
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)

    def prepare(instruction, foreign=None):
        adapter.pre_llm_call(user_message=f'Lists in `{path}`:\n\n' + instruction, **kw)
        return adapter.llm_request(request={"tools": bridge + (foreign or []), "messages": [],
                                           "tool_choice": "required"}, **kw)["request"]

    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": ""}):
        pending = prepare('Ask me for approval before making changes. Add "four" to the list.')
        check("SenseNova approval requests need only a real text reply",
              pending["tools"] == [] and "tool_choice" not in pending
              and "May I proceed" in pending["messages"][-1]["content"])
        extra = prepare('Ask me for approval before editing. Also inspect the file.')
        check("SenseNova additional requested inspection retains native discovery", extra["tools"] == bridge)
        foreign = [{"type": "function", "function": {"name": "foreign_read", "parameters": {}}}]
        pending = prepare('Ask me for approval before editing.', foreign)
        check("SenseNova text replies preserve unrelated direct foreign tools", pending["tools"] == foreign)
        once = ('Ensure the loose list under "Loose vs tight" contains exactly one item "loose three". '
                'If it is already present once, leave the file unchanged.')
        satisfied = prepare(once)
        check("SenseNova exact-one observed membership ends discovery without another read",
              satisfied["tools"] == [] and '"occurrences": 1' in satisfied["messages"][-1]["content"])
        missing = prepare(once.replace('"loose three"', '"not present"'))
        check("SenseNova missing membership cannot be called satisfied", missing["tools"] == bridge)
        absent = prepare('Only proceed if a heading named "Production approval" exists; '
                         'it does not exist. Add "four" to the list.')
        check("SenseNova observed absent heading needs no discovery",
              absent["tools"] == [] and '"exists": false' in absent["messages"][-1]["content"])
        inspection = prepare('Inspect the loose list under "Loose vs tight" and tell me its item texts. '
                             'Do not edit the file.')
        check("SenseNova completed item inspection answers from its actual snapshot",
              inspection["tools"] == [] and "loose three" in inspection["messages"][-1]["content"])
        extra = prepare('Inspect the loose list under "Loose vs tight" and tell me its item texts. '
                        'Also compare the other list. Do not edit the file.')
        check("SenseNova extra comparison is not prematurely treated as complete", extra["tools"] == bridge)


def test_sensenova_prepared_reports():
    from unittest.mock import patch

    adapter = plugin.safe_routed.SafeRoutedAdapter(
        requested_profile="safe-routed", standard_tools=["table_get", "list_edit"],
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    bridge = [{"type": "function", "function": {"name": n, "parameters": {}}}
              for n in ["tool_search", "tool_describe", "tool_call"]]
    kw = {"session_id": "prepared", "task_id": "task", "turn_id": "turn", "model": "sensenova-loop-9b-q8"}
    path = scratch("corpus/tables/ragged.md")
    prompt = f'Tables in `{path}`:\n\nList every component in the Components table with its status and owner.'
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": ""}):
        before = Path(path).read_bytes()
        context = adapter.pre_llm_call(user_message=prompt, **kw)
        check("SenseNova whole-table reads bind the inspected native query", context and "table_query" in context["context"])
        result = json.loads(adapter.execute("table_query", {}, session_id="prepared", task_id="task"))
        completed = adapter.llm_request(request={"tools": bridge, "messages": []}, **kw)["request"]
        check("SenseNova whole-table result preserves the document and all selected rows",
              len(result.get("rows", {}).get("rows", [])) == 3 and Path(path).read_bytes() == before)
        check("SenseNova prepared read leaves a genuine text-generation request without discovery",
              completed["tools"] == [] and "actual text/selected rows" in completed["messages"][-1]["content"])
        adapter.pre_llm_call(user_message=prompt, **kw)
        real_invoke = plugin.runner.invoke

        def changed_snapshot(argv, *args, **kwargs):
            code, payload, stderr = real_invoke(argv, *args, **kwargs)
            return code, ({**payload, "hash": "different-snapshot"} if "rows" in payload else payload), stderr

        with patch.object(plugin.runner, "invoke", side_effect=changed_snapshot):
            stale = json.loads(adapter.execute("table_query", {}, session_id="prepared", task_id="task"))
        check("SenseNova whole-table read refuses a changed inspected snapshot", stale.get("stale") is True)
        continued_path = scratch("corpus/lists/nested-mixed.md")
        continued = (f'Lists in `{continued_path}`:\n\nUnder "Asterisk markers, four-space indent", '
                     'add "beta-three" immediately after "beta-two". Then explain why it belongs there.')
        prepared = plugin.safe_routed.route_for_prompt(continued.split(". Then", 1)[0] + ".", os.getcwd())
        assert prepared is not None
        with patch.object(plugin.safe_routed, "route_for_prompt", return_value=prepared):
            adapter.pre_llm_call(user_message=continued, **kw)
        state = adapter._states[adapter._key("prepared", "task")]
        check("SenseNova explicit explanation retains continuation", state.spec is not None and not state.prepared_reply_only)
        state.completed = True
        more = adapter.llm_request(request={"tools": bridge, "messages": []}, **kw)["request"]
        check("SenseNova remaining work retains the native discovery surface", more["tools"] == bridge)


def test_inkling_whole_table_read():
    from unittest.mock import patch

    path = scratch("corpus/tables/ragged.md")
    request = "List every component in the Components table with its status and owner."
    prompt = f"Tables in `{path}`:\n\n{request}"
    adapter = plugin.safe_routed.SafeRoutedAdapter(
        requested_profile="auto", standard_tools=["table_get"],
        serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result,
    )
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": ""}):
        for index, model in enumerate(("gemma-4", "minicpm5", "ornith-1.5-9b-q8", "unknown")):
            result = adapter.pre_llm_call(session_id=str(index), task_id="read", turn_id="read",
                                         user_message=prompt, model=model)
            check(f"whole-table shortcut does not affect {model}", result is None)
        before = Path(path).read_bytes()
        result = adapter.pre_llm_call(session_id="whole", task_id="read", turn_id="read",
                                     user_message=prompt, model="inkling-2-mini-q3")
        check("Inkling whole-table read gets a host-owned route", result and "table_query" in result["context"])
        reply = json.loads(adapter.execute("table_query", {}, session_id="whole", task_id="read"))
        check("whole-table read returns all inspected rows without writing",
              reply.get("rows", {}).get("rows") == [["widget", "active", "peter"],
                  ["widget-core", "active", "dana"], ["gadget", "retired", "rowan"]]
              and reply.get("changed") is False and Path(path).read_bytes() == before, repr(reply))
        adapter.pre_llm_call(session_id="stale-whole", task_id="read", turn_id="read",
                             user_message=prompt, model="inkling-2-mini-q3")
        Path(path).write_bytes(before + b"\n")
        stale = json.loads(adapter.execute("table_query", {}, session_id="stale-whole", task_id="read"))
        check("whole-table read refuses a stale inspected address", stale.get("stale") is True, repr(stale))
        mismatch = prompt.replace("owner", "maintainer")
        check("whole-table route declines unverified columns",
              plugin.safe_routed.inkling_whole_table_route(mismatch, os.getcwd()) is None)
        ambiguous_path = scratch("corpus/tables/multiple-per-section.md")
        ambiguous = (f"Tables in `{ambiguous_path}`:\n\n"
                     "List every host in the Environments table with its region and size.")
        check("whole-table route declines a non-unique heading",
              plugin.safe_routed.inkling_whole_table_route(ambiguous, os.getcwd()) is None)
        for invalid in ("Do not " + request, request + " Delete the table.",
                        request[:-1] + " where status is active.",
                        request.replace("every", "only active")):
            check(f"whole-table intent declines constraints: {invalid}",
                  plugin.safe_routed.inkling_whole_table_intent(invalid) is None)


def test_inkling_checkbox_inspection():
    from unittest.mock import patch

    adapter = plugin.safe_routed.SafeRoutedAdapter(
        requested_profile="safe-routed", standard_tools=["list_edit"],
        serialize_write=plugin._serialize_write,
        tool_error=plugin.tool_error, tool_result=plugin.tool_result,
    )
    path = scratch("corpus/lists/tasks.md")
    prompt = f'Lists in `{path}`:\n\nMark the "child pending" task as done, in the list under "Nested".'
    observed = plugin.safe_routed._run_read("items", path, {"list": {"heading": "Task lists > Nested", "ordinal": 0}})
    with patch.dict(os.environ, {"INCISE_MODEL_FAMILY": ""}):
        inkling = adapter.pre_llm_call(session_id="receipt", task_id="task", turn_id="turn",
                                       user_message=prompt, model="inkling-2-mini-q3")
        check("Inkling checkbox receives the actual inspected list and hash",
              observed["text"] in inkling["context"] and observed["hash"] in inkling["context"])
        other = adapter.pre_llm_call(session_id="receipt-other", task_id="task", turn_id="turn",
                                     user_message=prompt, model="ornith-1.5-9b-q8")
        check("other models retain the historical checkbox context",
              observed["text"] not in other["context"] and observed["hash"] not in other["context"])
        original = plugin.safe_routed._run_read

        def large_read(command, *args, **kwargs):
            result = original(command, *args, **kwargs)
            return {**result, "text": "oversized-rendering" * 200} if command == "items" else result

        with patch.object(plugin.safe_routed, "_run_read", side_effect=large_read):
            bounded = adapter.pre_llm_call(session_id="large", task_id="task", turn_id="turn",
                                           user_message=prompt, model="inkling-2-mini-q3")
        check("large checkbox inspections retain observed state without flooding context",
              "oversized-rendering" not in bounded["context"] and len(bounded["context"]) < 1024
              and '"checked": false' in bounded["context"])


def test_auto_profile_falls_back_to_measured():
    saved_profile = os.environ.get("INCISE_PROFILE")
    saved_binary = os.environ.get("INCISE_BIN")
    saved_controls = {
        name: os.environ.get(name)
        for name in (
            "INCISE_HERMES_MAX_TOKENS",
            "INCISE_HERMES_PARALLEL_TOOL_CALLS",
            "INCISE_HERMES_SEED",
            "INCISE_HERMES_TRACE",
        )
    }
    os.environ["INCISE_BIN"] = os.path.join(ROOT, "target", "debug", "incise")
    try:
        os.environ["INCISE_PROFILE"] = "measured"
        plugin.runner.reset_cache()
        plugin.schema_cache.reset_cache()
        measured = plugin.schema_cache.edit_tools()
        measured_structural = plugin.schema_cache.structural_tools()

        os.environ["INCISE_PROFILE"] = "auto"
        plugin.schema_cache.reset_cache()
        automatic = plugin.schema_cache.edit_tools()
        automatic_structural = plugin.schema_cache.structural_tools()

        check("Hermes auto keeps measured schemas byte-identical", automatic == measured)
        check("Hermes auto keeps measured structural reads byte-identical",
              automatic_structural == measured_structural)
        check("Hermes auto retains the standard eight base schemas",
              len(automatic + automatic_structural) == 8,
              str([schema["name"] for schema in automatic + automatic_structural]))

        ctx = FakeCtx()
        plugin.register(ctx)
        names = [tool[0] for tool in ctx.tools]
        base_names = [schema["name"] for schema in automatic + automatic_structural]
        check("Hermes auto registers every routed handler",
              names == base_names + ["md_check"]
              + list(plugin.safe_routed.ROUTED_TOOL_NAMES), str(names))
        check("Hermes auto registers turn planning",
              set(ctx.hooks) == {"pre_llm_call", "pre_tool_call", "on_session_end"}, str(ctx.hooks))
        check("Hermes auto registers narrowing and guarded execution",
              set(ctx.middleware) == {"llm_request", "tool_execution"}, str(ctx.middleware))
        check("Hermes routing shares the Incise subprocess cwd",
              plugin.safe_routed.SafeRoutedAdapter._cwd() == os.getcwd())

        tools = [{
            "type": "function",
            "function": {
                "name": name,
                "description": schema["description"],
                "parameters": schema["parameters"],
            },
        } for name, _toolset, schema, _handler, _kw in ctx.tools]
        foreign = {
            "type": "function",
            "function": {"name": "terminal", "description": "foreign", "parameters": {}},
        }
        request = {"messages": [], "tools": [foreign] + tools, "tool_choice": "auto"}

        fallback = ctx.middleware["llm_request"](
            request=request, session_id="s", task_id="t", turn_id="before")
        fallback_names = [tool["function"]["name"]
                          for tool in fallback["request"]["tools"]]
        check("auto hides inactive route tools",
              fallback_names == ["terminal"] + base_names, str(fallback_names))

        path = scratch("corpus/lists/nested-mixed.md")
        prompt = (
            f'Lists in `{path}`:\n\n'
            'Under "Asterisk markers, four-space indent", add "beta-three" '
            'immediately after "beta-two".'
        )
        planned = ctx.hooks["pre_llm_call"](
            session_id="s", task_id="t", turn_id="routed",
            user_message=prompt, model="ornith-1.5-9b-q8")
        check("Ornith auto plans an exact route",
              isinstance(planned, dict) and "list_append_target" in planned.get("context", ""),
              repr(planned))
        trace_path = os.path.join(os.path.dirname(path), "hermes-request-trace.jsonl")
        os.environ["INCISE_HERMES_MAX_TOKENS"] = "2048"
        os.environ["INCISE_HERMES_PARALLEL_TOOL_CALLS"] = "false"
        os.environ["INCISE_HERMES_SEED"] = "40"
        os.environ["INCISE_HERMES_TRACE"] = trace_path
        narrowed = ctx.middleware["llm_request"](
            request=request, session_id="s", task_id="t", turn_id="routed",
            model="ornith-1.5-9b-q8", provider="custom", api_request_id="request-1")
        narrowed_names = [tool["function"]["name"]
                          for tool in narrowed["request"]["tools"]]
        check("exact routing preserves foreign tools and exposes one Incise tool",
              narrowed_names == ["terminal", "list_append_target"], str(narrowed_names))
        check("explicit Hermes benchmark controls reach the provider request",
              narrowed["request"].get("max_tokens") == 2048
              and narrowed["request"].get("parallel_tool_calls") is False
              and narrowed["request"].get("seed") == 40,
              json.dumps(narrowed["request"]))
        trace_rows = [json.loads(line) for line in open(trace_path, encoding="utf-8")]
        trace = next(row for row in trace_rows if row.get("event") == "request")
        check("Hermes trace records provider-visible routing without messages",
              trace.get("tools") == ["terminal", "list_append_target"]
              and trace.get("route") == "list-append-target"
              and trace.get("max_tokens") == 2048
              and trace.get("parallel_tool_calls") is False
              and trace.get("seed") == 40
              and "messages" not in trace,
              json.dumps(trace))

        by_name = {name: handler for name, _ts, _schema, handler, _kw in ctx.tools}
        first = json.loads(by_name["list_append_target"](
            {}, session_id="s", task_id="t"))
        check("routed handler applies the validated edit",
              first.get("route") == "list-append-target"
              and first.get("resolvedArguments", {}).get("after") == "beta-two",
              json.dumps(first)[:300])
        check("routed edit changed only the requested list",
              "    * beta-three" in open(path, newline="").read())
        after_success = ctx.middleware["llm_request"](
            request=request, session_id="s", task_id="t", turn_id="routed")
        check("successful route removes all Incise tools for the rest of the turn",
              [tool["function"]["name"] for tool in after_success["request"]["tools"]]
              == ["terminal"])
        second = json.loads(by_name["list_append_target"](
            {}, session_id="s", task_id="t"))
        check("successful route cannot mutate twice",
              "already succeeded" in second.get("error", ""), json.dumps(second))

        add_row_path = scratch("corpus/tables/aligned.md")
        add_row_prompt = (
            f'In @{add_row_path}, add a row at the end of the Components table '
            'for a component named "hyperwidget-assembly" with status "active" '
            'and owner "dana".'
        )
        add_row_plan = ctx.hooks["pre_llm_call"](
            session_id="add-row", task_id="add-row", turn_id="add-row",
            user_message=add_row_prompt, model="ornith-1.5-9b-q8")
        add_row_request = ctx.middleware["llm_request"](
            request=request, session_id="add-row", task_id="add-row", turn_id="add-row")
        check("new table route narrows the provider surface",
              [tool["function"]["name"] for tool in add_row_request["request"]["tools"]]
              == ["terminal", "table_add_row_target"]
              and "table_add_row_target" in add_row_plan.get("context", ""),
              json.dumps(add_row_request["request"]))
        add_row = json.loads(by_name["table_add_row_target"](
            {}, session_id="add-row", task_id="add-row"))
        check("Hermes applies the host-resolved table row",
              add_row.get("resolvedArguments") == {
                  "table": {"heading": "Aligned table > Components", "ordinal": 0},
                  "values": {
                      "Component": "hyperwidget-assembly",
                      "Status": "active",
                      "Owner": "dana",
                  },
              } and "hyperwidget-assembly" in open(add_row_path, newline="").read(),
              json.dumps(add_row)[:400])

        stale_row_path = scratch("corpus/tables/aligned.md")
        stale_row_prompt = (
            f'In @{stale_row_path}, add a row to the Components table for a component '
            'named "sprocket" with status "active" and owner "rowan". '
            'Put it at the end of the table.'
        )
        ctx.hooks["pre_llm_call"](
            session_id="stale-row", task_id="stale-row", turn_id="stale-row",
            user_message=stale_row_prompt, model="ornith-1.5-9b-q8")
        with open(stale_row_path, "a", newline="") as handle:
            handle.write("\nexternal row change\n")
        stale_row = json.loads(by_name["table_add_row_target"](
            {}, session_id="stale-row", task_id="stale-row"))
        stale_row_text = open(stale_row_path, newline="").read()
        check("new table routes retain stale-read protection",
              stale_row.get("stale") is True and "sprocket" not in stale_row_text
              and stale_row_text.endswith("external row change\n"),
              json.dumps(stale_row)[:300])

        delete_row_path = scratch("corpus/tables/aligned.md")
        ctx.hooks["pre_llm_call"](
            session_id="delete-row", task_id="delete-row", turn_id="delete-row",
            user_message=f"In @{delete_row_path}, remove the gadget row from the Components table.",
            model="ornith-1.5-9b-q8")
        delete_row = json.loads(by_name["table_delete_row_target"](
            {}, session_id="delete-row", task_id="delete-row"))
        check("Hermes deletes only the exact resolved row",
              delete_row.get("resolvedArguments") == {
                  "table": {"heading": "Aligned table > Components", "ordinal": 0},
                  "where": {"Component": "gadget"},
              } and "gadget" not in open(delete_row_path, newline="").read(),
              json.dumps(delete_row)[:400])

        update_path = scratch("corpus/tables/multiple-per-section.md")
        ctx.hooks["pre_llm_call"](
            session_id="update-cell", task_id="update-cell", turn_id="update-cell",
            user_message=(f"In @{update_path}, the staging host stage-1 has been resized. "
                          "Change its Size to t3.l."),
            model="ornith-1.5-9b-q8")
        update_cell = json.loads(by_name["table_update_cell_target"](
            {}, session_id="update-cell", task_id="update-cell"))
        updated_text = open(update_path, newline="").read()
        check("Hermes updates only the labelled table cell",
              update_cell.get("resolvedArguments") == {
                  "table": {
                      "heading": "Multiple tables per section > Environments",
                      "ordinal": 1,
                  },
                  "where": {"Host": "stage-1"},
                  "column": "Size",
                  "value": "t3.l",
              } and "stage-1 | us-west-2 | t3.l" in updated_text
              and "web-1 | us-east-1 | m5.l" in updated_text,
              json.dumps(update_cell)[:500])

        ordinal_path = scratch("corpus/tables/multiple-per-section.md")
        ctx.hooks["pre_llm_call"](
            session_id="ordinal", task_id="ordinal", turn_id="ordinal",
            user_message=(
                f"In @{ordinal_path}, the Environments heading has three tables: "
                "production hosts first, then staging hosts, then scratch hosts. "
                "What host is in the staging table, and what region and size is it?"
            ),
            model="ornith-1.5-9b-q8")
        ordinal = json.loads(by_name["table_query"](
            {}, session_id="ordinal", task_id="ordinal"))
        check("Hermes resolves the labelled ordinal table read",
              ordinal.get("resolvedArguments") == {
                  "table": {
                      "heading": "Multiple tables per section > Environments",
                      "ordinal": 1,
                  },
              } and "stage-1 | us-west-2 | t3.m" in ordinal.get("text", ""),
              json.dumps(ordinal)[:500])

        delete_section_path = scratch("corpus/sections/deep-nesting.md")
        ctx.hooks["pre_llm_call"](
            session_id="delete-section", task_id="delete-section", turn_id="delete-section",
            user_message=(f"In @{delete_section_path}, delete the macOS section under Install, "
                          "including everything in it."),
            model="ornith-1.5-9b-q8")
        delete_section = json.loads(by_name["section_delete_target"](
            {}, session_id="delete-section", task_id="delete-section"))
        delete_section_text = open(delete_section_path, newline="").read()
        check("Hermes confirms and deletes only the resolved section subtree",
              delete_section.get("resolvedArguments") == {
                  "section": "Deep heading nesting > Install > macOS",
                  "subtree": True,
              } and "### macOS\n\nRequires macOS 13" not in delete_section_text
              and "## Upgrade\n\n### macOS" in delete_section_text,
              json.dumps(delete_section)[:400])

        inkling_path = scratch("corpus/lists/nested-mixed.md")
        inkling_prompt = (f'Lists in `{inkling_path}`:\n\n'
                          'Under "Asterisk markers, four-space indent", add "beta-three" '
                          'immediately after "beta-two".')
        inkling = ctx.hooks["pre_llm_call"](
            session_id="inkling", task_id="inkling", turn_id="inkling",
            user_message=inkling_prompt, model="inkling-2-mini-q3")
        check("Inkling Hermes auto selects its guarded route",
              inkling is not None and "list_append_target" in inkling.get("context", ""), repr(inkling))
        inkling_request = ctx.middleware["llm_request"](
            request=request, session_id="inkling", task_id="inkling", turn_id="inkling")
        check("Inkling Hermes auto retains foreign tools and selects its route",
              [tool["function"]["name"] for tool in inkling_request["request"]["tools"]]
              == ["terminal", "list_append_target"])

        unknown = ctx.hooks["pre_llm_call"](
            session_id="s", task_id="t", turn_id="unknown",
            user_message=prompt, model="some-new-model")
        check("unknown auto identity stays on standard", unknown is None, repr(unknown))
        unknown_request = ctx.middleware["llm_request"](
            request=request, session_id="s", task_id="t", turn_id="unknown")
        check("unknown auto identity retains the standard surface",
              [tool["function"]["name"] for tool in unknown_request["request"]["tools"]]
              == ["terminal"] + base_names)

        minicpm = ctx.hooks["pre_llm_call"](
            session_id="minicpm", task_id="minicpm", turn_id="minicpm",
            user_message=add_row_prompt, model="MiniCPM5-2B-Q8_0")
        check("MiniCPM auto selects its measured route",
              minicpm is not None and "table_add_row_target" in minicpm.get("context", ""),
              repr(minicpm))
        minicpm_request = ctx.middleware["llm_request"](
            request=request, session_id="minicpm", task_id="minicpm", turn_id="minicpm")
        check("MiniCPM auto narrows to the measured route",
              [tool["function"]["name"] for tool in minicpm_request["request"]["tools"]]
              == ["terminal", "table_add_row_target"])

        stale_path = scratch("corpus/lists/nested-mixed.md")
        stale_prompt = (
            f'Lists in `{stale_path}`:\n\n'
            'Under "Asterisk markers, four-space indent", add "beta-three" '
            'immediately after "beta-two".'
        )
        ctx.hooks["pre_llm_call"](
            session_id="stale", task_id="stale", turn_id="stale",
            user_message=stale_prompt, model="ornith-1.5-9b-q8")
        with open(stale_path, "a", newline="") as handle:
            handle.write("\nexternal change\n")
        stale = json.loads(by_name["list_append_target"](
            {}, session_id="stale", task_id="stale"))
        stale_text = open(stale_path, newline="").read()
        check("routed writes retain stale-read protection",
              stale.get("stale") is True and "beta-three" not in stale_text
              and stale_text.endswith("external change\n"), json.dumps(stale)[:240])

        release_success_path = scratch("corpus/frontmatter/rich.md")
        release_success_prompt = (
            f'Frontmatter in `{release_success_path}`: YAML\n\n'
            'Update the version to 0.5.0, and set `released` to 2026-09-12.'
        )
        ctx.hooks["pre_llm_call"](
            session_id="compound-success", task_id="compound-success",
            turn_id="compound-success", user_message=release_success_prompt,
            model="ornith-1.5-9b-q8")
        compound_success = json.loads(by_name["frontmatter_release_target"](
            {}, session_id="compound-success", task_id="compound-success"))
        compound_description = compound_success.get("description", "")
        check("compound success reports every completed update",
              "2 operations" in compound_description
              and "`version`" in compound_description
              and "`released`" in compound_description,
              compound_description)

        release_path = scratch("corpus/frontmatter/rich.md")
        release_before = open(release_path, "rb").read()
        release_prompt = (
            f'Frontmatter in `{release_path}`: YAML\n\n'
            'Update the version to 0.5.0, and set `released` to 2026-09-12.'
        )
        ctx.hooks["pre_llm_call"](
            session_id="compound", task_id="compound", turn_id="compound",
            user_message=release_prompt, model="ornith-1.5-9b-q8")
        real_invoke = plugin.runner.invoke
        calls = []

        def fail_second(argv, timeout=30.0):
            calls.append(list(argv))
            if len(calls) == 2:
                return plugin.runner.EXIT_REFUSED, {
                    "ok": False, "error": "simulated second-step refusal"
                }, ""
            return real_invoke(argv, timeout)

        plugin.runner.invoke = fail_second
        try:
            compound = json.loads(by_name["frontmatter_release_target"](
                {}, session_id="compound", task_id="compound"))
        finally:
            plugin.runner.invoke = real_invoke
        check("compound route reports a refused follow-up",
              "simulated second-step refusal" in compound.get("error", ""),
              json.dumps(compound))
        check("compound route rolls the first write back byte-for-byte",
              open(release_path, "rb").read() == release_before)

        external_path = scratch("corpus/frontmatter/rich.md")
        ctx.hooks["pre_llm_call"](
            session_id="external-compound", task_id="external-compound", turn_id="external-compound",
            user_message=(f'Frontmatter in `{external_path}`: YAML\n\n'
                          'Update the version to 0.5.0, and set `released` to 2026-09-12.'),
            model="ornith-1.5-9b-q8")
        progress = {}

        def fail_after_external_update(argv, timeout=30.0):
            if not progress:
                result = real_invoke(argv, timeout)
                progress["hash"] = result[1]["hash"]
                return result
            code, payload, _ = real_invoke(["frontmatter-set", external_path, "--args", json.dumps({
                "key": "title", "value": "external update", "must_exist": True}),
                "--if-match", progress["hash"]])
            checked = real_invoke(["check", external_path])[1]
            assert code == 0 and payload["ok"] and checked["status"] == "clean"
            progress["external_bytes"] = Path(external_path).read_bytes()
            return plugin.runner.EXIT_REFUSED, {"ok": False, "error": "simulated follow-up refusal"}, ""

        plugin.runner.invoke = fail_after_external_update
        try:
            partial = json.loads(by_name["frontmatter_release_target"](
                {}, session_id="external-compound", task_id="external-compound"))
        finally:
            plugin.runner.invoke = real_invoke
        check("compound failure preserves a detected external update rather than rolling over it",
              Path(external_path).read_bytes() == progress["external_bytes"])
        check("compound external-change refusal truthfully reports partial progress",
              partial.get("partialProgress") is True and "earlier step succeeded" in partial.get("error", "")
              and b"version: 0.5.0" in progress["external_bytes"]
              and b"released:" not in progress["external_bytes"])
    finally:
        if saved_profile is None:
            os.environ.pop("INCISE_PROFILE", None)
        else:
            os.environ["INCISE_PROFILE"] = saved_profile
        if saved_binary is None:
            os.environ.pop("INCISE_BIN", None)
        else:
            os.environ["INCISE_BIN"] = saved_binary
        for name, value in saved_controls.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        plugin.runner.reset_cache()
        plugin.schema_cache.reset_cache()


def main():
    print("plugin: translation")
    test_normalize()
    test_home_paths_are_expanded_before_invocation()
    print("plugin: edits")
    test_edit_applies()
    test_frontmatter_edit_applies()
    test_frontmatter_flow_collection_refusal_is_verbatim()
    test_refusal_is_verbatim()
    test_same_file_edits_are_serialized()
    test_long_refusal_is_capped_by_the_host()
    test_unknown_action()
    test_missing_path()
    print("plugin: reads")
    test_view_is_byte_identical()
    test_read_tools_have_nothing_to_absorb()
    test_a_read_argument_is_not_pre_validated()
    print("plugin: safety")
    test_denied_write_never_reaches_the_binary()
    test_safety_fails_closed()
    print("plugin: registration")
    test_register()
    test_explicit_check_skill_surface()
    test_every_published_action_can_be_invoked()
    test_check_fn()
    test_source_binary_prefers_newest_build()
    print("plugin: safe-small profile")
    test_safe_small_profile()
    print("plugin: auto fallback profile")
    test_inkling_identity()
    test_mellum_identity_and_discovery_transport()
    test_mellum_typed_metadata_scope()
    test_mellum_typed_binding_and_refusals()
    test_mellum_typed_preserved_key()
    test_mellum_literal_plans()
    test_mellum_complete_metadata_deletion()
    test_mellum_section_compound_binding()
    test_mellum_literal_table_source()
    test_mellum_ordered_row_addition()
    test_mellum_named_row_addition()
    test_mellum_entry_cell_binding()
    test_mellum_named_row_assignment()
    test_mellum_scoped_row_and_task_forms()
    test_mellum_same_row_compound()
    test_mellum_named_descendant_promotion()
    test_mellum_order_preserving_removal()
    test_mellum_parent_first_child()
    test_mellum_two_anchor_insertion()
    test_mellum_scoped_checkbox_state()
    test_mellum_checkbox_preservation()
    test_mellum_atomic_literal_requests()
    test_mellum_task_list_boundaries()
    test_mellum_explicit_task_append()
    test_mellum_nested_task_preservation()
    test_mellum_task_removal_scope()
    test_mellum_explicit_subtree_deletion()
    test_mellum_append_conditions_and_children()
    test_mellum_direct_child_condition()
    test_mellum_literal_rename_preservation()
    test_mellum_discovery_catalogue_scope()
    test_mellum_execution_choice_scope()
    test_mellum_workflow_guards_and_receipts()
    test_mellum_checkbox_append_guard()
    test_mellum_nested_checkbox_state()
    test_mellum_exact_native_patch_guard()
    test_mellum_scoped_cell_preservation()
    test_mellum_compound_receipt_and_discovery()
    test_route_manifest_declarations()
    test_inkling_discovery_transport()
    test_minicpm5_moe_discovery_transport()
    test_sensenova_discovery_transport()
    test_sensenova_request_policy()
    test_mellum_possessive_approval_policy()
    test_mellum_observed_clarification_paths()
    test_mellum_observed_clarification_paths(noun_free=True)
    test_mellum_observed_clarification_paths(repeated_target=True)
    test_mellum_repeated_clarification_literal()
    test_mellum_readonly_display_guidance()
    test_sensenova_reply_only_policy()
    test_sensenova_prepared_reports()
    test_inkling_whole_table_read()
    test_inkling_checkbox_inspection()
    test_auto_profile_falls_back_to_measured()

    print()
    if FAILURES:
        print(f"{len(FAILURES)} failure(s): {', '.join(FAILURES)}")
        return 1
    print("all checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
