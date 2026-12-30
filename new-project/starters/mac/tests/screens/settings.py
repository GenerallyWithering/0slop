from APP.ui.appearance_page import AppearancePage
from APP.ui.settings_window import SettingsWindow


def could_not_save() -> AppearancePage:
    page = AppearancePage()
    page.problem.show()
    return page


# A page behind another one never gets measured, so every page is listed too.
SCREENS = {
    "window": SettingsWindow,
    "appearance": AppearancePage,
    "appearance-not-saved": could_not_save,
}
