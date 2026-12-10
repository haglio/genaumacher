from __future__ import annotations

from unittest.mock import patch

from shared_ui.loading_window import LoadingCanceled
from shared_ui.preview import Preview, window_title
from shared_ui.testing import loading_at_the_click, loading_process_opened

from genaumacher import app
from genaumacher.window_icons import genaumacher_icon_path


class _Loading:
    def __init__(self, happened: list[str], *, canceled: bool = False):
        self._happened = happened
        self._canceled = canceled

    def say(self, step: str) -> None:
        self._happened.append(f"said {step}")
        if self._canceled:
            raise LoadingCanceled

    def done(self) -> None:
        self._happened.append("done")


def _launch(happened: list[str], loading: _Loading) -> int:
    with loading_at_the_click(loading) as opened, \
         patch.object(app, "launch_state", side_effect=lambda: happened.append("launcher") or None), \
         patch.object(app, "_claim_the_taskbar_identity_before_the_first_window"), \
         patch.object(app, "_name_this_process"), \
         patch.object(app, "_init_logger"):
        result = app.main()
    happened.append(f"opened with {opened.call_count}")
    return result


def test_the_loading_screen_comes_up_at_the_click_and_goes_before_the_launcher_opens():
    happened: list[str] = []

    assert _launch(happened, _Loading(happened)) == 0
    assert happened == [*(f"said {step}" for step, _weight in app.STEPS), "done", "launcher", "opened with 1"]


def test_esc_on_the_loading_screen_opens_no_launcher():
    happened: list[str] = []

    assert _launch(happened, _Loading(happened, canceled=True)) == 0
    assert "launcher" not in happened


def test_the_loading_screen_runs_in_a_process_of_its_own_wearing_genaumachers_taskbar_button(
        monkeypatch):
    monkeypatch.setattr(app.sys, "platform", "win32")

    with loading_process_opened() as opened:
        app.open_the_loading_screen(None)

    opened.assert_called_once_with(
        caption="Genaumacher loading", wordmark="Genaumacher", icon=genaumacher_icon_path(), preview=None,
        steps=app.STEPS, cancel_hint="Press Esc to cancel opening Genaumacher",
        app_id=app.APP_USER_MODEL_ID, taskbar=None)


def test_off_windows_the_loading_screen_wears_no_taskbar_identity(monkeypatch):
    monkeypatch.setattr(app.sys, "platform", "linux")

    with loading_process_opened() as opened:
        app.open_the_loading_screen(None)

    assert opened.call_args.kwargs["app_id"] is None


def test_a_previews_loading_screen_wears_its_own_letter_on_its_taskbar_button():
    with loading_process_opened() as opened:
        app.open_the_loading_screen(Preview("the example"))

    button = opened.call_args.kwargs["taskbar"]
    assert button.name == window_title("Genaumacher", Preview("the example"))
    assert button.icon.is_file()


def test_the_family_tooltips_are_in_place_before_the_launcher_opens():
    happened: list[str] = []

    with patch.object(app, "dress_tooltips", side_effect=lambda _app: happened.append("tooltips")):
        _launch(happened, _Loading(happened))

    assert happened.index("tooltips") < happened.index("launcher")
