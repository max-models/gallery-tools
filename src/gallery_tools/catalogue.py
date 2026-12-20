"""Catalogues of studies: ``catalogue.yml`` at the root of a studies repository.

A catalogue lists the collections of a repository (folders of studies, grouped by topic or
not). Every study is a folder with ``study.yml``; a gallery-style study also has ``study.py``,
while a code study carries its own environment. ``gallery catalogue`` checks the metadata,
writes the machine-readable index ``catalogue.json`` and fills the tables between the
``<!-- catalogue:table KEY -->`` markers of the READMEs.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from gallery_tools.config import GalleryError
from gallery_tools.study import KINDS

CONFIG = "catalogue.yml"
INDEX = "catalogue.json"
META = "study.yml"
SCRIPT = "study.py"
#: Where the keys of ``papers`` live in the private resources repository.
PAPERS_URL = "https://gitlab.mpcdf.mpg.de/maxlin/resources/-/tree/main/papers/"

#: The keys every ``study.yml`` has.
REQUIRED = ("title", "kind", "codes", "summary", "status")
#: The optional keys every ``study.yml`` may have.
OPTIONAL = ("papers", "order")
#: Gallery-style studies keep the keys of the gallery tools.
GALLERY_REQUIRED = ("category",)
GALLERY_OPTIONAL = (
    "preprint",
    "external_codes",
    "docs_preset",
    "runtime",
    "stub",
    "figures",
    "front_figure",
    "sources",
    "profile",
)
#: Folders never searched for studies.
IGNORED = frozenset(
    {".git", ".venv", "runs", "worktrees", "node_modules", "__pycache__"}
)
TABLE = re.compile(
    r"(<!-- catalogue:table (?P<key>\S+) -->\n)"
    r"(?P<body>.*?)"
    r"(<!-- /catalogue:table -->)",
    re.DOTALL,
)


@dataclass
class Collection:
    """A collection of studies: a folder of the repository.

    Attributes
    ----------
    id : str
        The identifier of the collection, used as the first part of the table keys.
    title : str
        The title of the collection, for people.
    path : str
        The folder of the collection, relative to the root of the repository.
    topics : bool
        Whether the studies sit in topic folders (``<path>/<topic>/<study>/``); a table key is
        then ``<id>/<topic>``, else ``<id>``.
    """

    id: str
    title: str
    path: str
    topics: bool = False


@dataclass
class Catalogue:
    """A catalogue: its title, collections and the extra keys of the gallery studies."""

    root: Path
    title: str
    collections: list[Collection]
    fields: list[str]


@dataclass
class Entry:
    """A study of the catalogue, read from its ``study.yml`` without running anything."""

    folder: Path
    path: str
    collection: str
    topic: str
    layout: str
    meta: dict[str, Any]
    thumbnail: str | None = None
    load_error: str = ""

    @property
    def title(self) -> str:
        """The title of the study."""
        return str(self.meta.get("title", ""))

    @property
    def kind(self) -> str:
        """The kind of study (see ``gallery_tools.study.KINDS``)."""
        return str(self.meta.get("kind", ""))

    @property
    def codes(self) -> list[str]:
        """The Python codes and the external codes of the study."""
        out = [str(c) for c in self.meta.get("codes") or []]
        out += [str(k) for k in (self.meta.get("external_codes") or {})]
        return out

    @property
    def summary(self) -> str:
        """The one-sentence summary of the study."""
        return str(self.meta.get("summary", ""))

    @property
    def status(self) -> str:
        """What the study verifies and what it does not."""
        return str(self.meta.get("status", ""))

    @property
    def papers(self) -> list[str]:
        """The keys of the papers of the private resources repository."""
        return [str(p) for p in self.meta.get("papers") or []]

    @property
    def order(self) -> int:
        """The place of the study in its table, ties broken by path."""
        value = self.meta.get("order", 0)
        return value if isinstance(value, int) and not isinstance(value, bool) else 0

    @property
    def key(self) -> str:
        """The table key of the study (``<collection>/<topic>`` or ``<collection>``)."""
        return f"{self.collection}/{self.topic}" if self.topic else self.collection


def find_root(start: Path | None = None) -> Path:
    """The nearest folder at or above ``start`` that holds ``catalogue.yml``."""
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / CONFIG).is_file():
            return folder
    raise GalleryError(f"no {CONFIG} in {here} or above")


def load(root: Path | None = None) -> Catalogue:
    """Read ``catalogue.yml`` of the repository at ``root`` (default: found from the cwd)."""
    root = find_root(root)
    raw = yaml.safe_load((root / CONFIG).read_text()) or {}
    if "title" not in raw:
        raise GalleryError(f"{CONFIG}: title is required")
    if not isinstance(raw.get("collections"), list):
        raise GalleryError(f"{CONFIG}: collections must be a list")
    collections = []
    for item in raw["collections"]:
        if not isinstance(item, dict):
            raise GalleryError(f"{CONFIG}: every collection must be a mapping")
        for key in ("id", "title", "path"):
            if key not in item:
                raise GalleryError(f"{CONFIG}: collections: {key} is required")
        collections.append(
            Collection(
                id=str(item["id"]),
                title=str(item["title"]),
                path=str(item["path"]),
                topics=bool(item.get("topics", False)),
            )
        )
    return Catalogue(
        root=root,
        title=str(raw["title"]),
        collections=collections,
        fields=[str(f) for f in raw.get("fields") or []],
    )


def _ignored(path: Path) -> bool:
    """Whether a folder is outside the catalogue (hidden, generated or a template)."""
    return path.name.startswith((".", "_")) or path.name in IGNORED


def _walk(base: Path):
    """Yield the folders below ``base`` in sorted order, skipping ignored ones."""
    for folder in sorted(base.iterdir()):
        if not folder.is_dir() or _ignored(folder):
            continue
        yield folder
        yield from _walk(folder)


def _study_folders(base: Path):
    """Yield the folders with a ``study.yml`` at or below ``base``, in sorted order."""
    if (base / META).is_file():
        yield base
        return
    for folder in sorted(base.iterdir()):
        if folder.is_dir() and not _ignored(folder):
            yield from _study_folders(folder)


def discover(catalogue: Catalogue) -> list[Entry]:
    """The studies of the catalogue, found by their ``study.yml`` files."""
    entries: list[Entry] = []
    for collection in catalogue.collections:
        base = catalogue.root / collection.path
        if not base.is_dir():
            raise GalleryError(f"{collection.id}: no folder {collection.path}")
        for folder in _study_folders(base):
            relative = folder.relative_to(catalogue.root).as_posix()
            layout = "gallery" if (folder / SCRIPT).is_file() else "code"
            topic = ""
            if collection.topics:
                topic = folder.parent.relative_to(base).as_posix()
                if topic == ".":
                    topic = ""
            error = ""
            try:
                meta = yaml.safe_load((folder / META).read_text()) or {}
            except yaml.YAMLError as exc:  # pragma: no cover - reported, not raised
                meta = {}
                error = f"study.yml is not valid YAML: {exc}"
            if not isinstance(meta, dict):
                meta = {}
                error = "study.yml must be a mapping"
            thumbnail = (
                catalogue.root / "figures" / collection.id / f"{folder.name}.png"
            )
            entries.append(
                Entry(
                    folder=folder,
                    path=relative,
                    collection=collection.id,
                    topic=topic,
                    layout=layout,
                    meta=meta,
                    thumbnail=(
                        thumbnail.relative_to(catalogue.root).as_posix()
                        if thumbnail.is_file()
                        else None
                    ),
                    load_error=error,
                )
            )
    return sorted(entries, key=lambda e: e.path)


def _metadata_problems(catalogue: Catalogue, entry: Entry) -> list[str]:
    """What is wrong with the ``study.yml`` of a study."""
    out = []
    if entry.load_error:
        out.append(entry.load_error)
    meta = entry.meta
    for key in REQUIRED:
        if key not in meta:
            out.append(f"study.yml needs {key!r}")
    for key in ("title", "summary", "status"):
        value = meta.get(key)
        if key in meta and (not isinstance(value, str) or not value.strip()):
            out.append(f"study.yml: {key!r} must be a non-empty string")
    if entry.kind and entry.kind not in KINDS:
        out.append(f"kind {entry.kind!r} is not one of {sorted(KINDS)}")
    codes = meta.get("codes")
    if "codes" in meta and (
        not isinstance(codes, list) or not all(isinstance(c, str) for c in codes)
    ):
        out.append("study.yml: 'codes' must be a list of names")
    papers = meta.get("papers")
    if "papers" in meta and (
        not isinstance(papers, list) or not all(isinstance(p, str) for p in papers)
    ):
        out.append("study.yml: 'papers' must be a list of paper keys")
    order = meta.get("order")
    if "order" in meta and (isinstance(order, bool) or not isinstance(order, int)):
        out.append("study.yml: 'order' must be an integer")
    allowed = set(REQUIRED) | set(OPTIONAL)
    if entry.layout == "gallery":
        for key in GALLERY_REQUIRED:
            if key not in meta:
                out.append(f"study.yml needs {key!r} (gallery layout)")
        allowed |= set(GALLERY_REQUIRED) | set(GALLERY_OPTIONAL) | set(catalogue.fields)
    unknown = sorted(set(meta) - allowed)
    if unknown:
        out.append(
            f"study.yml: unknown keys {unknown} (catalogue.yml `fields` declares extra ones)"
        )
    return out


def audit(catalogue: Catalogue) -> tuple[list[Entry], list[str]]:
    """The studies and what is wrong with them or with the folders that lack metadata."""
    entries = discover(catalogue)
    found = {e.folder for e in entries}
    problems: list[str] = []
    for entry in entries:
        problems += [f"{entry.path}: {p}" for p in _metadata_problems(catalogue, entry)]
    for collection in catalogue.collections:
        base = catalogue.root / collection.path
        for folder in _walk(base):
            if folder in found or any(parent in found for parent in folder.parents):
                continue
            if (folder / SCRIPT).is_file():
                problems.append(
                    f"{folder.relative_to(catalogue.root).as_posix()}: "
                    f"study.py without {META}"
                )
            elif not collection.topics and folder.parent == base:
                problems.append(
                    f"{folder.relative_to(catalogue.root).as_posix()}: "
                    f"no {META} (a folder of a collection without topics is a study)"
                )
    return entries, problems


def index_data(catalogue: Catalogue, entries: list[Entry]) -> dict[str, Any]:
    """The machine-readable index of the catalogue."""
    studies = []
    for entry in sorted(entries, key=lambda e: e.path):
        item: dict[str, Any] = {
            "id": entry.path,
            "path": entry.path,
            "collection": entry.collection,
            "topic": entry.topic or None,
            "layout": entry.layout,
            "title": entry.title,
            "kind": entry.kind,
            "codes": entry.codes,
            "summary": entry.summary,
            "status": entry.status,
            "papers": entry.papers,
        }
        if entry.thumbnail:
            item["thumbnail"] = entry.thumbnail
        if entry.meta.get("preprint"):
            item["preprint"] = str(entry.meta["preprint"])
        if entry.meta.get("stub"):
            item["stub"] = True
        studies.append(item)
    return {
        "title": catalogue.title,
        "generated_by": "gallery catalogue",
        "collections": [
            {"id": c.id, "title": c.title, "path": c.path}
            for c in catalogue.collections
        ],
        "studies": studies,
    }


def _cell(text: str) -> str:
    """A value of a Markdown table cell, on one line with its pipes escaped."""
    return " ".join(str(text).split()).replace("|", "\\|")


def _papers(keys: list[str]) -> str:
    """The Papers cell: links to the resources repository, or a dash."""
    if not keys:
        return "—"
    return ", ".join(f"[{key}]({PAPERS_URL}{key})" for key in keys)


def _relative(target: Path, folder: Path) -> str:
    """A POSIX path from a README's folder to a target, with a trailing slash for folders."""
    return Path(os.path.relpath(target, folder)).as_posix()


def render_table(
    catalogue: Catalogue,
    collection: Collection,
    entries: list[Entry],
    readme: Path,
) -> str:
    """The Markdown table of one group of studies, for the README at ``readme``."""
    ordered = sorted(entries, key=lambda e: (e.order, e.path))
    if collection.topics:
        lines = [
            "| | Study | Kind | Codes | What it shows | Papers |",
            "| --- | ----- | ---- | ----- | ------------- | ------ |",
        ]
        for entry in ordered:
            if entry.thumbnail:
                source = _relative(catalogue.root / entry.thumbnail, readme.parent)
                picture = f'<img src="{source}" width="180">'
            else:
                picture = "—"
            link = _relative(entry.folder / SCRIPT, readme.parent)
            lines.append(
                f"| {picture} | [{_cell(entry.title)}]({link}) "
                f"| {_cell(entry.kind)} | {_cell(', '.join(entry.codes) or '—')} "
                f"| {_cell(entry.summary)} | {_papers(entry.papers)} |"
            )
        return "\n".join(lines) + "\n"
    lines = [
        "| Study | Kind | Codes | What it is | Papers |",
        "| ----- | ---- | ----- | ---------- | ------ |",
    ]
    for entry in ordered:
        link = _relative(entry.folder, readme.parent) + "/"
        lines.append(
            f"| [{_cell(entry.title)}]({link}) | {_cell(entry.kind)} "
            f"| {_cell(', '.join(entry.codes) or '—')} | {_cell(entry.summary)} "
            f"| {_papers(entry.papers)} |"
        )
    return "\n".join(lines) + "\n"


def _readmes(catalogue: Catalogue) -> list[Path]:
    """Every README of the repository that may hold generated tables."""
    out = []
    for folder, dirs, files in os.walk(catalogue.root):
        dirs[:] = sorted(d for d in dirs if not _ignored(Path(folder) / d))
        if "README.md" in files:
            out.append(Path(folder) / "README.md")
    return sorted(out)


def write(
    catalogue: Catalogue,
    entries: list[Entry],
    *,
    check: bool = False,
) -> list[str]:
    """Write ``catalogue.json`` and the README tables; with ``check``, only report staleness.

    Returns the problems: unknown table keys and, with ``check``, files that differ from what
    the catalogue would write.
    """
    problems: list[str] = []
    index_file = catalogue.root / INDEX
    text = (
        json.dumps(index_data(catalogue, entries), indent=2, ensure_ascii=False) + "\n"
    )
    if check:
        if not index_file.is_file() or index_file.read_text() != text:
            problems.append(f"{INDEX} is out of date; run `gallery catalogue`")
    else:
        index_file.write_text(text)
    groups = {collection.id: collection for collection in catalogue.collections}
    by_key: dict[str, list[Entry]] = {}
    for entry in entries:
        by_key.setdefault(entry.key, []).append(entry)
    for readme in _readmes(catalogue):
        original = readme.read_text()
        if "<!-- catalogue:table " not in original:
            continue

        def replace(match: re.Match[str], readme: Path = readme) -> str:
            key = match.group("key")
            collection = groups.get(key.split("/", 1)[0])
            if collection is None or key not in by_key:
                problems.append(
                    f"{readme.relative_to(catalogue.root)}: unknown table {key}"
                )
                return match.group(0)
            table = render_table(catalogue, collection, by_key[key], readme)
            return match.group(1) + table + match.group(4)

        updated = TABLE.sub(replace, original)
        if updated == original:
            continue
        if check:
            problems.append(
                f"{readme.relative_to(catalogue.root)} is out of date; "
                "run `gallery catalogue`"
            )
        else:
            readme.write_text(updated)
    return problems
