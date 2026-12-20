from __future__ import annotations

import ast
import json
import logging
from pathlib import Path

from genaumacher.sidecar import record_provenance
from tests.stamps import (
    METHOD,
    METHOD_VERSION,
)


def test_an_exported_clip_is_recorded_where_evolver_files_that_clips_metadata(recorded_cut, cuts_folder):
    record_provenance(cuts_folder / "scene one.mp4", method="a method", method_version="7")

    recorded = recorded_cut("scene one")
    assert (recorded["app"], recorded[METHOD], recorded[METHOD_VERSION]) == (
        "genaumacher", "a method", "7",
    )


def test_what_other_apps_recorded_about_the_clip_is_kept(genau_sidecar, cuts_folder):
    sidecar = genau_sidecar("scene one")
    sidecar.parent.mkdir(parents=True)
    sidecar.write_text(json.dumps({"video": {"type": "genau_clip"}, "favorite": True}),
                       encoding="utf-8")

    record_provenance(cuts_folder / "scene one.mp4")

    recorded = json.loads(sidecar.read_text(encoding="utf-8"))
    assert (recorded["video"], recorded["favorite"]) == ({"type": "genau_clip"}, True)


def test_an_export_replaces_what_was_recorded_as_making_the_file_it_overwrote(genau_sidecar, cuts_folder):
    sidecar = genau_sidecar("scene one")
    sidecar.parent.mkdir(parents=True)
    sidecar.write_text(json.dumps({"provenance": {"generation": {"app": "another app"}}}),
                       encoding="utf-8")

    record_provenance(cuts_folder / "scene one.mp4")

    assert list(json.loads(sidecar.read_text(encoding="utf-8"))["provenance"]) == ["cut"]


def test_a_clip_outside_the_library_is_given_no_record(library, tmp_path):
    record_provenance(tmp_path / "elsewhere" / "scene one.mp4")

    assert not (library / "metadata").exists()


def test_a_sidecar_it_cannot_read_is_left_for_its_owner_and_the_export_goes_on(
    genau_sidecar, cuts_folder, caplog
):
    sidecar = genau_sidecar("scene one")
    sidecar.parent.mkdir(parents=True)
    sidecar.write_text("{ not json", encoding="utf-8")

    with caplog.at_level(logging.WARNING, logger="genaumacher.sidecar"):
        record_provenance(cuts_folder / "scene one.mp4")

    assert sidecar.read_text(encoding="utf-8") == "{ not json"
    assert "scene one.mp4" in caplog.text


def test_a_record_it_cannot_write_does_not_stop_the_export(library, cuts_folder, caplog):
    library.mkdir(parents=True, exist_ok=True)
    (library / "metadata").write_text("a file where the folder goes", encoding="utf-8")

    with caplog.at_level(logging.WARNING, logger="genaumacher.sidecar"):
        record_provenance(cuts_folder / "scene one.mp4")

    assert "scene one.mp4" in caplog.text


def test_no_test_module_imports_another_pytest_puts_tests_on_sys_path_so_a_rename_would_break_unrelated_files():
    tests = Path(__file__).resolve().parent
    offenders = []
    for source in tests.glob("test_*.py"):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            names = ([node.module, *(f"{node.module}.{alias.name}" for alias in node.names)]
                     if isinstance(node, ast.ImportFrom) and node.module else
                     [alias.name for alias in node.names] if isinstance(node, ast.Import) else [])
            if any(name.split(".")[-1].startswith("test_") for name in names):
                offenders.append(source.name)
    assert offenders == []


def test_the_stamp_keys_are_spelled_as_every_file_on_disk_already_holds_them(recorded_cut, cuts_folder):
    record_provenance(cuts_folder / "scene one.mp4", method="a method", method_version="7")

    assert {"recipe", "recipe_version"} <= set(recorded_cut("scene one"))
