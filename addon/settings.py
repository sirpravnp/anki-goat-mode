"""The settings window. It edits the same config.json values as the text editor."""
import copy
import os
import re

from aqt.qt import (QAbstractItemView, QCheckBox, QColor, QColorDialog, QComboBox, QDesktopServices, QDialog,
                    QDialogButtonBox, QFileDialog, QFontDatabase, QImage, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                    QIcon, QListWidget, QListWidgetItem, QPixmap, QPlainTextEdit, QPushButton, QSize, QSpinBox, Qt, QTabWidget,
                    QUrl, QVBoxLayout, QWidget)

CHECKED, UNCHECKED = Qt.CheckState.Checked, Qt.CheckState.Unchecked
ROLE = Qt.ItemDataRole.UserRole
PARTS = {"bg": "Background", "fg": "Text", "soft": "Quiet text", "rule": "Lines", "accent": "Accent",
         "pal-body": "Body", "pal-shade": "Second color", "pal-eyes": "Eyes",
         "pal-pale": "Light patches", "pal-dark": "Markings"}
GROUPS = {"dark": "Dark", "light": "Light", "mascot": "Mascot"}


def check_item(text, key, checked):
    item = QListWidgetItem(text)
    item.setData(ROLE, key)
    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
    item.setCheckState(CHECKED if checked else UNCHECKED)
    return item


def checked_keys(widget):
    items = (widget.item(i) for i in range(widget.count()))
    return [item.data(ROLE) for item in items if item.checkState() == CHECKED]


def picture(svg, colors):
    """A menu icon: the mascot with your colors filled in."""
    values = {**colors["mascot"], "accent": colors["dark"]["accent"]}
    filled = re.sub(r"var\(--([\w-]+)\)", lambda m: values.get(m.group(1), "#888888"), svg)
    pixmap = QPixmap()
    pixmap.loadFromData(filled.encode(), "SVG")
    return QIcon(pixmap.scaled(96, 78, Qt.AspectRatioMode.KeepAspectRatio))


def font_value(text):
    """A picked family becomes a CSS list; a list typed by hand is kept."""
    text = text.strip()
    return text if not text or "," in text or '"' in text or "'" in text else f'"{text}", sans-serif'


class Swatch(QPushButton):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(100)
        self.clicked.connect(self.pick)

    def show_color(self, value):
        self.value = value
        ink = "#000000" if QColor(value).lightness() > 128 else "#ffffff"
        self.setText(value)
        self.setStyleSheet(f"background: {value}; color: {ink}; border: 1px solid #888; border-radius: 6px; padding: 4px;")

    def pick(self):
        color = QColorDialog.getColor(QColor(self.value), self, "Pick a color")
        if color.isValid():
            self.show_color(color.name())


class Settings(QDialog):
    def __init__(self, parent, current, defaults, decks, buttons, dropped_fonts, mascots, files_dir, on_save):
        super().__init__(parent)
        self.setWindowTitle("Theme settings")
        self.setMinimumSize(520, 560)
        self.current, self.defaults, self.decks, self.buttons = current, defaults, decks, buttons
        self.on_save, self.mascots = on_save, mascots
        tabs = QTabWidget()

        # general
        page = QWidget()
        form = QFormLayout(page)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Added to the greeting")
        self.greetings = QPlainTextEdit()
        self.deck_list = QListWidget()
        self.popup = QSpinBox()
        self.popup.setRange(0, 1000)
        self.popup.setSpecialValueText("Off")
        self.popup.setSuffix(" cards")
        form.addRow("Your name", self.name)
        form.addRow("Greetings, one per line\n{time} = Good morning…", self.greetings)
        form.addRow("Main screen decks\nNone ticked = all", self.deck_list)
        self.mascot_box = QComboBox()
        self.mascot_box.setIconSize(QSize(32, 26))
        for key in mascots:
            self.mascot_box.addItem(key.title(), key)
        form.addRow("Mascot", self.mascot_box)
        self.icon_box = QComboBox()
        self.icon_box.addItem("Same as mascot", "mascot")
        for key in mascots:
            self.icon_box.addItem(key.title(), key)
        self.icon_box.addItem("My picture", "custom")
        self.icon_box.addItem("Anki's own", "anki")
        choose = QPushButton("Choose picture\u2026")
        choose.clicked.connect(lambda *_: self.choose_icon(files_dir))
        row = QHBoxLayout()
        row.addWidget(self.icon_box, 1)
        row.addWidget(choose)
        form.addRow("App icon", row)
        form.addRow("Mascot pops up every", self.popup)
        self.deep_claude = QCheckBox("Ask Claude for related cards (sends card text to Anthropic)")
        form.addRow("Deep review", self.deep_claude)
        tabs.addTab(page, "General")

        # look
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.font_box = QComboBox()
        self.font_box.setEditable(True)
        self.font_box.addItems([defaults["font"]] + dropped_fonts + sorted(set(QFontDatabase.families())))
        self.grain = QCheckBox("Grainy background")
        form.addRow("Font", self.font_box)
        form.addRow("", self.grain)
        layout.addLayout(form)
        grid = QGridLayout()
        self.swatches = {}
        for column, (group, title) in enumerate(GROUPS.items()):
            grid.addWidget(QLabel(f"<b>{title}</b>"), 0, column * 2, 1, 2)
            for row, key in enumerate(defaults["colors"][group], 1):
                swatch = self.swatches[group, key] = Swatch()
                grid.addWidget(QLabel(PARTS.get(key, key)), row, column * 2)
                grid.addWidget(swatch, row, column * 2 + 1)
        layout.addLayout(grid)
        files = QPushButton("Open my files folder (fonts, icons, mascot)")
        files.clicked.connect(lambda *_: QDesktopServices.openUrl(QUrl.fromLocalFile(files_dir)))
        layout.addWidget(files)
        layout.addStretch()
        tabs.addTab(page, "Look")

        # buttons
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.position = QComboBox()
        for key in ("left", "right", "top", "bottom"):
            self.position.addItem(key.title(), key)
        form.addRow("Button bar position", self.position)
        layout.addLayout(form)
        layout.addWidget(QLabel("Tick to show. Drag, or use the arrows, to reorder. None ticked keeps Anki's top bar."))
        self.button_list = QListWidget()
        self.button_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        layout.addWidget(self.button_list)
        arrows = QHBoxLayout()
        for text, step in (("Move up", -1), ("Move down", 1)):
            arrow = QPushButton(text)
            arrow.clicked.connect(lambda *_, step=step: self.move_button(step))
            arrows.addWidget(arrow)
        arrows.addStretch()
        layout.addLayout(arrows)
        tabs.addTab(page, "Buttons")

        standard = QDialogButtonBox.StandardButton
        box = QDialogButtonBox(standard.Save | standard.Cancel | standard.RestoreDefaults)
        box.accepted.connect(self.save)
        box.rejected.connect(self.reject)
        box.button(standard.RestoreDefaults).clicked.connect(lambda *_: self.load(self.defaults))
        outer = QVBoxLayout(self)
        outer.addWidget(tabs)
        outer.addWidget(box)
        self.tabs = tabs
        self.load(current)

    def load(self, cfg):
        self.name.setText(cfg["name"])
        self.greetings.setPlainText("\n".join(cfg["greetings"]))
        self.deck_list.clear()
        for deck in self.decks + [d for d in cfg["main_decks"] if d not in self.decks]:
            self.deck_list.addItem(check_item(deck, deck, deck in cfg["main_decks"]))
        self.popup.setValue(cfg["popup_every"])
        self.deep_claude.setChecked(cfg["deep_claude"])
        for index, svg in enumerate(self.mascots.values()):
            self.mascot_box.setItemIcon(index, picture(svg, cfg["colors"]))
        self.mascot_box.setCurrentIndex(max(0, self.mascot_box.findData(cfg["mascot"])))
        self.icon_box.setCurrentIndex(max(0, self.icon_box.findData(cfg["icon"])))
        self.font_box.setCurrentText(cfg["font"])
        self.grain.setChecked(cfg["grain"])
        for (group, key), swatch in self.swatches.items():
            swatch.show_color(cfg["colors"][group][key])
        self.position.setCurrentIndex(max(0, self.position.findData(cfg["sidebar_position"])))
        self.button_list.clear()
        chosen = [k for k in cfg["sidebar"] if k in self.buttons]
        for key in chosen + [k for k in self.buttons if k not in chosen]:
            self.button_list.addItem(check_item(self.buttons[key][1], key, key in chosen))

    def choose_icon(self, files_dir):
        path, _ = QFileDialog.getOpenFileName(self, "Pick an icon picture", "", "Pictures (*.png *.jpg *.jpeg *.icns)")
        if not path:
            return
        picture = QImage(path)
        if picture.isNull():
            return
        os.makedirs(files_dir, exist_ok=True)
        picture.save(os.path.join(files_dir, "icon.png"))
        self.icon_box.setCurrentIndex(self.icon_box.findData("custom"))

    def move_button(self, step):
        row = self.button_list.currentRow()
        if row >= 0 and 0 <= row + step < self.button_list.count():
            self.button_list.insertItem(row + step, self.button_list.takeItem(row))
            self.button_list.setCurrentRow(row + step)

    def values(self):
        cfg = copy.deepcopy(self.current)  # keeps settings the window does not show, such as "hide"
        cfg.update(name=self.name.text().strip(),
                   greetings=[line.strip() for line in self.greetings.toPlainText().splitlines() if line.strip()],
                   main_decks=checked_keys(self.deck_list), popup_every=self.popup.value(),
                   deep_claude=self.deep_claude.isChecked(),
                   font=font_value(self.font_box.currentText()) or self.defaults["font"],
                   grain=self.grain.isChecked(), sidebar=checked_keys(self.button_list),
                   sidebar_position=self.position.currentData(), mascot=self.mascot_box.currentData(),
                   icon=self.icon_box.currentData())
        for (group, key), swatch in self.swatches.items():
            cfg["colors"][group][key] = swatch.value
        return cfg

    def save(self):
        self.on_save(self.values())
        self.accept()
