# -*- coding: utf-8 -*-
"""设置面板：修改后实时生效"""
from functools import partial

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QFileDialog, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QSlider, QVBoxLayout, QWidget)

from config import DEFAULTS
from widgets import GlassWindow, css_rgba, draw_icon, make_font

TEXT_PRESETS = ["#E8E4DF", "#FFFFFF", "#D9CBB8", "#C9B8A6", "#B8C4CC"]
ICON_PRESETS = ["#F3E6D6", "#FFFFFF", "#E0C9A8", "#C9D6DF", "#E6B8A2"]
THEME_PRESETS = ["#675e55", "#7a6a5c", "#5c6670", "#6b5560", "#4f5a52"]


class ColorRow(QWidget):
    changed = Signal(str)

    def __init__(self, presets, value, default, parent=None):
        super().__init__(parent)
        self.presets = presets
        self.default = default
        self.value = value
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.swatches = []
        for c in presets:
            b = QPushButton()
            b.setFixedSize(28, 28)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(c.upper())
            b.setAccessibleName(c.upper())
            b.clicked.connect(partial(self.set_value, c))
            lay.addWidget(b)
            self.swatches.append((c, b))
        lay.addStretch(1)
        self.edit = QLineEdit()
        self.edit.setMaxLength(7)
        self.edit.setFixedWidth(90)
        self.edit.setAccessibleName("十六进制颜色")
        self.edit.editingFinished.connect(self._from_edit)
        lay.addWidget(self.edit)
        pick = QPushButton("自定义")
        pick.setCursor(Qt.PointingHandCursor)
        pick.clicked.connect(self._pick)
        lay.addWidget(pick)
        reset = QPushButton("默认")
        reset.setCursor(Qt.PointingHandCursor)
        reset.clicked.connect(lambda: self.set_value(self.default))
        lay.addWidget(reset)
        self.set_value(value, emit=False)

    def set_value(self, c, emit=True):
        q = QColor(c)
        if not q.isValid():
            self.edit.setText(self.value.upper())
            return
        self.value = q.name()
        self.edit.setText(self.value.upper())
        for col, b in self.swatches:
            sel = QColor(col).name() == self.value
            b.setStyleSheet(
                f"QPushButton {{ background: {col}; border-radius: 14px; "
                f"border: {'2px solid #ffffff' if sel else '1px solid rgba(255,255,255,70)'}; padding: 0; }}")
        if emit:
            self.changed.emit(self.value)

    def _from_edit(self):
        t = self.edit.text().strip()
        if t and not t.startswith("#"):
            t = "#" + t
        self.set_value(t)

    def _pick(self):
        c = QColorDialog.getColor(QColor(self.value), self.window(), "选择颜色")
        if c.isValid():
            self.set_value(c.name())


class SettingsDialog(GlassWindow):
    changed = Signal(str, object)    # (配置项, 新值)

    def __init__(self, cfg):
        super().__init__(cfg, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint,
                         style="solid")
        self.setWindowTitle("GlassPlayer 设置")
        self.setFixedWidth(500)
        self._drag = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 22, 22, 24)
        lay.setSpacing(14)

        head = QHBoxLayout()
        t1 = QLabel("Settings")
        t1.setObjectName("big")
        t2 = QLabel("设置")
        t2.setObjectName("dim")
        head.addWidget(t1)
        head.addSpacing(8)
        head.addWidget(t2, 0, Qt.AlignBottom)
        head.addStretch(1)
        self.close_btn = _CloseButton()
        self.close_btn.clicked.connect(self.hide)
        head.addWidget(self.close_btn)
        lay.addLayout(head)

        def section(title, w):
            lab = QLabel(title)
            lab.setObjectName("dim")
            lay.addWidget(lab)
            lay.addWidget(w)

        self.text_row = ColorRow(TEXT_PRESETS, cfg.get("text_color"), DEFAULTS["text_color"])
        self.text_row.changed.connect(lambda v: self._set("text_color", v))
        section("文字颜色", self.text_row)

        self.icon_row = ColorRow(ICON_PRESETS, cfg.get("icon_color"), DEFAULTS["icon_color"])
        self.icon_row.changed.connect(lambda v: self._set("icon_color", v))
        section("按钮图标颜色", self.icon_row)

        self.theme_row = ColorRow(THEME_PRESETS, cfg.get("theme_color"), DEFAULTS["theme_color"])
        self.theme_row.changed.connect(lambda v: self._set("theme_color", v))
        section("主题色", self.theme_row)

        self.opacity, op_w = self._slider(0, 80, cfg.get("bg_opacity"), "bg_opacity")
        section("播放器背景阴影深浅", op_w)
        self.scale, sc_w = self._slider(80, 130, cfg.get("font_scale"), "font_scale")
        section("字体大小", sc_w)

        folder = QWidget()
        fl = QHBoxLayout(folder)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(8)
        self.dir_edit = QLineEdit(cfg.get("music_dir"))
        self.dir_edit.setReadOnly(True)
        self.dir_edit.setAccessibleName("音乐文件夹")
        browse = QPushButton("浏览")
        browse.setObjectName("accent")
        browse.setCursor(Qt.PointingHandCursor)
        browse.clicked.connect(self.choose_folder)
        fl.addWidget(self.dir_edit, 1)
        fl.addWidget(browse)
        section("音乐文件夹", folder)

        line = QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet("background: rgba(255,255,255,22);")
        lay.addSpacing(4)
        lay.addWidget(line)

        self.auto_cb = QCheckBox("开机自启")
        self.keys_cb = QCheckBox("接管键盘媒体键（播放/暂停、上一首、下一首）")
        self.lock_cb = QCheckBox("锁定位置（不能拖动）")
        for cb, key in ((self.auto_cb, "autostart"), (self.keys_cb, "media_keys"), (self.lock_cb, "locked")):
            cb.setChecked(bool(cfg.get(key)))
            cb.setCursor(Qt.PointingHandCursor)
            cb.toggled.connect(partial(self._set, key))
            lay.addWidget(cb)

        self.apply_style()
        self.adjustSize()

    def _slider(self, lo, hi, val, key):
        w = QWidget()
        l = QHBoxLayout(w)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(12)
        s = QSlider(Qt.Horizontal)
        s.setRange(lo, hi)
        s.setValue(int(val))
        s.setCursor(Qt.PointingHandCursor)
        lab = QLabel(f"{int(val)}%")
        lab.setFixedWidth(44)
        lab.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        def on(v):
            lab.setText(f"{v}%")
            self._set(key, v)
        s.valueChanged.connect(on)
        l.addWidget(s, 1)
        l.addWidget(lab)
        return s, w

    def _set(self, key, value):
        self.cfg.set(key, value)
        self.changed.emit(key, value)

    def choose_folder(self):
        d = QFileDialog.getExistingDirectory(self, "选择音乐文件夹", self.cfg.get("music_dir"))
        if d:
            self.dir_edit.setText(d)
            self._set("music_dir", d)

    def sync(self):
        """从配置刷新控件（托盘菜单改了设置时调用）"""
        for cb, key in ((self.auto_cb, "autostart"), (self.keys_cb, "media_keys"), (self.lock_cb, "locked")):
            cb.blockSignals(True)
            cb.setChecked(bool(self.cfg.get(key)))
            cb.blockSignals(False)
        self.dir_edit.setText(self.cfg.get("music_dir"))

    def apply_style(self):
        s = self.cfg.get("font_scale") / 100
        text = self.cfg.get("text_color")
        theme = self.cfg.get("theme_color")
        px = round(13 * s)
        self.setFont(make_font(13 * s))
        self.setStyleSheet(f"""
            QWidget {{ color: {text}; background: transparent; font-size: {px}px; }}
            QLabel#big {{ font-family: "Cormorant Garamond", Georgia; font-style: italic; font-size: {round(26 * s)}px; }}
            QLabel#dim {{ color: {css_rgba(text, 190)}; }}
            QLineEdit, QComboBox {{ background: rgba(0,0,0,70); border: 1px solid rgba(255,255,255,45);
                border-radius: 9px; padding: 7px 10px; min-height: 20px; }}
            QLineEdit:focus, QComboBox:focus {{ border: 1px solid {css_rgba(text, 160)}; }}
            QComboBox::drop-down {{ border: none; width: 24px; }}
            QComboBox QAbstractItemView {{ background: #2a2623; border: 1px solid rgba(255,255,255,40);
                selection-background-color: {theme}; outline: none; }}
            QPushButton {{ background: rgba(255,255,255,18); border: 1px solid rgba(255,255,255,45);
                border-radius: 9px; padding: 7px 12px; }}
            QPushButton:hover {{ background: rgba(255,255,255,34); }}
            QPushButton#accent {{ background: {css_rgba(theme, 200)}; }}
            QPushButton#accent:hover {{ background: {theme}; }}
            QSlider::groove:horizontal {{ height: 3px; background: rgba(255,255,255,40); border-radius: 1px; }}
            QSlider::sub-page:horizontal {{ background: {theme}; border-radius: 1px; }}
            QSlider::handle:horizontal {{ background: {text}; width: 14px; height: 14px; margin: -6px 0; border-radius: 7px; }}
            QCheckBox {{ spacing: 10px; padding: 4px 0; }}
            QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px;
                border: 1px solid rgba(255,255,255,90); background: rgba(0,0,0,60); }}
            QCheckBox::indicator:checked {{ background: {theme}; border: 1px solid {text}; }}
        """)
        self.close_btn.color = text
        self.update()

    def open(self):
        self.sync()
        if not self.isVisible():
            scr = self.screen().availableGeometry()
            self.move(scr.center().x() - self.width() // 2, scr.center().y() - self.height() // 2)
        self.show()
        self.apply_glass()
        self.raise_()
        self.activateWindow()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)


class _CloseButton(QPushButton):
    def __init__(self):
        super().__init__()
        self.color = "#E8E4DF"
        self.setFixedSize(40, 40)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("关闭")
        self.setToolTip("关闭")

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.underMouse():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 30))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2), 10, 10)
        draw_icon(p, "close", self.color, QRectF(11, 11, 18, 18))
