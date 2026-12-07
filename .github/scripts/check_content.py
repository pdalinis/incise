"""Focused source/link checks; Markdown semantics remain owned by Incise."""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import tomllib
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

from ci_changes import changed_paths

ROOT = Path(__file__).resolve().parents[2]
VOID = set("area base br col embed hr img input link meta param source track wbr".split())


def slug(text):
    text = re.sub(r"<[^>]+>|[`*]", "", text).lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def markdown_anchors(text):
    counts, anchors = {}, set(re.findall(r'<a\s+id=[\'"]([^\'"]+)', text))
    for heading in re.findall(r"^#{1,6} (.+)$", text, re.M):
        name = slug(heading)
        number = counts.get(name, 0)
        counts[name] = number + 1
        anchors.add(name + (f"-{number}" if number else ""))
    return anchors


class HTML(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.ids, self.links, self.stack = set(), [], []
        self.feed(text)
        assert not self.stack, f"Unclosed HTML tags: {self.stack}"

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            assert attrs["id"] not in self.ids, f"Duplicate HTML id: {attrs['id']}"
            self.ids.add(attrs["id"])
        for key in ["href", "src"]:
            if attrs.get(key):
                self.links.append(attrs[key])
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        assert self.stack and self.stack.pop() == tag, f"Mismatched closing HTML tag: {tag}"


def local_target(source, link, root=None):
    root = ROOT if root is None else root
    url = urlsplit(link)
    if url.scheme or url.netloc:
        return None
    path = unquote(url.path)
    if path.startswith("/"):
        if not path.startswith("/incise/"):
            raise AssertionError(f"Expected project-site prefix: {link}")
        target = root / "site" / path.removeprefix("/incise/")
    else:
        target = source.parent / path if path else source
    target = target.resolve()
    assert target.is_relative_to(root.resolve()), f"Link escapes repository: {link}"
    if target.is_dir():
        # GitHub directory links in Markdown are valid without an index file.
        if source.suffix != ".html":
            return target
        target /= "index.html"
    assert target.is_file(), f"Missing link target: {source}: {link}"
    if url.fragment and target.suffix in {".md", ".html"}:
        text = target.read_text()
        anchors = HTML(text).ids if target.suffix == ".html" else markdown_anchors(text)
        assert unquote(url.fragment) in anchors, f"Missing fragment: {source}: {link}"
    return target


def check_citation(path):
    import yaml
    data = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    for key in ["cff-version", "message", "title", "authors"]:
        assert data.get(key), f"Citation missing {key}"
    assert data["cff-version"] == "1.2.0"
    assert all(author.get("family-names") or author.get("name") for author in data["authors"])
    package = tomllib.loads((ROOT / "Cargo.toml").read_text())["workspace"]["package"]
    assert data["version"] == package["version"], "Citation version differs from Cargo"
    assert data["repository-code"] == package["repository"]
    assert data["license"] == package["license"]
    from datetime import date
    date.fromisoformat(data["date-released"])


def check(paths, binary=None):
    for name in paths:
        path = ROOT / name
        if not path.is_file():
            continue  # Deleted files have no new content; referrers are checked below.
        if path.suffix == ".md":
            assert binary, "Markdown checking requires the version-matched Incise binary"
            result = subprocess.run([binary, "check", str(path), "--json"], capture_output=True, text=True)
            report = json.loads(result.stdout)
            print(json.dumps(report))
            assert report["hash"] and not any(f["severity"] == "error" for f in report["findings"]), name
        elif name == "CITATION.cff":
            check_citation(path)
    # Validate all README/doc links after removals too, so deleting a linked file fails.
    docs = [ROOT / "README.md", *ROOT.glob("plugins/**/README.md"), *ROOT.glob("crates/**/README.md")]
    docs += list((ROOT / "docs").rglob("*.md"))
    docs += [ROOT / name for name in paths if Path(name).suffix == ".md"]
    for path in sorted(set(docs)):
        if path.is_file():
            for link in re.findall(r"\]\(([^\s)]+)\)", path.read_text()):
                local_target(path, link)
    if any(name.startswith("site/") for name in paths):
        for path in (ROOT / "site").rglob("*.html"):
            for link in HTML(path.read_text()).links:
                local_target(path, link)
        for path in (ROOT / "site").rglob("*.js"):
            subprocess.run(["node", "--check", str(path)], check=True)
        sitemap = ROOT / "site/sitemap.xml"
        if sitemap.exists():
            for loc in ET.parse(sitemap).findall(".//{*}loc"):
                url = urlsplit(loc.text)
                assert url.netloc == "pdalinis.github.io"
                local_target(ROOT / "site/index.html", url.path)
    print("Focused content checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--binary")
    args = parser.parse_args()
    check(changed_paths(args.base), args.binary)
