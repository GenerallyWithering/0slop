"""Hidden windows for the screen checks: BAD must report one rule each, GOOD nothing."""

from collections.abc import Callable

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

type Builder = Callable[[], QWidget]


# ---------- helpers


def prepared(builder: Builder) -> Builder:
    """Start every window from the Mac's 13 pt text, also where the default is smaller."""

    def build() -> QWidget:
        font = QApplication.font()
        font.setPointSize(13)
        QApplication.setFont(font)
        return builder()

    return build


def plain[W: QWidget](window: W, title: str) -> W:
    """Black text on white, so that only the planted mistake can be reported."""
    window.setWindowTitle(title)
    palette = window.palette()
    for role, color in (
        (QPalette.ColorRole.Window, "#ffffff"),
        (QPalette.ColorRole.Base, "#ffffff"),
        (QPalette.ColorRole.Button, "#e8e8e8"),
        (QPalette.ColorRole.WindowText, "#000000"),
        (QPalette.ColorRole.Text, "#000000"),
        (QPalette.ColorRole.ButtonText, "#000000"),
        (QPalette.ColorRole.PlaceholderText, "#555555"),
    ):
        palette.setColor(QPalette.ColorGroup.Active, role, QColor(color))
        palette.setColor(QPalette.ColorGroup.Inactive, role, QColor(color))
    window.setPalette(palette)
    return window


def column(title: str, *widgets: QWidget) -> QWidget:
    window = plain(QWidget(), title)
    layout = QVBoxLayout(window)
    for widget in widgets:
        layout.addWidget(widget)
    return window


def button(text: str) -> QPushButton:
    made = QPushButton(text)
    made.setMinimumHeight(32)
    return made


def dot_icon() -> QIcon:
    pixmap = QPixmap(16, 16)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setBrush(QColor("#000000"))
    painter.drawEllipse(3, 3, 10, 10)
    painter.end()
    return QIcon(pixmap)


def icon_button(width: int = 32, height: int = 32) -> QToolButton:
    made = QToolButton()
    made.setIcon(dot_icon())
    made.setIconSize(QSize(12, 12))
    made.setFixedSize(width, height)
    return made


def styled(text: str, sheet: str) -> QLabel:
    label = QLabel(text)
    label.setStyleSheet(sheet)
    return label


# ---------- ui-contrast


def bad_contrast_palette() -> QWidget:
    hint = QLabel("Last saved yesterday")
    palette = hint.palette()
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#a8a8a8"))
    hint.setPalette(palette)
    return column("Notes", QLabel("Shopping"), hint, button("Edit"))


def bad_contrast_sheet() -> QWidget:
    save = button("Save song")
    save.setStyleSheet("QPushButton { background: #8ec5ff; color: white; border: none; padding: 4px; }")
    return column("Song", QLabel("Blue in Green"), save)


def bad_contrast_rich_text() -> QWidget:
    text = '<b>Invoice 12</b><br><span style="color: #b5b5b5">Not paid yet</span>'
    return column("Invoices", QLabel(text), button("Send"))


def bad_contrast_large_title() -> QWidget:
    return column("Welcome", styled("Welcome", "font-size: 28pt; color: #a0a0a0;"), button("Start"))


def bad_contrast_dark_panel() -> QWidget:
    panel = QFrame()
    panel.setObjectName("panel")
    panel.setStyleSheet("QFrame#panel { background-color: #1f2937; } QLabel { color: #4b5563; }")
    QVBoxLayout(panel).addWidget(QLabel("Offline"))
    return column("Status", QLabel("Connection"), panel)


def good_contrast_disabled() -> QWidget:
    save = button("Save")
    save.setEnabled(False)
    box = QCheckBox("Send a copy")
    box.setMinimumHeight(28)
    box.setStyleSheet("QCheckBox:disabled { color: #c4c4c4; }")
    group = QWidget()
    QVBoxLayout(group).addWidget(box)
    group.setEnabled(False)
    return column("Nothing changed", QLabel("There is nothing to save"), group, save)


def good_contrast_large_gray() -> QWidget:
    # 3.5:1 is enough for a title this large.
    title = styled("Statistics", "font-size: 28pt; color: #888888;")
    return column("Statistics", title, QLabel("12 songs"))


def good_contrast_dark_window() -> QWidget:
    window = plain(QWidget(), "Player")
    window.setObjectName("player")
    window.setStyleSheet("QWidget#player { background-color: #111827; } QLabel { color: #f9fafb; }")
    middle = QWidget()
    inner = QVBoxLayout(middle)
    inner.addWidget(QLabel("Blue in Green"))
    inner.addWidget(QLabel('<span style="color: #fbbf24">Miles Davis</span>'))
    QVBoxLayout(window).addWidget(middle)
    return window


def good_contrast_hidden() -> QWidget:
    window = plain(QWidget(), "Sign in")
    layout = QVBoxLayout(window)
    layout.addWidget(QLabel("Your name"))
    problem = styled("Please fill in your name", "color: #ffe4e4;")
    layout.addWidget(problem)
    problem.hide()
    tag = '<span style="color: #ffffff; background-color: #1d4ed8">&nbsp;new&nbsp;</span> Playlists'
    layout.addWidget(QLabel(tag))
    return window


# ---------- ui-click-size


def bad_click_tiny_icon() -> QWidget:
    close = icon_button(14, 14)
    close.setToolTip("Close the hint")
    return column("Hint", QLabel("Drag songs here"), close)


def bad_click_thin_handle() -> QWidget:
    window = plain(QWidget(), "Sidebar")
    layout = QHBoxLayout(window)
    layout.addWidget(QLabel("Playlists"))
    handle = icon_button(12, 80)
    handle.setAccessibleName("Hide the sidebar")
    layout.addWidget(handle)
    layout.addWidget(QLabel("Songs"))
    return window


def bad_click_flat_link() -> QWidget:
    more = QPushButton("More")
    more.setStyleSheet("QPushButton { border: none; padding: 0; font-size: 10pt; color: #0b57d0; }")
    more.setFixedSize(80, 18)
    return column("Album", QLabel("Kind of Blue"), more)


def bad_click_bare_checkbox() -> QWidget:
    window = plain(QWidget(), "Tasks")
    row = QHBoxLayout(window)
    done = QCheckBox()
    done.setAccessibleName("Done")
    done.setFixedSize(16, 16)
    row.addWidget(done)
    row.addWidget(QLabel("Buy tea"))
    return window


def good_click_spin_box() -> QWidget:
    window = plain(QWidget(), "Export")
    form = QFormLayout(window)
    quality = QSpinBox()
    quality.setRange(1, 100)
    quality.setMinimumSize(90, 32)
    form.addRow("Quality", quality)
    kind = QComboBox()
    kind.addItems(["PNG", "PDF"])
    kind.setMinimumSize(110, 32)
    form.addRow("Format", kind)
    return window


def good_click_small_but_not_clickable() -> QWidget:
    light = QLabel()
    light.setPixmap(dot_icon().pixmap(10, 10))
    light.setFixedSize(10, 10)
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFixedHeight(1)
    return column("Connection", light, line, QLabel("Connected"))


def good_click_exact_limit() -> QWidget:
    window = plain(QWidget(), "Tabs")
    layout = QVBoxLayout(window)
    close = icon_button(20, 20)
    close.setToolTip("Close")
    layout.addWidget(close)
    unused = icon_button(6, 6)
    layout.addWidget(unused)
    unused.hide()
    option = QRadioButton("Every day")
    option.setMinimumHeight(28)
    layout.addWidget(option)
    return window


# ---------- ui-names


def bad_names_icon() -> QWidget:
    return column("Player", QLabel("Blue in Green"), icon_button())


def bad_names_symbol() -> QWidget:
    add = QPushButton("+")
    add.setFixedSize(40, 32)
    return column("Playlists", QLabel("Jazz"), add)


def bad_names_status_tip() -> QWidget:
    remove = QPushButton("×")
    remove.setFixedSize(40, 32)
    remove.setStatusTip("Remove the song")
    remove.setObjectName("removeButton")
    return column("Queue", QLabel("So What"), remove)


def good_names_tool_bar() -> QWidget:
    window = plain(QMainWindow(), "Editor")
    bar = QToolBar("Tools")
    bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
    bar.setMovable(False)
    action = QAction(dot_icon(), "Make bold", window)
    bar.addAction(action)
    tool = bar.widgetForAction(action)
    if tool is not None:
        tool.setMinimumSize(32, 32)
    window.addToolBar(bar)
    window.setCentralWidget(QPlainTextEdit("Buy tea"))
    window.setMinimumSize(300, 200)
    return window


def good_names_symbols() -> QWidget:
    add = QPushButton("+")
    add.setFixedSize(40, 32)
    add.setToolTip("New playlist")
    remove = icon_button()
    remove.setAccessibleName("Remove the playlist")
    return column("Playlists", QLabel("Jazz"), add, remove)


def good_names_short_words() -> QWidget:
    with_icon = button("Play")
    with_icon.setIcon(dot_icon())
    return column("Go to page", QLabel("Go to the last page?"), button("Go"), button("1"), with_icon)


# ---------- ui-one-main-button


def bad_main_two_in_window() -> QWidget:
    save, send = button("Save"), button("Send")
    save.setDefault(True)
    send.setDefault(True)
    return column("New message", QLabel("To: Sam"), save, send)


def bad_main_in_two_panels() -> QWidget:
    panels = []
    for name, action in (("Address", "Save address"), ("Card", "Save card")):
        panel = QFrame()
        layout = QVBoxLayout(panel)
        layout.addWidget(QLabel(name))
        save = button(action)
        save.setDefault(True)
        layout.addWidget(save)
        panels.append(panel)
    return column("Account", *panels)


def good_main_dialog() -> QWidget:
    dialog = plain(QDialog(), "Delete the note?")
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("You cannot undo this."))
    choices = QDialogButtonBox()
    delete, keep = button("Delete"), button("Keep")
    delete.setAutoDefault(True)
    choices.addButton(delete, QDialogButtonBox.ButtonRole.DestructiveRole)
    choices.addButton(keep, QDialogButtonBox.ButtonRole.AcceptRole)
    keep.setDefault(True)
    layout.addWidget(choices)
    return dialog


def good_main_one_per_step() -> QWidget:
    steps = QStackedWidget()
    for text, action in (("Pick a folder", "Next"), ("Ready to import", "Import")):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel(text))
        go = button(action)
        go.setDefault(True)
        layout.addWidget(go)
        steps.addWidget(page)
    return column("Import", steps)


def good_main_none() -> QWidget:
    return column("About", QLabel("Version 1.0"), button("Website"), button("Close"))


# ---------- ui-text-size


def bad_text_small_sheet() -> QWidget:
    note = styled("You can change this later", "font-size: 8px;")
    return column("Name", QLabel("Name of the library"), note)


def bad_text_small_button() -> QWidget:
    more = button("Show details")
    font = more.font()
    font.setPixelSize(9)
    more.setFont(font)
    return column("Problem", QLabel("The song did not open"), more)


def bad_text_light_title() -> QWidget:
    title = QLabel("Good morning")
    font = QFont(title.font())
    font.setPointSize(24)
    font.setWeight(QFont.Weight.Light)
    title.setFont(font)
    return column("Today", title, QLabel("Two things to do"))


def bad_text_small_rich_text() -> QWidget:
    text = 'Total: €12<br><span style="font-size: 7pt">Tax included</span>'
    return column("Receipt", QLabel(text), button("Print"))


def good_text_ten_points() -> QWidget:
    note = QLabel("Counted a minute ago")
    font = QFont(note.font())
    font.setPointSize(10)
    note.setFont(font)
    title = styled("12 songs", "font-size: 24pt; font-weight: 600;")
    return column("Library", title, note)


def good_text_small_without_text() -> QWidget:
    window = plain(QWidget(), "Colors")
    layout = QVBoxLayout(window)
    swatch = styled("", "background: #2563eb; font-size: 4pt;")
    swatch.setFixedSize(32, 32)
    layout.addWidget(swatch)
    layout.addWidget(QLabel("Accent"))
    old = styled("Older versions", "font-size: 6pt; font-weight: 200;")
    layout.addWidget(old)
    old.hide()
    return window


# ---------- ui-cut-off


def bad_cut_button() -> QWidget:
    export = button("Export all songs")
    export.setFixedWidth(70)
    return column("Export", QLabel("12 songs"), export)


def bad_cut_at_smallest_size() -> QWidget:
    path = QLabel("Saved in Documents, Music, Library")
    path.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    window = column("Saved", path, button("Show"))
    window.setMinimumWidth(140)
    window.resize(600, 160)
    return window


def bad_cut_overlap() -> QWidget:
    window = plain(QWidget(), "Profile")
    window.setMinimumSize(320, 140)
    name = QLabel("Sam Jones", window)
    name.setGeometry(20, 20, 200, 30)
    place = QLabel("Amsterdam", window)
    place.setGeometry(20, 34, 200, 30)
    return window


def bad_cut_outside_window() -> QWidget:
    window = plain(QWidget(), "Search")
    window.setMinimumSize(260, 120)
    QLabel("Search the library", window).setGeometry(20, 10, 220, 30)
    find = QPushButton("Search", window)
    find.setGeometry(200, 60, 110, 32)
    return window


def bad_cut_wrapped_too_low() -> QWidget:
    text = QLabel("Your library is stored on this Mac only. Make a backup before you move to a new one.")
    text.setWordWrap(True)
    text.setFixedSize(220, 28)
    return column("Backup", text, button("Back up"))


def good_cut_shortened_with_tooltip() -> QWidget:
    full = "A very long song title that goes on and on until the end"
    title = QLabel()
    title.setFixedWidth(200)
    window = column("Now playing", title, button("Pause"))
    title.setFont(window.font())
    title.setText(title.fontMetrics().elidedText(full, Qt.TextElideMode.ElideRight, 190))
    title.setToolTip(full)
    return window


def good_cut_wrapped() -> QWidget:
    text = QLabel("Your library is stored on this Mac only. Make a backup before you move.")
    text.setWordWrap(True)
    text.setFixedSize(260, 130)
    return column("Backup", text, button("Back up"))


def good_cut_scroll_area() -> QWidget:
    content = QWidget()
    layout = QVBoxLayout(content)
    for number in range(30):
        layout.addWidget(QLabel(f"Song number {number + 1} with a title that is wider than the window"))
    area = QScrollArea()
    area.setWidget(content)
    window = column("Songs", area)
    window.setMinimumSize(240, 200)
    return window


def good_cut_tabs_and_long_field() -> QWidget:
    tabs = QTabWidget()
    for name, text in (("General", "Open at login"), ("Sync", "Sync every hour")):
        page = QWidget()
        box = QCheckBox(text)
        box.setMinimumHeight(28)
        QVBoxLayout(page).addWidget(box)
        tabs.addTab(page, name)
    tabs.setMinimumWidth(280)
    folder = QLineEdit("/Users/sam/Documents/Music/Library/Old recordings/From the attic")
    folder.setMinimumHeight(32)
    return column("Settings", tabs, folder)


BAD_WINDOWS: dict[str, tuple[Builder, str]] = {
    "contrast_palette": (bad_contrast_palette, "ui-contrast"),
    "contrast_sheet": (bad_contrast_sheet, "ui-contrast"),
    "contrast_rich_text": (bad_contrast_rich_text, "ui-contrast"),
    "contrast_large_title": (bad_contrast_large_title, "ui-contrast"),
    "contrast_dark_panel": (bad_contrast_dark_panel, "ui-contrast"),
    "click_tiny_icon": (bad_click_tiny_icon, "ui-click-size"),
    "click_thin_handle": (bad_click_thin_handle, "ui-click-size"),
    "click_flat_link": (bad_click_flat_link, "ui-click-size"),
    "click_bare_checkbox": (bad_click_bare_checkbox, "ui-click-size"),
    "names_icon": (bad_names_icon, "ui-names"),
    "names_symbol": (bad_names_symbol, "ui-names"),
    "names_status_tip": (bad_names_status_tip, "ui-names"),
    "main_two_in_window": (bad_main_two_in_window, "ui-one-main-button"),
    "main_in_two_panels": (bad_main_in_two_panels, "ui-one-main-button"),
    "text_small_sheet": (bad_text_small_sheet, "ui-text-size"),
    "text_small_button": (bad_text_small_button, "ui-text-size"),
    "text_light_title": (bad_text_light_title, "ui-text-size"),
    "text_small_rich_text": (bad_text_small_rich_text, "ui-text-size"),
    "cut_button": (bad_cut_button, "ui-cut-off"),
    "cut_at_smallest_size": (bad_cut_at_smallest_size, "ui-cut-off"),
    "cut_overlap": (bad_cut_overlap, "ui-cut-off"),
    "cut_outside_window": (bad_cut_outside_window, "ui-cut-off"),
    "cut_wrapped_too_low": (bad_cut_wrapped_too_low, "ui-cut-off"),
}

GOOD_WINDOWS: dict[str, Builder] = {
    "contrast_disabled": good_contrast_disabled,
    "contrast_large_gray": good_contrast_large_gray,
    "contrast_dark_window": good_contrast_dark_window,
    "contrast_hidden": good_contrast_hidden,
    "click_spin_box": good_click_spin_box,
    "click_small_but_not_clickable": good_click_small_but_not_clickable,
    "click_exact_limit": good_click_exact_limit,
    "names_tool_bar": good_names_tool_bar,
    "names_symbols": good_names_symbols,
    "names_short_words": good_names_short_words,
    "main_dialog": good_main_dialog,
    "main_one_per_step": good_main_one_per_step,
    "main_none": good_main_none,
    "text_ten_points": good_text_ten_points,
    "text_small_without_text": good_text_small_without_text,
    "cut_shortened_with_tooltip": good_cut_shortened_with_tooltip,
    "cut_wrapped": good_cut_wrapped,
    "cut_scroll_area": good_cut_scroll_area,
    "cut_tabs_and_long_field": good_cut_tabs_and_long_field,
}

BAD: dict[str, tuple[Builder, str]] = {
    name: (prepared(builder), rule) for name, (builder, rule) in BAD_WINDOWS.items()
}
GOOD: dict[str, Builder] = {name: prepared(builder) for name, builder in GOOD_WINDOWS.items()}
