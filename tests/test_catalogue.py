"""The catalogue of a studies repository: metadata, index and generated README tables."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from gallery_tools import GalleryError, cli
from gallery_tools.catalogue import (
    INDEX,
    audit,
    discover,
    index_data,
    load,
    write,
)


def metadata(**extra):
    """A complete study.yml mapping with the standard keys."""
    return {
        "title": "Example study",
        "kind": "example",
        "codes": ["numpy"],
        "summary": "What the study shows.",
        "status": "Verified on a small case.",
        **extra,
    }


def make_repo(tmp_path: Path) -> Path:
    """A repository with a catalogue, one gallery study and one code study."""
    (tmp_path / "catalogue.yml").write_text(
        yaml.safe_dump(
            {
                "title": "Test studies",
                "fields": ["level"],
                "collections": [
                    {
                        "id": "beam",
                        "title": "Beam studies",
                        "path": "beam",
                        "topics": True,
                    },
                    {
                        "id": "code_studies",
                        "title": "Code studies",
                        "path": "code_studies",
                    },
                ],
            }
        )
    )
    gallery = tmp_path / "beam" / "numerics" / "example_study"
    gallery.mkdir(parents=True)
    (gallery / "study.py").write_text('"""Example study."""\n')
    (gallery / "study.yml").write_text(
        yaml.safe_dump(
            metadata(
                category="Numerics",
                papers=["some_paper"],
                level="introductory",
            )
        )
    )
    (tmp_path / "figures" / "beam").mkdir(parents=True)
    (tmp_path / "figures" / "beam" / "example_study.png").write_bytes(b"")
    code = tmp_path / "code_studies" / "other_study"
    code.mkdir(parents=True)
    (code / "README.md").write_text("# Other study\n")
    (code / "study.yml").write_text(
        yaml.safe_dump(
            metadata(
                title="Other study",
                codes=["picnic", "numpy"],
                summary="A code study with a | pipe.",
                order=1,
            )
        )
    )
    marker = "<!-- catalogue:table beam/numerics -->\nold\n<!-- /catalogue:table -->\n"
    (tmp_path / "README.md").write_text(
        "# Studies\n\n"
        + marker
        + "\n<!-- catalogue:table code_studies -->\nold\n"
        + "<!-- /catalogue:table -->\n"
    )
    (tmp_path / "beam" / "numerics" / "README.md").write_text("# Numerics\n\n" + marker)
    return tmp_path


def test_load_and_discover(tmp_path):
    """The collections, layouts and keys of the studies."""
    root = make_repo(tmp_path)
    catalogue = load(root)
    assert catalogue.title == "Test studies"
    assert catalogue.fields == ["level"]
    entries = discover(catalogue)
    assert [e.path for e in entries] == [
        "beam/numerics/example_study",
        "code_studies/other_study",
    ]
    gallery, code = entries
    assert gallery.layout == "gallery"
    assert gallery.topic == "numerics"
    assert gallery.key == "beam/numerics"
    assert gallery.thumbnail == "figures/beam/example_study.png"
    assert gallery.papers == ["some_paper"]
    assert code.layout == "code"
    assert code.topic == ""
    assert code.key == "code_studies"
    assert code.codes == ["picnic", "numpy"]


def test_audit_and_index(tmp_path):
    """A well-formed catalogue has no problems and a stable JSON index."""
    root = make_repo(tmp_path)
    catalogue = load(root)
    entries, problems = audit(catalogue)
    assert not problems
    index = index_data(catalogue, entries)
    assert index["title"] == "Test studies"
    gallery = index["studies"][0]
    assert gallery["id"] == "beam/numerics/example_study"
    assert gallery["topic"] == "numerics"
    assert gallery["papers"] == ["some_paper"]
    assert gallery["thumbnail"] == "figures/beam/example_study.png"
    code = index["studies"][1]
    assert code["topic"] is None
    assert code["layout"] == "code"


def test_write_tables_and_check(tmp_path):
    """The READMEs get relative links, images and papers; check notices edits."""
    root = make_repo(tmp_path)
    catalogue = load(root)
    entries, problems = audit(catalogue)
    assert not problems
    assert not write(catalogue, entries)
    assert (
        json.loads((root / INDEX).read_text())["studies"][0]["title"] == "Example study"
    )

    topic = (root / "beam" / "numerics" / "README.md").read_text()
    assert '| <img src="../../figures/beam/example_study.png" width="180"> |' in topic
    assert "[Example study](example_study/study.py)" in topic
    assert "[some_paper](https://gitlab.mpcdf.mpg.de/maxlin/resources/" in topic

    top = (root / "README.md").read_text()
    assert "[Example study](beam/numerics/example_study/study.py)" in top
    assert "| Study | Kind | Codes | What it is | Papers |" in top
    assert "[Other study](code_studies/other_study/)" in top
    assert "A code study with a \\| pipe." in top

    assert not write(catalogue, entries, check=True)
    (root / "README.md").write_text(top.replace("What the study shows.", "Old."))
    stale = write(catalogue, entries, check=True)
    assert stale == ["README.md is out of date; run `gallery catalogue`"]
    (root / INDEX).write_text("{}\n")
    assert f"{INDEX} is out of date; run `gallery catalogue`" in write(
        catalogue, entries, check=True
    )


def test_problems(tmp_path):
    """Missing and unknown keys, malformed papers and missing metadata are reported."""
    root = make_repo(tmp_path)
    gallery = root / "beam" / "numerics" / "example_study"
    meta = yaml.safe_load((gallery / "study.yml").read_text())
    del meta["title"]
    meta["unknown_key"] = 1
    meta["papers"] = "not a list"
    (gallery / "study.yml").write_text(yaml.safe_dump(meta))
    bare = root / "beam" / "numerics" / "no_metadata"
    bare.mkdir()
    (bare / "study.py").write_text('"""No metadata."""\n')
    loose = root / "code_studies" / "no_metadata"
    loose.mkdir()
    (loose / "README.md").write_text("# Loose\n")
    template = root / "code_studies" / "_template"
    template.mkdir()
    (template / "README.md").write_text("# Template\n")

    catalogue = load(root)
    entries, problems = audit(catalogue)
    text = "\n".join(problems)
    assert "beam/numerics/example_study: study.yml needs 'title'" in text
    assert "study.yml: unknown keys ['unknown_key']" in text
    assert "'papers' must be a list of paper keys" in text
    assert "beam/numerics/no_metadata: study.py without study.yml" in text
    assert "code_studies/no_metadata: no study.yml" in text
    assert "_template" not in text


def test_unknown_table_key(tmp_path):
    """A README marker that names no group of studies is a problem."""
    root = make_repo(tmp_path)
    (root / "beam" / "numerics" / "README.md").write_text(
        "<!-- catalogue:table beam/nothing -->\nx\n<!-- /catalogue:table -->\n"
    )
    catalogue = load(root)
    entries, _ = audit(catalogue)
    assert write(catalogue, entries) == [
        "beam/numerics/README.md: unknown table beam/nothing"
    ]


def test_config_and_folder_errors(tmp_path):
    """A malformed catalogue.yml or a missing collection folder is an error."""
    with pytest.raises(GalleryError, match="no catalogue.yml"):
        load(tmp_path)
    (tmp_path / "catalogue.yml").write_text("collections: []\n")
    with pytest.raises(GalleryError, match="title is required"):
        load(tmp_path)
    (tmp_path / "catalogue.yml").write_text("title: T\ncollections: 1\n")
    with pytest.raises(GalleryError, match="collections must be a list"):
        load(tmp_path)
    (tmp_path / "catalogue.yml").write_text("title: T\ncollections: [1]\n")
    with pytest.raises(GalleryError, match="every collection"):
        load(tmp_path)
    (tmp_path / "catalogue.yml").write_text(
        "title: T\ncollections: [{id: beam, path: beam}]\n"
    )
    with pytest.raises(GalleryError, match="title is required"):
        load(tmp_path)
    (tmp_path / "catalogue.yml").write_text(
        "title: T\ncollections: [{id: beam, title: Beam, path: nowhere}]\n"
    )
    with pytest.raises(GalleryError, match="no folder nowhere"):
        discover(load(tmp_path))


def test_malformed_metadata(tmp_path):
    """Bad YAML, bad types and an unknown table collection are reported."""
    root = make_repo(tmp_path)
    code = root / "code_studies" / "other_study" / "study.yml"
    code.write_text("title: [unclosed\n")
    catalogue = load(root)
    entries, problems = audit(catalogue)
    assert any("not valid YAML" in p for p in problems)
    code.write_text("- a list\n")
    entries, problems = audit(catalogue)
    assert any("must be a mapping" in p for p in problems)

    meta = metadata(title="", summary="", status="")
    meta.update(codes="numpy", order=True)
    code.write_text(yaml.safe_dump(meta))
    entries, problems = audit(catalogue)
    text = "\n".join(problems)
    for message in (
        "'title' must be a non-empty string",
        "'summary' must be a non-empty string",
        "'status' must be a non-empty string",
        "'codes' must be a list of names",
        "'order' must be an integer",
    ):
        assert message in text
    (root / "README.md").write_text(
        "<!-- catalogue:table nope -->\nx\n<!-- /catalogue:table -->\n"
    )
    assert write(catalogue, entries) == ["README.md: unknown table nope"]


def test_cli(tmp_path, monkeypatch, capsys):
    """The command writes the catalogue and returns non-zero on problems."""
    root = make_repo(tmp_path)
    monkeypatch.chdir(root)
    assert cli.main(["catalogue"]) == 0
    assert "2 studies, 0 problems" in capsys.readouterr().out
    assert cli.main(["catalogue", "--check"]) == 0
    (root / INDEX).write_text("{}\n")
    assert cli.main(["catalogue", "--check"]) == 1
    assert "out of date" in capsys.readouterr().out
    (root / "beam" / "numerics" / "example_study" / "study.yml").write_text(
        "title: Only a title\n"
    )
    assert cli.main(["catalogue"]) == 1
    assert "problems" in capsys.readouterr().out
