from __future__ import annotations

from pathlib import Path, PurePath, PureWindowsPath

from app_support import cut_sessions, haglio_settings, library_layout
from app_support.flick_folder import flicks_folder_in, non_ai_flicks_in, vr_flicks_in
from app_support.video_names import strip_processing_suffixes

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
SESSIONS_DIR = cut_sessions.folder_in(PROJECT_DIR)
RAW_CLIPS_DIR = PROJECT_DIR / "raw_clips"
LAST_SESSION_FILE = SESSIONS_DIR / ".last_session.txt"
NORMALIZE_SCRIPT = PACKAGE_DIR / "normalize.py"


def library_root() -> Path:
    return Path(haglio_settings.value("library_root"))


def _placeholder_library_root() -> Path:
    return Path(haglio_settings.EXAMPLE["library_root"])


def _genau_dir() -> Path:
    return Path(haglio_settings.value("genau_dir"))


def _genau_flicks_dir() -> Path:
    flicks = flicks_folder_in(_genau_dir())
    if flicks is None:
        raise FileNotFoundError(f"No folder in {_genau_dir()} is laid out as Genau's "
                                f"{haglio_settings.value('genau_flick_words', 'many')} are")
    return flicks


def flicks_dir() -> Path:
    return non_ai_flicks_in(_genau_flicks_dir())


def vr_flicks_dir() -> Path:
    return vr_flicks_in(_genau_flicks_dir())


def audio_dir() -> Path:
    return Path(haglio_settings.value("genau_audio_dir"))


def homes_of_a_cut(name: str, video: PurePath | str, *, vr: bool) -> tuple[Path, Path]:
    if haglio_settings.library_is_reorganized():
        cut = _inbox_folder_for_a_cut_of(PurePath(video), vr) / f"{name}.mp4"
        return cut, library_layout.sound_of(cut)
    return (vr_flicks_dir() if vr else flicks_dir()) / f"{name}.mp4", audio_dir() / f"{name}.mp3"


def _inbox_folder_for_a_cut_of(video: PurePath, vr: bool) -> Path:
    return _place_of_a_cut_of(video, vr).folder_in(library_root(), library_layout.ITEMS)


def _place_of_a_cut_of(video: PurePath, vr: bool) -> library_layout.Place:
    return library_layout.place_of_a_cut(
        library_layout.place_filed_at(video), vr=vr, kept_among=haglio_settings.value("genau_flick_words", "many"))


_WHERE_A_CUT_IS_KEPT = (
    (library_layout.ITEMS, (library_layout.INBOX, library_layout.ORIGINALS, library_layout.ENHANCED)),
    (library_layout.AUDIO, (library_layout.NON_TRASH,)),
)


def a_cut_is_named(name: str, video: PurePath | str, *, vr: bool) -> bool:
    if not haglio_settings.library_is_reorganized():
        return any(home.exists() for home in homes_of_a_cut(name, video, vr=vr))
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
    return library_layout.Filing(library_root(), haglio_settings.library_is_reorganized())


def metadata_dir() -> Path:
    return _filing().records


def vr_video_dir() -> PureWindowsPath:
    if haglio_settings.library_is_reorganized():
        return PureWindowsPath(library_root()).joinpath(
            library_layout.ITEMS, library_layout.ORIGINALS, library_layout.VIDEOS, library_layout.VR)
    return PureWindowsPath(library_root()) / "videos" / "videos" / "VR"


def library_is_configured() -> bool:
    return library_root() != _placeholder_library_root()


def ensure_runtime_dirs() -> None:
    for directory in (SESSIONS_DIR, RAW_CLIPS_DIR):
        directory.mkdir(parents=True, exist_ok=True)
    if (not library_is_configured() or haglio_settings.library_is_reorganized()
            or flicks_folder_in(_genau_dir()) is None):
        return
    for directory in (flicks_dir(), vr_flicks_dir(), audio_dir()):
        directory.mkdir(parents=True, exist_ok=True)


FORBIDDEN_NAME_CHARS = '<>:"/\\|?*'


def sanitize_name(name: str) -> str:
    name = name.strip()
    for ch in FORBIDDEN_NAME_CHARS:
        name = name.replace(ch, "_")
    return name.strip().rstrip(".")


def session_name_for_video(video: str) -> str:
    return sanitize_name(strip_processing_suffixes(PureWindowsPath(video).stem))
