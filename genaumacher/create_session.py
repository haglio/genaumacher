from __future__ import annotations

import argparse
import logging
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path

from app_support.subprocess_utils import hidden_subprocess_kwargs

from .loop_modes import LoopMode
from .paths import SESSIONS_DIR, sanitize_name
from .session_persistence import SessionRecord, remember_last_session, safe_atomic_write_json
from .wrap_modes import WrapMode

logger = logging.getLogger(__name__)

DEFAULT_SECONDS = 5.0
DEFAULT_LOOP_MODE = LoopMode.BASE_TIP_BASE


def ffprobe_video_metadata(video_path: str) -> tuple[float, int]:
    kwargs = hidden_subprocess_kwargs()

    def _probe(show_entries: str) -> str:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", show_entries,
                "-of", "csv=p=0",
                video_path,
            ],
            capture_output=True,
            text=True,
            check=False,
            **kwargs,
        )
        return result.stdout.strip()

    fps_raw = _probe("stream=r_frame_rate")
    if not fps_raw:
        raise RuntimeError(f"ffprobe returned no fps for {video_path}")
    if "/" in fps_raw:
        num, den = fps_raw.split("/", 1)
        fps = float(num) / float(den)
    else:
        fps = float(fps_raw)
    if fps <= 0:
        raise RuntimeError(f"Invalid fps ({fps}) for {video_path}")

    frames_raw = _probe("stream=nb_frames")
    if not frames_raw or not frames_raw.isdigit():
        duration_raw = _probe("format=duration")
        if not duration_raw:
            raise RuntimeError(f"ffprobe returned no frame count or duration for {video_path}")
        total_frames = max(1, round(float(duration_raw) * fps))
    else:
        total_frames = int(frames_raw)
    if total_frames <= 0:
        raise RuntimeError(f"Invalid frame count ({total_frames}) for {video_path}")

    return fps, total_frames


@dataclass(frozen=True)
class SessionAsk:
    video_path: str
    start_time_s: float
    session_name: str = ""
    seconds: float = DEFAULT_SECONDS
    loop_mode: LoopMode = DEFAULT_LOOP_MODE
    vr: bool = False

    @property
    def sanitized_name(self) -> str:
        return sanitize_name(self.session_name or Path(self.video_path).stem)


def build_session_payload(ask: SessionAsk, fps: float, total_frames: int) -> dict:
    base_step = max(1, round(fps))
    start_idx = max(0, min(total_frames - 1, round(ask.start_time_s * fps)))
    duration_frames = max(1, round(ask.seconds * fps))
    end_idx = min(total_frames - 1, start_idx + duration_frames - 1)

    return SessionRecord(
        session_name=ask.sanitized_name,
        video_path=ask.video_path,
        fps=fps,
        total_frames=total_frames,
        left_bound=start_idx,
        right_bound=end_idx,
        in_point=start_idx,
        out_point=end_idx,
        cursor=start_idx,
        seconds_per_step=base_step / fps,
        loop_mode=ask.loop_mode,
        wrap_mode=WrapMode.OVER_BOUNDS,
        speed=1.0,
        vr=ask.vr,
    ).as_payload()


def _a_session_name_not_yet_taken(sessions_dir: Path, name: str) -> str:
    candidate, number = name, 1
    while (sessions_dir / f"{candidate}.json").exists():
        number += 1
        candidate = f"{name} {number}"
    return candidate


def create_session(ask: SessionAsk, *, sessions_dir: Path | None = None) -> Path:
    if sessions_dir is None:
        sessions_dir = SESSIONS_DIR
    sessions_dir.mkdir(parents=True, exist_ok=True)

    fps, total_frames = ffprobe_video_metadata(ask.video_path)

    ask = replace(ask, session_name=_a_session_name_not_yet_taken(sessions_dir, ask.sanitized_name))
    session_path = sessions_dir / f"{ask.sanitized_name}.json"
    ok, detail = safe_atomic_write_json(session_path, build_session_payload(ask, fps, total_frames))
    if not ok:
        raise RuntimeError(f"Could not write {session_path}: {detail}")

    logger.info("Created session: %s", session_path)
    remember_last_session(session_path)
    return session_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a Genaumacher session from a video and timestamp.")
    parser.add_argument("--video", required=True, help="Path to the video file")
    parser.add_argument("--time", required=True, type=float, help="Playback position in seconds")
    parser.add_argument("--name", default="", help="Session name (defaults to video filename stem)")
    parser.add_argument("--seconds", default=DEFAULT_SECONDS, type=float, help="Duration window in seconds")
    args = parser.parse_args(argv)

    try:
        session_path = create_session(
            SessionAsk(args.video, args.time, session_name=args.name, seconds=args.seconds)
        )
        print(str(session_path))
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
