from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
import pytest
from app_support.testing import error_popup
from app_support.work_on_this import WorkOnThis
from PySide6.QtWidgets import QDialog
from shared_ui.alert import Level
from shared_ui.preview import Preview
from shared_ui.testing import alert_shown

from genaumacher import create_session as create_session_module
from genaumacher import session_launch, session_persistence, state_factory
from genaumacher.app import main as app_main
from genaumacher.launch_choice import ClipWholeVideo, LoadSession, NewSession
from genaumacher.paths import PROJECT_DIR, homes_of_a_cut
from genaumacher.session_launch import build_clip_whole_state, build_state, launch_state
from genaumacher.window_icons import genaumacher_icon_path

_FPS_THE_FAKE_FFPROBE_REPORTS = 30.0


@pytest.fixture
def library(library_with_only_ffprobe_and_the_decoder_stubbed_a_patched_call_stays_green_over_a_wrong_session):
    return library_with_only_ffprobe_and_the_decoder_stubbed_a_patched_call_stays_green_over_a_wrong_session


@pytest.fixture
def library_with_only_ffprobe_and_the_decoder_stubbed_a_patched_call_stays_green_over_a_wrong_session(
        tmp_path: Path, monkeypatch, reorganized_library):
    sessions = tmp_path / "sessions"
    sessions.mkdir()
    pointer = tmp_path / ".last_session.txt"

    monkeypatch.setattr(create_session_module, "SESSIONS_DIR", sessions)
    monkeypatch.setattr(session_persistence, "LAST_SESSION_FILE", pointer)
    monkeypatch.setattr(session_launch, "LAST_SESSION_FILE", pointer)
    monkeypatch.setattr(
        create_session_module, "ffprobe_video_metadata", lambda path: (_FPS_THE_FAKE_FFPROBE_REPORTS, 900)
    )

    capture = MagicMock()
    capture.isOpened.return_value = True
    metadata = {cv2.CAP_PROP_FPS: 30.0, cv2.CAP_PROP_FRAME_COUNT: 900.0}
    capture.get.side_effect = metadata.get
    monkeypatch.setattr(state_factory.cv2, "VideoCapture", lambda path: capture)
    monkeypatch.setattr(
        state_factory,
        "load_range",
        lambda cap, start, end: {
            i: np.zeros((2, 2, 3), dtype=np.uint8) for i in range(start, end + 1)
        },
    )
    return SimpleNamespace(sessions=sessions, pointer=pointer)


def _write_session(sessions: Path, name: str, **overrides) -> Path:
    payload = {
        "version": 1,
        "session_name": name,
        "video_path": "/library/seaside walk.mp4",
        "fps": 30.0,
        "total_frames": 900,
        "loaded_start": 100,
        "loaded_end": 160,
        "active_start": 110,
        "active_end": 150,
        "current": 120,
        "seconds_per_step": 1.0,
        "loop_mode": "tip-base",
        "wrap_mode": "yellow",
        "speed": 1.25,
        "vr": False,
    }
    payload.update(overrides)
    path = sessions / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


class TestLoadingASavedSession:
    def test_the_state_comes_back_the_way_the_file_left_it(self, library):
        saved = _write_session(library.sessions, "seaside walk")

        state = build_state(LoadSession(session_json=str(saved)))

        assert state.session_name == "seaside walk"
        assert (state.in_point, state.out_point) == (110, 150)
        assert (state.left_bound, state.right_bound) == (100, 160)
        assert state.cursor == 120
        assert state.loop_mode == "tip-base"
        assert state.wrap_mode == "yellow"
        assert state.speed == pytest.approx(1.25)

    def test_it_remembers_the_file_it_came_from(self, library):
        saved = _write_session(library.sessions, "seaside walk")

        state = build_state(LoadSession(session_json=str(saved)))

        assert state.session_path == str(saved)

    def test_it_becomes_the_session_the_launcher_offers_next_time(self, library):
        saved = _write_session(library.sessions, "seaside walk")

        build_state(LoadSession(session_json=str(saved)))

        assert library.pointer.read_text(encoding="utf-8") == str(saved)

    def test_a_pointer_that_cannot_be_written_does_not_stop_the_session_opening(self, library):
        saved = _write_session(library.sessions, "seaside walk")
        library.pointer.mkdir()

        assert build_state(LoadSession(session_json=str(saved))).session_path == str(saved)


class TestCreatingANewSession:
    def _new(self, **overrides):
        fields = {
            "video_file": "/library/seaside walk.mp4",
            "session_name": "second pass",
            "timestamp": "00:00:12.500",
            "seconds": 5.0,
            "loop_mode": "tip-base",
        }
        fields.update(overrides)
        return NewSession(**fields)

    def test_the_typed_timestamp_becomes_the_window_written_to_disk(self, library):
        state = build_state(self._new())

        written = json.loads((library.sessions / "second pass.json").read_text(encoding="utf-8"))
        assert written["active_start"] == 12.5 * _FPS_THE_FAKE_FFPROBE_REPORTS
        assert written["active_end"] == (12.5 + 5.0) * _FPS_THE_FAKE_FFPROBE_REPORTS - 1
        assert written["loop_mode"] == "tip-base"
        assert written["vr"] is False
        assert (state.in_point, state.out_point) == (written["active_start"], written["active_end"])

    def test_an_hour_long_timestamp_is_parsed_whole(self, library):
        build_state(self._new(timestamp="00:00:20", seconds=1.0))

        written = json.loads((library.sessions / "second pass.json").read_text(encoding="utf-8"))
        assert written["active_start"] == 600

    def test_a_vr_session_is_marked_vr_in_the_file_and_on_the_state(self, library):
        state = build_state(self._new(vr=True))

        written = json.loads((library.sessions / "second pass.json").read_text(encoding="utf-8"))
        assert written["vr"] is True
        assert state.vr is True

    def test_it_becomes_the_last_session(self, library):
        build_state(self._new())

        assert library.pointer.read_text(encoding="utf-8") == str(
            library.sessions / "second pass.json"
        )

    def test_a_taken_name_gets_a_new_numbered_session_at_the_typed_timestamp_and_the_old_one_stays(self, library):
        existing = _write_session(library.sessions, "second pass", active_start=7, active_end=9)

        state = build_state(self._new())

        assert state.session_path == str(library.sessions / "second pass 2.json")
        assert state.in_point == 12.5 * _FPS_THE_FAKE_FFPROBE_REPORTS
        assert json.loads(existing.read_text(encoding="utf-8"))["active_start"] == 7


def _clip_whole(video_file: str):
    with patch("genaumacher.session_launch.ffprobe_video_metadata", return_value=(30.0, 300)), \
         patch("genaumacher.session_launch.cv2") as mock_cv2:
        mock_cv2.VideoCapture.return_value = MagicMock()
        return build_clip_whole_state(video_file)


@pytest.mark.usefixtures("reorganized_library")
class TestBuildClipWholeState:
    @pytest.fixture
    def whole(self):
        return _clip_whole("/library/seaside walk.mp4")

    def test_the_range_covers_the_video_bar_its_duplicate_last_frame(self, whole):
        assert (whole.in_point, whole.out_point) == (0, 298)
        assert (whole.left_bound, whole.right_bound) == (0, 298)

    def test_it_loads_no_frames(self, whole):
        assert whole.frames == {}

    def test_it_skips_normalizing(self, whole):
        assert whole.skip_normalize is True

    def test_the_session_takes_its_name_from_the_video(self, whole):
        assert whole.session_name == "seaside walk"

    def test_a_video_whose_name_cannot_be_a_filename_is_sanitized(self):
        assert _clip_whole("/library/take 1: second pass.mp4").session_name == "take 1_ second pass"

    @pytest.mark.parametrize("home", [0, 1], ids=["cut", "sound"])
    def test_an_enhanced_copy_whose_original_was_already_cut_takes_the_next_free_name_so_neither_cut_is_overwritten(
            self, home):
        made_from_the_original = homes_of_a_cut("seaside walk", "/library/seaside walk.mp4", vr=False)[home]
        made_from_the_original.parent.mkdir(parents=True)
        made_from_the_original.write_bytes(b"")

        assert _clip_whole("/library/seaside walk_topaz.mp4").session_name == "seaside walk 2"

    def test_a_session_of_that_name_not_yet_cut_keeps_its_name_so_its_cut_never_overwrites_this_one(
            self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_launch, "SESSIONS_DIR", tmp_path)
        (tmp_path / "seaside walk.json").write_text("{}", encoding="utf-8")

        assert _clip_whole("/library/seaside walk_topaz.mp4").session_name == "seaside walk 2"


def test_a_canceled_launcher_gives_no_state_to_open():
    mock_dialog = MagicMock()
    mock_dialog.exec.return_value = QDialog.DialogCode.Rejected

    with patch("genaumacher.session_launch.ensure_runtime_dirs"), \
         patch("genaumacher.session_launch.LAST_SESSION_FILE", MagicMock(exists=MagicMock(return_value=False))), \
         patch("genaumacher.session_launch.LauncherDialog", return_value=mock_dialog), \
         patch("genaumacher.session_launch.detect_main_funestra_session_prefill", return_value=None):
        assert launch_state() is None


def test_choosing_a_whole_video_exports_it_and_opens_no_editor():
    mock_dialog = MagicMock()
    mock_dialog.exec.return_value = QDialog.DialogCode.Accepted
    mock_dialog.build_result.return_value = ClipWholeVideo(video_file="/path/to/loop.mp4")

    with patch("genaumacher.session_launch.ensure_runtime_dirs"), \
         patch("genaumacher.session_launch.LAST_SESSION_FILE", MagicMock(exists=MagicMock(return_value=False))), \
         patch("genaumacher.session_launch.LauncherDialog", return_value=mock_dialog), \
         patch("genaumacher.session_launch.detect_main_funestra_session_prefill", return_value=None), \
         patch("genaumacher.session_launch._run_clip_whole_export") as mock_export:
        result = launch_state()

    mock_export.assert_called_once_with("/path/to/loop.mp4")
    assert result is None


def test_launch_state_builds_state_from_launcher_info():
    mock_dialog = MagicMock()
    mock_dialog.exec.return_value = QDialog.DialogCode.Accepted
    chosen = LoadSession(session_json="/sessions/seaside walk.json")
    mock_dialog.build_result.return_value = chosen
    built_state = object()

    with patch("genaumacher.session_launch.ensure_runtime_dirs") as ensure_dirs, \
         patch("genaumacher.session_launch.LAST_SESSION_FILE", MagicMock(exists=MagicMock(return_value=False))), \
         patch("genaumacher.session_launch.LauncherDialog", return_value=mock_dialog), \
         patch("genaumacher.session_launch.detect_main_funestra_session_prefill", return_value=None), \
         patch("genaumacher.session_launch.build_state", return_value=built_state) as open_it:
        result = launch_state()

    assert result is built_state
    ensure_dirs.assert_called_once_with()
    open_it.assert_called_once_with(chosen)


def test_closing_the_launcher_without_choosing_exits_cleanly():
    with patch("genaumacher.app.launch_state", return_value=None), \
         patch("genaumacher.app._claim_the_taskbar_identity_before_the_first_window"), \
         patch("genaumacher.app._init_logger"):
        result = app_main()

    assert result == 0


def test_the_launch_hands_this_checkouts_preview_to_the_taskbar_and_the_window():
    a_preview = object()
    built_state = object()
    with patch("genaumacher.app.preview_of", return_value=a_preview) as asked, \
         patch("genaumacher.app.launch_state", return_value=built_state), \
         patch("genaumacher.app._claim_the_taskbar_identity_before_the_first_window") as claimed, \
         patch("genaumacher.app._name_this_process"), \
         patch("genaumacher.app._init_logger"), \
         patch("genaumacher.gui.app.GenaumacherApp") as genaumacher_app:
        genaumacher_app.return_value.run.return_value = 0
        app_main()

    asked.assert_called_once_with(PROJECT_DIR)
    claimed.assert_called_once_with(a_preview)
    genaumacher_app.assert_called_once_with(built_state, preview=a_preview)


def test_a_preview_that_crashes_says_which_preview_it_was():
    with patch("genaumacher.app.preview_of", return_value=Preview(feature="the new loop")), \
         patch("genaumacher.app.launch_state", side_effect=RuntimeError("no session")), \
         patch("genaumacher.app._claim_the_taskbar_identity_before_the_first_window"), \
         patch("genaumacher.app._name_this_process"), \
         patch("genaumacher.app._init_logger"), \
         alert_shown() as shown:
        assert app_main() == 1

    assert shown.call_args.args == ("Genaumacher \u2014 preview of the new loop", "ERROR: no session")
    assert shown.call_args.kwargs.get("level", Level.ERROR) is Level.ERROR
    assert shown.call_args.kwargs["work_on_this"] == WorkOnThis("Genaumacher", PROJECT_DIR)


def test_a_crash_the_family_window_cannot_show_still_reaches_the_screen_as_a_windows_popup():
    with patch("genaumacher.app.preview_of", return_value=Preview(feature="the new loop")), \
         patch("genaumacher.app.launch_state", side_effect=RuntimeError("no session")), \
         patch("genaumacher.app._claim_the_taskbar_identity_before_the_first_window"), \
         patch("genaumacher.app._name_this_process"), \
         patch("genaumacher.app._init_logger"), \
         alert_shown(side_effect=RuntimeError("no Qt")), \
         error_popup() as popup:
        assert app_main() == 1

    popup.assert_called_once_with("Genaumacher \u2014 preview of the new loop", "ERROR: no session",
                                  app_icon=genaumacher_icon_path(),
                                  work_on_this=WorkOnThis("Genaumacher", PROJECT_DIR))
