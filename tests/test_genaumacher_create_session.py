from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from genaumacher.create_session import (
    SessionAsk,
    build_session_payload,
    create_session,
    main,
)
from genaumacher.paths import homes_of_a_cut

REPO_ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.usefixtures("reorganized_library")


def _payload(video_path, start_time_s, fps, total_frames, **ask) -> dict:
    return build_session_payload(SessionAsk(video_path, start_time_s, **ask), fps, total_frames)


def _create(video_path, start_time_s, *, sessions_dir=None, **ask) -> Path:
    return create_session(SessionAsk(video_path, start_time_s, **ask), sessions_dir=sessions_dir)


def test_create_session_importable_without_cv2_checked_in_a_fresh_interpreter_blocking_cv2_in_this_one_left_two_copies_of_the_module():
    probe = (
        "import sys; sys.modules['cv2'] = None; sys.modules['numpy'] = None; "
        "import genaumacher.create_session"
    )
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}

    result = subprocess.run([sys.executable, "-c", probe], cwd=REPO_ROOT,
                            env=env, capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr


def test_build_session_payload_basic():
    payload = _payload(
        r"C:\videos\Demo Video.mp4",
        10.0,
        30.0,
        900,
        session_name="Demo",
        seconds=5.0,
    )
    assert payload["version"] == 2
    assert payload["session_name"] == "Demo"
    assert payload["video_path"] == r"C:\videos\Demo Video.mp4"
    assert payload["fps"] == 30.0
    assert payload["total_frames"] == 900
    assert payload["loaded_start"] == 300
    assert payload["loaded_end"] == 449
    assert payload["active_start"] == 300
    assert payload["active_end"] == 449
    assert payload["current"] == 300
    assert payload["seconds_per_step"] == pytest.approx(30.0 / 30.0)
    assert payload["loop_mode"] == "base-tip-base"
    assert payload["wrap_mode"] == "blue"
    assert payload["speed"] == 1.0


def test_build_session_payload_defaults_session_name_from_stem():
    payload = _payload(r"C:\videos\My Cool Video.mp4", 0.0, 24.0, 240)
    assert payload["session_name"] == "My Cool Video"


def test_build_session_payload_clamps_at_video_end():
    payload = _payload("video.mp4", 100.0, 30.0, 100)
    assert payload["loaded_start"] == 99
    assert payload["loaded_end"] == 99
    assert payload["current"] == 99


def test_build_session_payload_clamps_at_video_start():
    payload = _payload("video.mp4", -5.0, 30.0, 900)
    assert payload["loaded_start"] == 0
    assert payload["current"] == 0


def test_build_session_payload_end_clamps_to_total_frames():
    payload = _payload("video.mp4", 0.0, 30.0, 50, seconds=5.0)
    assert payload["loaded_end"] == 49


def test_build_session_payload_vr_defaults_false():
    payload = _payload("video.mp4", 0.0, 30.0, 900)
    assert payload["vr"] is False


def test_build_session_payload_vr_true():
    payload = _payload("video.mp4", 0.0, 30.0, 900, vr=True)
    assert payload["vr"] is True


_FPS_THE_FAKE_FFPROBE_REPORTS = 30.0
_A_PATH_WITH_FORWARD_SLASHES_SO_THE_CASE_READS_THE_SAME_ON_BOTH_PLATFORMS = "/library/seaside walk.mp4"


def _mock_ffprobe(fps: float = _FPS_THE_FAKE_FFPROBE_REPORTS, total_frames: int = 900):
    return patch(
        "genaumacher.create_session.ffprobe_video_metadata",
        return_value=(fps, total_frames),
    )


def test_create_session_writes_json(tmp_path):
    with _mock_ffprobe():
        result = _create(
            r"C:\videos\TestVideo.mp4",
            10.0,
            sessions_dir=tmp_path,
        )

    assert result == tmp_path / "TestVideo.json"
    assert result.exists()
    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["version"] == 2
    assert payload["session_name"] == "TestVideo"
    assert payload["video_path"] == r"C:\videos\TestVideo.mp4"
    assert payload["fps"] == 30.0


def test_a_write_that_fails_says_which_file_it_was(tmp_path):
    with _mock_ffprobe(), patch(
        "genaumacher.create_session.safe_atomic_write_json",
        return_value=(False, "no space left on device"),
    ), pytest.raises(RuntimeError, match="no space left on device") as failure:
        _create("D:/media/example/beta rehearsal.mp4", 10.0, sessions_dir=tmp_path)

    assert "beta rehearsal.json" in str(failure.value)


def test_a_save_on_a_video_that_already_has_its_session_makes_a_numbered_one_at_the_asked_moment(tmp_path):
    existing = tmp_path / "TestVideo.json"
    existing.write_text('{"existing": true}', encoding="utf-8")

    with _mock_ffprobe():
        result = _create(r"C:\videos\TestVideo.mp4", 10.0, sessions_dir=tmp_path)

    assert result == tmp_path / "TestVideo 2.json"
    payload = json.loads(result.read_text(encoding="utf-8"))
    assert (payload["session_name"], payload["active_start"]) == ("TestVideo 2", 300)
    assert json.loads(existing.read_text(encoding="utf-8")) == {"existing": True}


def test_a_video_whose_cut_already_exists_with_no_session_file_takes_the_next_free_name(tmp_path):
    whole_video_cut, _sound = homes_of_a_cut("TestVideo", r"C:\videos\TestVideo.mp4", vr=False)
    whole_video_cut.parent.mkdir(parents=True)
    whole_video_cut.write_bytes(b"")

    with _mock_ffprobe():
        result = _create(r"C:\videos\TestVideo_topaz.mp4", 10.0, sessions_dir=tmp_path)

    assert result == tmp_path / "TestVideo 2.json"


@pytest.mark.parametrize("filed_since", [
    "items/originals/flicks/2D/landscape/non_AI/genaumacher/other/TestVideo.mp4",
    "items/enhanced/flicks/2D/portrait/non_AI/genaumacher/other/TestVideo_apo8.mp4",
    "audio/non_trash/flicks/2D/landscape/non_AI/genaumacher/other/TestVideo.mp3",
], ids=["the cut among the originals", "an enhanced copy of the cut", "the cut's sound"])
def test_a_video_whose_cut_was_filed_out_of_the_inbox_with_no_session_file_takes_the_next_free_name(
        tmp_path, reorganized_library, filed_since):
    earlier_cut = reorganized_library / filed_since
    earlier_cut.parent.mkdir(parents=True)
    earlier_cut.write_bytes(b"")

    with _mock_ffprobe():
        result = _create(r"C:\videos\TestVideo_topaz.mp4", 10.0, sessions_dir=tmp_path)

    assert result == tmp_path / "TestVideo 2.json"


def test_a_cut_of_that_name_filed_under_another_studio_leaves_the_name_free(tmp_path, reorganized_library):
    elsewhere = reorganized_library / "items/originals/flicks/2D/landscape/non_AI/genaumacher/example-studio/TestVideo.mp4"
    elsewhere.parent.mkdir(parents=True)
    elsewhere.write_bytes(b"")

    with _mock_ffprobe():
        result = _create(r"C:\videos\TestVideo_topaz.mp4", 10.0, sessions_dir=tmp_path)

    assert result == tmp_path / "TestVideo.json"


def test_the_number_counts_past_every_session_of_that_name_already_saved(tmp_path):
    for taken in ("Short Name", "Short Name 2", "Short Name 3"):
        (tmp_path / f"{taken}.json").write_text("{}", encoding="utf-8")

    with _mock_ffprobe():
        result = _create("D:/media/video one.mp4", 0.0, session_name="Short Name", sessions_dir=tmp_path)

    assert result == tmp_path / "Short Name 4.json"


def test_create_session_custom_name(tmp_path):
    with _mock_ffprobe():
        result = _create(
            r"C:\videos\SomeLongFilename_v2.mp4",
            0.0,
            session_name="Short Name",
            sessions_dir=tmp_path,
        )

    assert result == tmp_path / "Short Name.json"
    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["session_name"] == "Short Name"


def test_create_session_sanitizes_name(tmp_path):
    with _mock_ffprobe():
        result = _create(
            r"C:\videos\Bad<>Name.mp4",
            0.0,
            sessions_dir=tmp_path,
        )

    assert result.name == "Bad__Name.json"


def test_create_session_sanitizes_a_supplied_name_too_the_rest_of_the_app_builds_every_path_from_the_sanitized_form(tmp_path):
    with _mock_ffprobe():
        result = _create(
            r"C:\videos\SomeLongFilename_v2.mp4",
            0.0,
            session_name="Take: two?",
            sessions_dir=tmp_path,
        )

    assert result == tmp_path / "Take_ two_.json"
    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["session_name"] == "Take_ two_"


def test_create_session_updates_last_session_file(tmp_path):
    last_session = tmp_path / ".last_session.txt"
    with _mock_ffprobe(), \
         patch("genaumacher.session_persistence.LAST_SESSION_FILE", last_session):
        result = _create(
            r"C:\videos\TestVideo.mp4",
            10.0,
            sessions_dir=tmp_path,
        )

    assert last_session.exists()
    assert last_session.read_text(encoding="utf-8") == str(result)


def test_the_last_session_pointer_moves_to_the_numbered_session_when_the_name_was_taken(tmp_path):
    (tmp_path / "TestVideo.json").write_text('{"existing": true}', encoding="utf-8")
    last_session = tmp_path / ".last_session.txt"

    with _mock_ffprobe(), \
         patch("genaumacher.session_persistence.LAST_SESSION_FILE", last_session):
        _create(r"C:\videos\TestVideo.mp4", 10.0, sessions_dir=tmp_path)

    assert last_session.read_text(encoding="utf-8") == str(tmp_path / "TestVideo 2.json")


def test_create_session_ffprobe_failure(tmp_path):
    with patch(
        "genaumacher.create_session.ffprobe_video_metadata",
        side_effect=RuntimeError("ffprobe failed"),
    ), pytest.raises(RuntimeError, match="ffprobe failed"):
        _create("nonexistent.mp4", 0.0, sessions_dir=tmp_path)


def test_the_command_line_fun_time_runs_writes_the_file_prints_its_path_and_moves_the_last_session_pointer(tmp_path, capsys):
    last_session = tmp_path / ".last_session.txt"

    with _mock_ffprobe(), \
         patch("genaumacher.create_session.SESSIONS_DIR", tmp_path), \
         patch("genaumacher.session_persistence.LAST_SESSION_FILE", last_session):
        code = main(["--video", r"C:\videos\CliTest.mp4", "--time", "5.0", "--seconds", "3.0"])

    assert code == 0
    session = tmp_path / "CliTest.json"
    assert session.exists()
    assert capsys.readouterr().out.strip() == str(session)
    assert last_session.read_text(encoding="utf-8") == str(session)


def test_cli_writes_the_window_it_was_asked_for(tmp_path):
    with _mock_ffprobe(), \
         patch("genaumacher.create_session.SESSIONS_DIR", tmp_path):
        main(["--video", _A_PATH_WITH_FORWARD_SLASHES_SO_THE_CASE_READS_THE_SAME_ON_BOTH_PLATFORMS,
              "--time", "5.0", "--seconds", "3.0"])

    payload = json.loads((tmp_path / "seaside walk.json").read_text(encoding="utf-8"))
    assert payload["active_start"] == 5.0 * _FPS_THE_FAKE_FFPROBE_REPORTS
    assert payload["active_end"] == (5.0 + 3.0) * _FPS_THE_FAKE_FFPROBE_REPORTS - 1


def test_cli_failure(capsys):
    with patch(
        "genaumacher.create_session.ffprobe_video_metadata",
        side_effect=RuntimeError("no video"),
    ):
        code = main(["--video", "bad.mp4", "--time", "0"])

    assert code == 1
    assert "no video" in capsys.readouterr().err
