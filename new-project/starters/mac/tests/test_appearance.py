import pytest
from PyQt6.QtCore import QSettings
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication, QFormLayout, QLabel

from APP.core.contrast import ENOUGH, best_on, contrast, readable
from APP.ui import style
from APP.ui.appearance_page import AppearancePage
from APP.ui.main_window import MainWindow
from APP.ui.title import Title

SCREENS = {"white": (1.0, 1.0, 1.0), "light": (0.93, 0.93, 0.93), "dark": (0.12, 0.12, 0.12)}



def test_the_space_grows_with_the_words(app) -> None:
    settings = AppearancePage()
    form = settings.layout()
    assert isinstance(form, QFormLayout)
    before = form.verticalSpacing()
    settings.text_size.setCurrentText("Extra large")
    assert form.verticalSpacing() == 2 * before


def test_a_change_shows_right_away_and_is_still_there_later(app) -> None:
    parts = (Title("Large words"), QLabel("Normal words"))
    before = {part: part.sizeHint().height() for part in parts}
    settings = AppearancePage()
    settings.text_size.setCurrentText("Extra large")
    app.processEvents()
    assert all(part.sizeHint().height() > height for part, height in before.items())
    assert style.saved().text_size == "Extra large"
    assert AppearancePage().text_size.currentText() == "Extra large"


def test_one_button_puts_everything_back(app) -> None:
    settings = AppearancePage()
    settings.text_size.setCurrentText("Large")
    settings.accent.setCurrentText("Yellow")
    settings.reset.click()
    assert style.saved() == style.Look()
    assert settings.accent.currentText() == style.Look().accent


def test_a_choice_that_cannot_be_saved_is_told(app, monkeypatch) -> None:
    monkeypatch.setattr(QSettings, "status", lambda self: QSettings.Status.AccessError)
    settings = AppearancePage()
    settings.text_size.setCurrentText("Large")
    assert not settings.problem.isHidden()


def test_a_damaged_setting_becomes_the_normal_one(app) -> None:
    QSettings().setValue("look/font", "A font that is gone")
    assert style.saved() == style.Look()


@pytest.mark.parametrize("behind", SCREENS.values(), ids=SCREENS)
@pytest.mark.parametrize("accent", [value for value in style.ACCENTS.values() if value])
def test_every_accent_color_can_be_read(accent, behind) -> None:
    color = QColor(accent)
    parts = (color.redF(), color.greenF(), color.blueF())
    assert contrast(readable(parts, behind), behind) >= ENOUGH
    assert contrast(best_on(parts), parts) >= ENOUGH


def test_settings_open_with_the_mac_shortcut(app: QApplication) -> None:
    window = MainWindow()
    assert window.open_settings.shortcut().toString() == "Ctrl+,"
    window.open_settings.trigger()
    assert window.settings_window.isVisible()
    window.settings_window.close()


def test_large_words_get_controls_that_grow(app: QApplication, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests run without the Mac's own controls, so another kind stands in for them."""
    monkeypatch.setattr(style._Now, "controls", "windows")
    style.use(style.Look())
    assert app.style().name() == "windows"
    style.use(style.Look(text_size="Extra large"))
    assert app.style().name() == "fusion"
