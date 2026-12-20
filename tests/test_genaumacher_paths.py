from __future__ import annotations

import ast
import inspect
import textwrap
from pathlib import Path, PureWindowsPath

import pytest

from genaumacher import paths
from genaumacher.paths import (
    FORBIDDEN_NAME_CHARS,
    ensure_runtime_dirs,
    homes_of_a_cut,
    library_root,
    sanitize_name,
    session_name_for_video,
    vr_video_dir,
)
from genaumacher.sidecar import record_provenance
from tests.kept_out_of_his_files import (
    MODULES_BINDING_THE_LAST_SESSION_POINTER,
    MODULES_BINDING_THE_SESSIONS_FOLDER,
)

_RUNTIME_DIRS = ("SESSIONS_DIR", "RAW_CLIPS_DIR")


def _names_ensure_runtime_dirs_creates() -> set[str]:
    tree = ast.parse(textwrap.dedent(inspect.getsource(ensure_runtime_dirs)))
    return {
        leaf.id
        for node in ast.walk(tree)
        if isinstance(node, ast.For)
        for leaf in ast.walk(node.iter)
        if isinstance(leaf, ast.Name)
    }


@pytest.fixture
def checkout_dirs(tmp_path: Path, monkeypatch):
    names = ("SESSIONS_DIR", "RAW_CLIPS_DIR")
    for name in names:
        monkeypatch.setattr(paths, name, tmp_path / name.lower())
    return {name: tmp_path / name.lower() for name in names}


class TestWhereTheLibraryIs:
    def test_settings_with_no_library_root_say_so_and_name_their_file(self, shared_settings):
        settings = shared_settings({"project_roots": []})

        with pytest.raises(LookupError, match="library_root"):
            library_root()

        with pytest.raises(LookupError, match=settings.name):
            library_root()


class TestTheVrVideoFolder:
    def test_it_is_the_originals_filed_for_the_headset_under_the_librarys_own_root(self, shared_settings):
        shared_settings({"library_root": "D:/example-suite"})

        assert vr_video_dir() == PureWindowsPath(r"D:\example-suite\items\originals\videos\VR")

    def test_it_matches_a_windows_path_wherever_the_test_is_run_what_the_launchers_file_dialog_hands_it_on_the_windows_machine_the_app_runs_on(self, shared_settings):
        shared_settings({"library_root": "D:/example-suite"})

        typed = PureWindowsPath(r"D:\example-suite\items\originals\videos\VR\equirect_180_sbs\seaside walk.mp4")

        assert typed.is_relative_to(vr_video_dir())


class TestEnsureRuntimeDirs:
    def test_creates_every_directory_the_app_writes_into(self, checkout_dirs):
        ensure_runtime_dirs()

        assert all(path.is_dir() for path in checkout_dirs.values())

    def test_the_directories_it_creates_are_the_ones_named_here(self):
        assert _names_ensure_runtime_dirs_creates() == set(_RUNTIME_DIRS)

    def test_a_second_run_keeps_what_the_first_one_left(self, checkout_dirs):
        ensure_runtime_dirs()
        (checkout_dirs["SESSIONS_DIR"] / "demo.json").write_text("{}", encoding="utf-8")

        ensure_runtime_dirs()

        assert (checkout_dirs["SESSIONS_DIR"] / "demo.json").read_text(encoding="utf-8") == "{}"


class TestSanitizeName:
    def test_clean_name_unchanged(self):
        assert sanitize_name("clean name") == "clean name"

    def test_strips_leading_trailing_spaces(self):
        assert sanitize_name("  hello  ") == "hello"

    @pytest.mark.parametrize("forbidden", list(FORBIDDEN_NAME_CHARS))
    def test_every_character_a_filename_cannot_hold_becomes_an_underscore(self, forbidden):
        assert sanitize_name(f"take{forbidden}one") == "take_one"

    def test_the_list_is_the_nine_windows_refuses(self):
        assert sanitize_name('a<b>c:d"e/f\\g|h?i*j') == "a_b_c_d_e_f_g_h_i_j"

    def test_strips_trailing_dots(self):
        result = sanitize_name("filename.")
        assert not result.endswith(".")

    def test_a_name_of_only_spaces_becomes_the_empty_string(self):
        assert sanitize_name("   ") == ""


class TestSessionNameForVideo:
    def test_a_video_names_its_session_by_its_file_name_without_the_extension(self):
        assert session_name_for_video("C:/x/My clip.mp4") == "My clip"

    def test_a_windows_path_with_backslashes_gives_the_same_name(self):
        assert session_name_for_video(r"D:\example\My clip.mkv") == "My clip"

    def test_only_the_last_extension_comes_off_a_name_with_several_dots(self):
        assert session_name_for_video("C:/x/take.2.final.mp4") == "take.2.final"

    def test_the_name_is_made_safe_to_be_a_file_name(self):
        assert session_name_for_video("C:/x/take one..mp4") == "take one"

    def test_a_processed_copy_names_its_session_after_the_original_so_its_cut_is_no_enhanced_copy(self):
        assert session_name_for_video("C:/x/Sample take_apo8_iris2.mp4") == "Sample take"
        assert session_name_for_video("C:/x/Sample take_topaz.mp4") == "Sample take"


def _modules_importing_from_paths(name: str) -> set[str]:
    package = Path(__file__).resolve().parents[1] / "genaumacher"
    found = set()
    for source in package.rglob("*.py"):
        module = "genaumacher." + ".".join(source.relative_to(package).with_suffix("").parts)
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and any(alias.name == name for alias in node.names):
                found.add(module)
    return found


def test_every_module_binding_the_last_session_pointer_is_pointed_at_the_scratch_one_or_its_tests_reach_the_real_file():
    assert _modules_importing_from_paths("LAST_SESSION_FILE") | {"genaumacher.paths"} == set(
        MODULES_BINDING_THE_LAST_SESSION_POINTER)


def test_every_module_binding_the_sessions_folder_is_pointed_at_the_scratch_one_or_its_tests_write_into_the_checkout():
    assert _modules_importing_from_paths("SESSIONS_DIR") | {"genaumacher.paths"} == set(
        MODULES_BINDING_THE_SESSIONS_FOLDER)


CUT_FROM_A_STUDIOS_VIDEO = "flicks/{}/unspecified_geometry/non_AI/genaumacher/example-studio"


class TestWhereACutGoes:
    def test_a_cut_waits_in_the_inbox_under_the_folder_its_video_is_filed_in(self, library: Path):
        video = library / "items/originals/videos/2D/landscape/non_AI/full/example-studio/video one.mp4"

        assert homes_of_a_cut("cut one", video, vr=False) == (
            library / "items/inbox" / CUT_FROM_A_STUDIOS_VIDEO.format("2D") / "cut one.mp4",
            library / "audio/non_trash" / CUT_FROM_A_STUDIOS_VIDEO.format("2D") / "cut one.mp3")

    def test_a_cut_made_for_the_headset_waits_among_the_vr_ones(self, library: Path):
        video = library / "items/originals/videos/VR/equirect_180_sbs/non_AI/full/example-studio/video one.mp4"

        cut, sound = homes_of_a_cut("cut one", video, vr=True)

        assert (cut.parent, sound.parent) == (
            library / "items/inbox" / CUT_FROM_A_STUDIOS_VIDEO.format("VR"),
            library / "audio/non_trash" / CUT_FROM_A_STUDIOS_VIDEO.format("VR"))

    @pytest.mark.parametrize("video", [
        "C:/somewhere else/video one.mp4",
        "items/enhanced/videos/2D/portrait/AI/origenerator/example_workflow/video one.mp4",
    ], ids=["a video outside the library", "a video a model made"])
    def test_a_cut_of_a_video_filed_under_no_studio_waits_under_other(self, library: Path, video: str):
        cut, _sound = homes_of_a_cut("cut one", library / video, vr=False)

        assert cut.parent == library / "items/inbox/flicks/2D/unspecified_geometry/non_AI/genaumacher/other"

    def test_its_record_is_kept_where_the_inbox_keeps_records(self, library: Path):
        cut, _sound = homes_of_a_cut("cut one", "C:/somewhere else/video one.mp4", vr=False)

        record_provenance(cut)

        assert (library / "metadata/inbox/flicks/2D/unspecified_geometry/non_AI/genaumacher/other"
                / "cut one.json").is_file()

    def test_starting_a_session_makes_no_folder_in_the_library(self, library: Path):
        ensure_runtime_dirs()

        assert not library.exists()
