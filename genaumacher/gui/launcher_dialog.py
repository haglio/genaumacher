from __future__ import annotations

from pathlib import PureWindowsPath

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
)

from genaumacher.launch_choice import ClipWholeVideo, LaunchChoice, LoadSession, NewSession
from genaumacher.loop_modes import LOOP_MODES, LoopMode
from genaumacher.paths import SESSIONS_DIR, session_name_for_video, vr_video_dir


class LauncherDialog(QDialog):
    def __init__(self, parent=None, *, last_session: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Genaumacher launcher")
        self.setMinimumWidth(500)

        self.load_radio = QRadioButton("Load existing session")
        self.new_radio = QRadioButton("Create new session")
        self.load_radio.setChecked(True)

        load_row = self._load_row(last_session)
        video_row = self._new_session_fields()
        btn_row = self._button_row()

        layout = QVBoxLayout(self)
        layout.addWidget(self.load_radio)
        layout.addLayout(load_row)
        layout.addWidget(self.new_radio)
        layout.addWidget(QLabel("Session name:"))
        layout.addWidget(self.session_name_edit)
        layout.addLayout(video_row)
        layout.addWidget(QLabel("Timestamp (hh:mm:ss):"))
        layout.addWidget(self.timestamp_edit)
        layout.addWidget(QLabel("Seconds:"))
        layout.addWidget(self.seconds_edit)
        layout.addWidget(QLabel("Loop mode:"))
        layout.addWidget(self.loop_mode_combo)
        layout.addWidget(self.vr_checkbox)
        layout.addLayout(btn_row)

    def _load_row(self, last_session: str) -> QHBoxLayout:
        self.session_json_edit = QLineEdit(last_session)
        self.session_browse_btn = QPushButton("Browse...")
        self.session_browse_btn.clicked.connect(self._browse_session)

        row = QHBoxLayout()
        row.addWidget(QLabel("Session JSON:"))
        row.addWidget(self.session_json_edit)
        row.addWidget(self.session_browse_btn)
        return row

    def _new_session_fields(self) -> QHBoxLayout:
        self.session_name_edit = QLineEdit()
        self.video_file_edit = QLineEdit()
        self.video_browse_btn = QPushButton("Browse...")
        self.video_browse_btn.clicked.connect(self._browse_video)
        self.timestamp_edit = QLineEdit("00:00:00")
        self.seconds_edit = QLineEdit("5")
        self.loop_mode_combo = QComboBox()
        for mode in LOOP_MODES:
            self.loop_mode_combo.addItem(mode)
        self.vr_checkbox = QCheckBox("VR")
        self.video_file_edit.textChanged.connect(self._on_video_path_changed)

        video_row = QHBoxLayout()
        video_row.addWidget(QLabel("Video file:"))
        video_row.addWidget(self.video_file_edit)
        video_row.addWidget(self.video_browse_btn)
        return video_row

    def _button_row(self) -> QHBoxLayout:
        self.clip_whole_btn = QPushButton("Clip whole vid...")
        self.clip_whole_btn.clicked.connect(self._browse_clip_whole)
        self.open_btn = QPushButton("Open")
        self.cancel_btn = QPushButton("Cancel")
        self.open_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)

        self._clip_whole_file: str = ""

        row = QHBoxLayout()
        row.addWidget(self.clip_whole_btn)
        row.addStretch()
        row.addWidget(self.open_btn)
        row.addWidget(self.cancel_btn)
        return row

    def prefill(self, session_name: str, video_file: str, timestamp: str) -> None:
        self.video_file_edit.setText(video_file)
        self.session_name_edit.setText(session_name)
        self.timestamp_edit.setText(timestamp)
        self.new_radio.setChecked(True)

    def build_result(self) -> LaunchChoice:
        if self._clip_whole_file:
            return ClipWholeVideo(video_file=self._clip_whole_file)
        if self.load_radio.isChecked():
            return LoadSession(session_json=self.session_json_edit.text().strip())
        return NewSession(
            video_file=self.video_file_edit.text().strip(),
            session_name=self.session_name_edit.text().strip(),
            timestamp=self.timestamp_edit.text().strip(),
            seconds=float(self.seconds_edit.text().strip() or "5"),
            loop_mode=LoopMode(self.loop_mode_combo.currentText()),
            vr=self.vr_checkbox.isChecked(),
        )

    def _browse_session(self) -> None:
        start_dir = str(SESSIONS_DIR) if SESSIONS_DIR.is_dir() else ""
        path, _ = QFileDialog.getOpenFileName(
            self, "Select session JSON", start_dir, "JSON files (*.json)"
        )
        if path:
            self.session_json_edit.setText(path)

    def _on_video_path_changed(self) -> None:
        video = self.video_file_edit.text().strip()
        self.session_name_edit.setText(session_name_for_video(video))
        self.vr_checkbox.setChecked(PureWindowsPath(video).is_relative_to(vr_video_dir()))

    def _browse_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select video file",
            "",
            "Video files (*.mp4 *.mkv *.mov *.avi *.webm)",
        )
        if path:
            self.video_file_edit.setText(path)

    def _browse_clip_whole(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select video to clip whole",
            "",
            "Video files (*.mp4 *.mkv *.mov *.avi *.webm)",
        )
        if path:
            self._clip_whole_file = path
            self.accept()
