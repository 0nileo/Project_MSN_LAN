from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QToolButton, QWidget

from shared.formatting import COLORS, DEFAULT_STYLE, FLAGS, FONTS, SIZES, validate_style


def safe_style(value):
    try:
        return validate_style(value)
    except ValueError:
        return DEFAULT_STYLE


def message_font(style):
    font = QFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont))
    if QFontDatabase.hasFamily(style["font"]):
        font.setFamily(style["font"])
    font.setPointSize(style["size"])
    font.setBold(style["bold"])
    font.setItalic(style["italic"])
    font.setUnderline(style["underline"])
    return font


class FormatBar(QWidget):
    changed = Signal(dict)

    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.setObjectName("formatBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 3, 4, 3)
        layout.setSpacing(4)
        self.family = QComboBox()
        self.family.addItems(FONTS)
        self.size_box = QComboBox()
        self.size_box.addItems([str(size) for size in SIZES])
        self.color = QComboBox()
        names = ("Marino", "Negro", "Azul", "Violeta", "Rojo", "Verde")
        for name, color in zip(names, COLORS, strict=True):
            self.color.addItem(name, color)
            self.color.setItemData(
                self.color.count() - 1, QColor(color), Qt.ItemDataRole.DecorationRole
            )
        for box, name in (
            (self.family, "Fuente"),
            (self.size_box, "Tamaño"),
            (self.color, "Color"),
        ):
            box.setAccessibleName(name)
            box.setToolTip(name)
            layout.addWidget(box)
            box.activated.connect(self.edit)
        self.buttons = {}
        for key, name in zip(FLAGS, ("Negrita", "Cursiva", "Subrayado"), strict=True):
            button = QToolButton()
            button.setText(name[0])
            button.setAccessibleName(name)
            button.setToolTip(name)
            button.setCheckable(True)
            button.setObjectName(key)
            if key == "underline":
                font = button.font()
                font.setUnderline(True)
                button.setFont(font)
            button.clicked.connect(self.edit)
            layout.addWidget(button)
            self.buttons[key] = button
        self.load(DEFAULT_STYLE)
        layout.addStretch()

    def load(self, value):
        style = safe_style(value)
        self.family.setCurrentText(style["font"])
        self.size_box.setCurrentText(str(style["size"]))
        self.color.setCurrentIndex(self.color.findData(style["color"]))
        for key, button in self.buttons.items():
            button.setChecked(style[key])
        self.preview()

    def current(self):
        return {
            "font": self.family.currentText(),
            "size": int(self.size_box.currentText()),
            "color": self.color.currentData(),
            **{key: button.isChecked() for key, button in self.buttons.items()},
        }

    def edit(self):
        self.preview()
        self.changed.emit(self.current())

    def preview(self):
        style = self.current()
        font = message_font(style)
        self.editor.setStyleSheet(
            f'font-family: "{font.family()}"; font-size: {font.pointSize()}pt;'
            f"color: {style['color']};"
            f"font-weight: {'bold' if font.bold() else 'normal'};"
            f"font-style: {'italic' if font.italic() else 'normal'};"
            f"text-decoration: {'underline' if font.underline() else 'none'};"
        )
