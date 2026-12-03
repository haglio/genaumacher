from __future__ import annotations

from pathlib import Path, PurePath, PureWindowsPath

from app_support import haglio_settings, library_layout
from app_support.flick_folder import flicks_folder_in, non_ai_flicks_in, vr_flicks_in

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
SESSIONS_DIR = PROJECT_DIR / "sessions"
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


CUT_FROM_NO_SORTED_VIDEO = "other"


def homes_of_a_cut(name: str, video: PurePath | str, *, vr: bool) -> tuple[Path, Path]:
    if haglio_settings.library_is_reorganized():
        cut = _inbox_folder_for_a_cut_of(PurePath(video), vr) / f"{name}.mp4"
        return cut, library_layout.sound_of(cut)
    return (vr_flicks_dir() if vr else flicks_dir()) / f"{name}.mp4", audio_dir() / f"{name}.mp3"


def _inbox_folder_for_a_cut_of(video: PurePath, vr: bool) -> Path:
    filed = library_layout.place_filed_at(video)
    sorted_under = CUT_FROM_NO_SORTED_VIDEO if filed is None or filed.made_by_a_model else filed.subcategory
    return library_layout.Place(
        library_layout.INBOX, haglio_settings.value("genau_flick_words", "many"),
        library_layout.VR if vr else library_layout.FLAT, library_layout.UNSPECIFIED_GEOMETRY,
        library_layout.NON_AI, library_layout.GENAUMACHER, sorted_under,
    ).folder_in(library_root(), library_layout.ITEMS)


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
