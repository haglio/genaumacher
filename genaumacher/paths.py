from __future__ import annotations

from pathlib import Path, PurePath, PureWindowsPath

from app_support import cut_sessions, haglio_settings, library_layout, library_moves
from app_support.video_names import strip_processing_suffixes

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
SESSIONS_DIR = cut_sessions.folder_in(PROJECT_DIR)
RAW_CLIPS_DIR = PROJECT_DIR / "raw_clips"
LAST_SESSION_FILE = SESSIONS_DIR / ".last_session.txt"
NORMALIZE_SCRIPT = PACKAGE_DIR / "normalize.py"


def library_root() -> Path:
    return Path(haglio_settings.value("library_root"))


def homes_of_a_cut(name: str, video: PurePath | str, *, vr: bool) -> tuple[Path, Path]:
    cut = _inbox_folder_for_a_cut_of(PurePath(video), vr) / f"{name}.mp4"
    return cut, library_layout.sound_of(cut)


def _inbox_folder_for_a_cut_of(video: PurePath, vr: bool) -> Path:
    return _place_of_a_cut_of(video, vr).folder_in(library_root(), library_layout.ITEMS)


def _place_of_a_cut_of(video: PurePath, vr: bool) -> library_layout.Place:
    return library_layout.place_of_a_cut(
        library_layout.place_filed_at(video), vr=vr, kept_among=haglio_settings.value("genau_flick_words", "many"))


_WHERE_A_CUT_IS_KEPT = (
    (library_layout.ITEMS, library_moves.STAGES_A_VERSION_IS_KEPT_IN),
    (library_layout.AUDIO, (library_layout.NON_TRASH,)),
)


def a_cut_is_named(name: str, video: PurePath | str, *, vr: bool) -> bool:
    cut = _place_of_a_cut_of(PurePath(video), vr)
    return any(strip_processing_suffixes(kept.stem) == name
               for tree, stages in _WHERE_A_CUT_IS_KEPT for stage in stages
               for kept in _filed_beside_a_cut_in_any_geometry(cut, tree, stage))


def _filed_beside_a_cut_in_any_geometry(cut: library_layout.Place, tree: str, stage: str) -> list[Path]:
    presentation = library_root().joinpath(tree, stage, cut.item_type, cut.presentation)
    if not presentation.is_dir():
        return []
    folders = (geometry / cut.intelligence / cut.category / cut.subcategory for geometry in presentation.iterdir())
    return [kept for folder in folders if folder.is_dir() for kept in folder.iterdir()]


def _filing() -> library_layout.Filing:
    return library_layout.Filing(library_root(), reorganized=True)


def metadata_dir() -> Path:
    return _filing().records


def vr_video_dir() -> PureWindowsPath:
    return PureWindowsPath(library_root()).joinpath(
        library_layout.ITEMS, library_layout.ORIGINALS, library_layout.VIDEOS, library_layout.VR)


def ensure_runtime_dirs() -> None:
    for directory in (SESSIONS_DIR, RAW_CLIPS_DIR):
        directory.mkdir(parents=True, exist_ok=True)


FORBIDDEN_NAME_CHARS = '<>:"/\\|?*'


def sanitize_name(name: str) -> str:
    name = name.strip()
    for ch in FORBIDDEN_NAME_CHARS:
        name = name.replace(ch, "_")
    return name.strip().rstrip(".")


def session_name_for_video(video: str) -> str:
    return sanitize_name(strip_processing_suffixes(PureWindowsPath(video).stem))
