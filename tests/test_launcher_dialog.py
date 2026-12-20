from __future__ import annotations

from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QFileDialog

from genaumacher.gui.launcher_dialog import LauncherDialog
from genaumacher.launch_choice import ClipWholeVideo, LoadSession, NewSession


@pytest.fixture
def dialog():
    return LauncherDialog()


def _choose_file(dialog, path: str) -> None:
    with patch.object(QFileDialog, "getOpenFileName", return_value=(path, "")):
        dialog.clip_whole_btn.click()


class TestClipWholeButton:
    def test_clip_whole_button_exists(self, dialog):
        assert hasattr(dialog, "clip_whole_btn")
        assert dialog.clip_whole_btn.text() == "Clip whole vid..."

    def test_picking_a_whole_video_asks_for_it_whole(self, dialog):
        _choose_file(dialog, r"D:\example-suite\videos\videos\seaside walk.mp4")

        assert dialog.build_result() == ClipWholeVideo(
            video_file=r"D:\example-suite\videos\videos\seaside walk.mp4"
        )

    def test_a_chosen_whole_video_wins_over_the_selected_radio(self, dialog):
        dialog.new_radio.setChecked(True)

        _choose_file(dialog, r"D:\example-suite\videos\videos\seaside walk.mp4")

        assert isinstance(dialog.build_result(), ClipWholeVideo)

    def test_canceling_the_chooser_leaves_the_dialog_in_its_normal_mode(self, dialog):
        dialog.load_radio.setChecked(True)

        _choose_file(dialog, "")

        assert isinstance(dialog.build_result(), LoadSession)


class TestResult:
    def test_the_load_radio_asks_for_the_session_file_named_beside_it(self, dialog):
        dialog.load_radio.setChecked(True)
        dialog.session_json_edit.setText("/path/to/session.json")

        assert dialog.build_result() == LoadSession(session_json="/path/to/session.json")

    def test_the_new_radio_asks_for_the_form_the_user_filled_in(self, dialog):
        dialog.new_radio.setChecked(True)
        dialog.video_file_edit.setText("/path/to/video.mp4")
        dialog.session_name_edit.setText("my_clip")
        dialog.timestamp_edit.setText("00:01:30")
        dialog.seconds_edit.setText("5")

        assert dialog.build_result() == NewSession(
            video_file="/path/to/video.mp4",
            session_name="my_clip",
            timestamp="00:01:30",
            seconds=5.0,
            loop_mode=dialog.loop_mode_combo.currentText(),
            vr=False,
        )

    def test_build_result_new_mode_vr_default_false(self, dialog):
        dialog.new_radio.setChecked(True)
        dialog.video_file_edit.setText("/path/to/video.mp4")

        assert dialog.build_result().vr is False

    def test_build_result_new_mode_vr_checked(self, dialog):
        dialog.new_radio.setChecked(True)
        dialog.vr_checkbox.setChecked(True)

        assert dialog.build_result().vr is True

    def test_prefilling_fills_the_new_session_form_and_selects_it(self, dialog):
        dialog.load_radio.setChecked(True)

        dialog.prefill("beta rehearsal", "D:/media/example/beta rehearsal.mp4",
                       "00:01:35.250")

        assert dialog.build_result() == NewSession(
            video_file="D:/media/example/beta rehearsal.mp4",
            session_name="beta rehearsal",
            timestamp="00:01:35.250",
            seconds=5.0,
            loop_mode=dialog.loop_mode_combo.currentText(),
            vr=False,
        )


def _browse_for_video(dialog, path: str) -> None:
    with patch.object(QFileDialog, "getOpenFileName", return_value=(path, "")):
        dialog.video_browse_btn.click()


class TestSessionNameFollowsTheVideo:
    def test_picking_a_video_names_the_session_after_its_file_without_the_extension(self, dialog):
        _browse_for_video(dialog, "C:/example/My clip.mp4")

        assert dialog.session_name_edit.text() == "My clip"

    def test_picking_another_video_renames_the_session_after_that_one(self, dialog):
        _browse_for_video(dialog, "C:/example/My clip.mp4")

        _browse_for_video(dialog, r"D:\example\seaside walk.mkv")

        assert dialog.session_name_edit.text() == "seaside walk"

    def test_a_name_typed_by_hand_gives_way_to_the_next_video_picked(self, dialog):
        _browse_for_video(dialog, "C:/example/My clip.mp4")
        dialog.session_name_edit.setText("my own name")

        _browse_for_video(dialog, r"D:\example\seaside walk.mkv")

        assert dialog.session_name_edit.text() == "seaside walk"

    def test_a_prefilled_name_is_the_one_shown(self, dialog):
        dialog.prefill("beta rehearsal take two", "D:/media/example/beta rehearsal.mp4", "00:00:01")

        assert dialog.session_name_edit.text() == "beta rehearsal take two"

    def test_typing_a_video_path_names_the_session_too(self, dialog):
        dialog.video_file_edit.setText(r"D:\example\seaside walk.mkv")

        assert dialog.session_name_edit.text() == "seaside walk"


class TestVrAutoDetect:
    @pytest.fixture(autouse=True)
    def _fabricated_library(self, shared_settings):
        shared_settings({"library_root": "D:/example-suite"})

    @pytest.mark.parametrize(("typed", "is_vr"), [
        (r"D:\example-suite\items\originals\videos\VR\seaside walk.mp4", True),
        ("D:/example-suite/items/originals/videos/VR/seaside walk.mp4", True),
        (r"D:\example-suite\items\originals\videos\VR\second pass\seaside walk.mp4", True),
        (r"D:\example-suite\items\originals\videos\2D\seaside walk.mp4", False),
        (r"D:\example-suite\items\originals\videos\VR-favorites\seaside walk.mp4", False),
        (r"D:\example-suite\items\videos\VR\seaside walk.mp4", False),
        (r"E:\example-suite\items\originals\videos\VR\seaside walk.mp4", False),
        ("", False),
    ])
    def test_the_vr_box_follows_the_folder_the_file_sits_in_given_as_literals_in_both_slash_spellings_the_dialog_returns_a_path_built_from_the_constant_would_pass_whatever_it_said(self, dialog, typed, is_vr):
        dialog.video_file_edit.setText(typed)

        assert dialog.vr_checkbox.isChecked() is is_vr

    def test_choosing_a_non_vr_file_after_a_vr_one_clears_the_box(self, dialog):
        dialog.video_file_edit.setText(r"D:\example-suite\items\originals\videos\VR\seaside walk.mp4")

        dialog.video_file_edit.setText(r"D:\example-suite\items\originals\videos\2D\seaside walk.mp4")

        assert dialog.vr_checkbox.isChecked() is False
