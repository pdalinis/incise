"""Classify the complete git diff. Unknown paths or uncertain bases require full CI."""
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

DOCS = {"README.md", "LICENSE", "SECURITY.md", "CITATION.cff", "CONTRIBUTING.md", "RELEASING.md"}
INSTRUCTIONS = {"AGENTS.md", "CLAUDE.md", "SKILL.md"}


def classify(paths, force_full=False):
    docs = site = markdown = citation = False
    unknown = []
    for name in paths:
        p = PurePosixPath(name)
        safe = not p.is_absolute() and ".." not in p.parts and p.name not in INSTRUCTIONS
        if safe and name.startswith("site/"):
            site = True
        elif safe and (name in DOCS or
                       name.startswith("docs/") and p.suffix == ".md" or
                       name.startswith(("plugins/", "crates/")) and p.name == "README.md" or
                       name.startswith(".github/release-notes/") and p.suffix == ".md"):
            docs = True
        else:
            unknown.append(name)
        markdown |= p.suffix == ".md"
        citation |= name == "CITATION.cff"
    full = force_full or bool(unknown) or not paths
    return dict(full=full, docs=docs, site=site, markdown=markdown, citation=citation,
                route="full" if full else "docs+site" if docs and site else "site" if site else "docs")


def git(*args):
    return subprocess.check_output(["git", *args])


def ensure_base(base):
    if not re.fullmatch(r"[0-9a-f]{40,64}", base or "") or set(base) == {"0"}:
        raise ValueError("Missing or invalid base SHA")
    if subprocess.run(["git", "cat-file", "-e", base + "^{commit}"], capture_output=True).returncode:
        subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", base], check=True)
    return base


def changed_paths(base):
    ensure_base(base)
    # No rename detection: both old and new names must pass the allowlist.
    return [p for p in git("diff", "--no-renames", "--name-only", "-z", base, "HEAD").decode().split("\0") if p]


def event_base(event_name, event):
    if event_name == "pull_request":
        # checkout uses GitHub's pinned test merge. Compare its actual first parent.
        parents = git("rev-list", "--parents", "-n", "1", "HEAD").decode().split()
        if len(parents) != 3 or parents[2] != event["pull_request"]["head"]["sha"]:
            raise ValueError("Expected the pull request test merge commit")
        return parents[1]
    if event_name == "push":
        return event.get("before")
    if event_name == "merge_group":
        return event["merge_group"]["base_sha"]
    raise ValueError("Manual or unknown event: run full CI")


def main():
    event_name = os.environ.get("GITHUB_EVENT_NAME", "workflow_dispatch")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    base = ""
    try:
        base = ensure_base(event_base(event_name, event))
        paths = changed_paths(base)
        result = classify(paths)
    except (ValueError, KeyError, subprocess.SubprocessError, UnicodeError) as error:
        print(f"Conservative fallback: {error}")
        paths = []
        result = classify([], force_full=True)
    result["base"] = base
    print(json.dumps({**result, "changed_files": paths}))
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        for name, value in result.items():
            print(f"{name}={str(value).lower() if isinstance(value, bool) else value}", file=output)


if __name__ == "__main__":
    main()
