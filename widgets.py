# -*- coding: utf-8 -*-
"""界面：玻璃窗口、按钮、进度圆环、播放器主体、播放列表面板"""
import math
import time

from PySide6.QtCore import QByteArray, QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QGuiApplication, QPainter,
                           QPainterPath, QPen)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QGraphicsDropShadowEffect,
                               QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QStyle, QStyledItemDelegate,
                               QVBoxLayout, QWidget)

import winsys
from i18n import on_change, tr
from player import artist_name, fmt_time, mode_name

# ---------------- 图标（细线条 SVG） ----------------
_SVG_HEAD = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
             'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">')
ICONS = {
    "mode0": '<path d="M4 7h11M4 12h11M4 17h7"/><path d="M17 14l3 3-3 3M14 17h6"/>',
    "mode1": '<path d="M17 2l3 3-3 3"/><path d="M4 11V9a4 4 0 0 1 4-4h12"/><path d="M7 22l-3-3 3-3"/><path d="M20 13v2a4 4 0 0 1-4 4H4"/>',
    "mode2": '<path d="M17 2l3 3-3 3"/><path d="M4 11V9a4 4 0 0 1 4-4h12"/><path d="M7 22l-3-3 3-3"/><path d="M20 13v2a4 4 0 0 1-4 4H4"/><path d="M11 10l1.5-1v6"/>',
    "mode3": '<path d="M16 3h5v5"/><path d="M4 20L21 3"/><path d="M21 16v5h-5"/><path d="M15 15l6 6"/><path d="M4 4l5 5"/>',
    "prev": '<path d="M19 20L9 12l10-8v16z"/><path d="M5 19V5"/>',
    "next": '<path d="M5 4l10 8-10 8V4z"/><path d="M19 5v14"/>',
    "play": '<path d="M8 4.5v15l12-7.5-12-7.5z"/>',
    "pause": '<path d="M8 5v14M16 5v14"/>',
    "list": '<path d="M3 6h12M3 12h12M3 18h8"/><circle cx="18" cy="17" r="2.5"/><path d="M20.5 17V7l-3 1"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
}
_renderers = {}


def draw_icon(p: QPainter, name: str, color: str, rect: QRectF):
    key = (name, color)
    r = _renderers.get(key)
    if r is None:
        svg = _SVG_HEAD + ICONS[name].replace("currentColor", color) + "</svg>"
        svg = svg.replace('stroke="currentColor"', f'stroke="{color}"')
        r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        _renderers[key] = r
    r.render(p, rect)


# ---------------- 颜色与字体 ----------------
def qc(hex_color: str, alpha: int = 255) -> QColor:
    c = QColor(hex_color)
    if not c.isValid():
        c = QColor("#ffffff")
    c.setAlpha(max(0, min(255, alpha)))
    return c


def css_rgba(hex_color: str, alpha: int) -> str:
    c = qc(hex_color)
    return f"rgba({c.red()},{c.green()},{c.blue()},{max(0, min(255, alpha))})"


def mix(a: str, b: str, t: float) -> str:
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * t),
                  round(ca.green() + (cb.green() - ca.green()) * t),
                  round(ca.blue() + (cb.blue() - ca.blue()) * t)).name()


SERIF = ["Cormorant Garamond", "Noto Serif SC", "Source Han Serif SC", "思源宋体",
         "Georgia", "Microsoft YaHei UI"]
CJK_SERIF = ["Noto Serif SC", "Source Han Serif SC", "思源宋体", "Georgia", "Microsoft YaHei UI"]


def make_font(px: float, latin=False, bold=False, italic=False) -> QFont:
    f = QFont()
    f.setFamilies(SERIF if latin else CJK_SERIF)
    f.setPixelSize(max(8, round(px)))
    f.setBold(bold)
    f.setItalic(italic)
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


# ---------------- 玻璃窗口基类 ----------------
class GlassWindow(QWidget):
    """无边框窗口基类。
    style="shadow"：几乎透明，只有一层边缘柔和渐隐的淡阴影（播放器、播放列表）
    style="solid" ：完全不透明的深色面板（设置窗口）
    """

    def __init__(self, cfg, flags, parent=None, style="shadow"):
        super().__init__(parent, flags)
        self.cfg = cfg
        self.style_kind = style
        self.shadow_boost = 1.0
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoSystemBackground)

    def apply_glass(self):
        # 不再使用系统模糊；Win11 下实色窗口用系统圆角
        winsys.apply_glass(int(self.winId()), "none")
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if self.style_kind == "solid":
            path = QPainterPath()
            path.addRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
            p.fillPath(path, QColor(mix("#1c1a18", self.cfg.get("theme_color"), 0.12)))
            p.setPen(QPen(QColor(255, 255, 255, 30), 1))
            p.drawPath(path)
            return
        # 淡阴影：由外向内叠加多层圆角矩形，边缘自然渐隐、中心略深
        total = 255 * self.cfg.get("bg_opacity") / 100 * self.shadow_boost
        steps, feather = 14, 22.0
        p.setPen(Qt.NoPen)
        base = QColor(8, 7, 6)
        for i in range(steps):
            inset = feather * i / steps
            base.setAlpha(max(1, round(total / steps)))
            p.setBrush(base)
            rr = r.adjusted(inset, inset, -inset, -inset)
            rad = max(4.0, 24 - inset * 0.6)
            p.drawRoundedRect(rr, rad, rad)


# ---------------- 图标按钮 ----------------
class IconButton(QAbstractButton):
    def __init__(self, icon: str, tip: str = "", size=44, icon_px=20, parent=None):
        super().__init__(parent)
        self.icon = icon
        self.icon_px = icon_px
        self.active = False
        self.icon_color = "#F3E6D6"
        self.theme = "#675e55"
        self.setFixedSize(size, size)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)
        self.setToolTip(tip)
        self.setAccessibleName(tip)

    def set_icon(self, icon: str, tip: str = None):
        self.icon = icon
        if tip is not None:
            self.setToolTip(tip)
            self.setAccessibleName(tip)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        hover = self.underMouse()
        bg = qc(self.theme, 235 if self.active else (150 if hover else 108))
        if self.isDown():
            bg = qc(self.theme, 255)
        p.setBrush(bg)
        p.setPen(QPen(qc(self.icon_color, 120 if hover else 72), 1))
        p.drawRoundedRect(r, 12, 12)
        if hover:  # 悬停光晕
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(qc(self.icon_color, 40), 3))
            p.drawRoundedRect(r.adjusted(-0.5, -0.5, 0.5, 0.5), 12, 12)
        s = self.icon_px + (1 if hover else 0)
        c = self.rect().center()
        draw_icon(p, self.icon, self.icon_color, QRectF(c.x() - s / 2 + 0.5, c.y() - s / 2 + 0.5, s, s))


# ---------------- 播放按钮 + 进度圆环 ----------------
class PlayRing(QWidget):
    toggled = Signal()
    seek = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(64, 64)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)
        self.progress = 0.0
        self.playing = False
        self.theme = "#675e55"
        self.setToolTip(tr("tip_ring"))

    def set_progress(self, f: float):
        f = max(0.0, min(1.0, f))
        if abs(f - self.progress) > 0.0005:
            self.progress = f
            self.update()

    def set_playing(self, on: bool):
        self.playing = on
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ring = QRectF(3.5, 3.5, 57, 57)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 38), 3))
        p.drawEllipse(ring)
        ring_color = mix(self.theme, "#ffffff", 0.62)
        if self.progress > 0:
            glow = QPen(qc(ring_color, 70), 6, Qt.SolidLine, Qt.RoundCap)
            p.setPen(glow)
            p.drawArc(ring, 90 * 16, -int(self.progress * 360 * 16))
            p.setPen(QPen(qc(ring_color), 3, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(ring, 90 * 16, -int(self.progress * 360 * 16))
        hover = self.underMouse()
        p.setPen(QPen(QColor(255, 255, 255, 80), 1))
        p.setBrush(qc(self.theme, 255 if hover else 215))
        p.drawEllipse(QRectF(8, 8, 48, 48))
        draw_icon(p, "pause" if self.playing else "play", "#ffffff", QRectF(21, 21, 22, 22))

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return super().mousePressEvent(e)
        dx = e.position().x() - 32
        dy = e.position().y() - 32
        d = math.hypot(dx, dy)
        if d <= 25:
            self.toggled.emit()
        elif d <= 34:
            ang = math.atan2(dx, -dy) % (2 * math.pi)   # 从正上方顺时针
            self.seek.emit(ang / (2 * math.pi))
        e.accept()


# ---------------- 滚动标题 ----------------
class MarqueeLabel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.text = ""
        self.color = "#E8E4DF"
        self._off = 0.0
        self._hold = 60
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(30)

    def set_text(self, t: str):
        self.text = t
        self._off = 0.0
        self._hold = 60
        self.setFixedHeight(QFontMetrics(self.font()).height() + 2)
        self.update()

    def setFont(self, f):
        super().setFont(f)
        self.setFixedHeight(QFontMetrics(f).height() + 2)

    def _tick(self):
        tw = QFontMetrics(self.font()).horizontalAdvance(self.text)
        if tw <= self.width():
            if self._off:
                self._off = 0
                self.update()
            return
        if self._hold > 0:
            self._hold -= 1
            return
        self._off += 0.6
        if self._off >= tw + 48:
            self._off = 0
            self._hold = 60
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        fm = QFontMetrics(self.font())
        tw = fm.horizontalAdvance(self.text)
        y = fm.ascent() + 1
        xs = [-self._off]
        if tw > self.width():
            xs.append(-self._off + tw + 48)
        for x in xs:
            p.setPen(QColor(0, 0, 0, 120))
            p.drawText(QPoint(int(x), y + 1), self.text)
            p.setPen(qc(self.color))
            p.drawText(QPoint(int(x), y), self.text)


# ---------------- 播放器主体 ----------------
class PlayerWidget(GlassWindow):
    W, H = 380, 136                 # 默认大小
    MIN_W, MIN_H = 300, 136         # 可调范围
    MAX_W, MAX_H = 900, 260
    GRIP = 8                        # 边缘拖拽感应宽度（px）
    CORNER = 20                     # 角落感应范围（px），沿边向内延伸，便于对角拖

    def __init__(self, cfg, core):
        super().__init__(cfg, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnBottomHint)
        self.core = core
        self.context_menu = None
        self._drag = None
        self._resize = None         # (边, 起始全局坐标, 起始几何)
        self._hotkeys = []
        self.setMinimumSize(self.MIN_W, self.MIN_H)
        self.setMaximumSize(self.MAX_W, self.MAX_H)
        self.setMouseTracking(True)
        self.resize(*self._saved_size())
        self.setWindowTitle("GlassPlayer")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 10)
        lay.setSpacing(2)
        self.title = MarqueeLabel()
        self.artist = QLabel()
        self.artist.setAttribute(Qt.WA_TransparentForMouseEvents)
        # 子控件显式使用箭头光标，避免继承窗口边缘的缩放光标
        self.title.setCursor(Qt.ArrowCursor)
        self.artist.setCursor(Qt.ArrowCursor)
        shadow = QGraphicsDropShadowEffect(self.artist)       # 文字阴影，背景很淡时也看得清
        shadow.setBlurRadius(8)
        shadow.setOffset(0, 1)
        shadow.setColor(QColor(0, 0, 0, 200))
        self.artist.setGraphicsEffect(shadow)
        lay.addWidget(self.title)
        lay.addWidget(self.artist)
        lay.addStretch(1)

        row = QHBoxLayout()
        row.setSpacing(0)
        self.mode_btn = IconButton("mode0", mode_name(0))
        self.prev_btn = IconButton("prev", tr("prev"), icon_px=22)
        self.ring = PlayRing()
        self.next_btn = IconButton("next", tr("next"), icon_px=22)
        self.list_btn = IconButton("list", tr("playlist"))
        for i, w in enumerate([self.mode_btn, self.prev_btn, self.ring, self.next_btn, self.list_btn]):
            if i:
                row.addStretch(1)
            row.addWidget(w, 0, Qt.AlignVCenter)
        lay.addLayout(row)

        self.toast = QLabel(self)       # 音量提示
        self.toast.hide()
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self.toast.hide)

        self.mode_btn.clicked.connect(core.cycle_mode)
        self.prev_btn.clicked.connect(core.prev)
        self.next_btn.clicked.connect(lambda: core.next(auto=False))
        self.ring.toggled.connect(core.toggle)
        self.ring.seek.connect(core.seek_fraction)
        core.trackChanged.connect(self.on_track)
        core.playingChanged.connect(self.ring.set_playing)
        core.progressChanged.connect(self.ring.set_progress)
        core.modeChanged.connect(self.on_mode)
        core.tracksChanged.connect(lambda: self.on_track(core.index))

        self.apply_style()
        self.on_mode(core.mode)
        self.on_track(-1)
        on_change(self.retranslate)

    # ---------- 外观 ----------
    def apply_style(self):
        s = self.cfg.get("font_scale") / 100
        text = self.cfg.get("text_color")
        theme = self.cfg.get("theme_color")
        icon = self.cfg.get("icon_color")
        self.title.setFont(make_font(16 * s, bold=True))
        self.title.color = text
        self.artist.setFont(make_font(12 * s))
        self.artist.setStyleSheet(f"color: {css_rgba(text, 175)}; background: transparent;")
        self.toast.setFont(make_font(12 * s))
        self.toast.setStyleSheet(
            f"color:{text}; background: rgba(0,0,0,110); border-radius: 8px; padding: 3px 8px;")
        for b in (self.mode_btn, self.prev_btn, self.next_btn, self.list_btn):
            b.icon_color, b.theme = icon, theme
            b.update()
        self.ring.theme = theme
        self.ring.update()
        self.title.update()
        self.update()

    def _show_track_text(self):
        t = self.core.current()
        if t:
            self.title.set_text(t["title"])
            self.artist.setText(f'{artist_name(t)}  ·  {fmt_time(t["duration"])}')
        elif not self.core.tracks:
            self.title.set_text(tr("no_music"))
            self.artist.setText(tr("no_music_hint"))

    def on_track(self, i):
        self._show_track_text()
        self.ring.set_progress(0)

    def on_mode(self, m):
        self.mode_btn.set_icon(f"mode{m}", mode_name(m))
        if self.isVisible():
            self.show_toast(mode_name(m))

    def retranslate(self):
        """界面语言切换后刷新所有文字（不打断播放进度）"""
        self.mode_btn.set_icon(f"mode{self.core.mode}", mode_name(self.core.mode))
        for b, key in ((self.prev_btn, "prev"), (self.next_btn, "next"), (self.list_btn, "playlist")):
            b.set_icon(b.icon, tr(key))
        self.ring.setToolTip(tr("tip_ring"))
        self._show_track_text()
        self.toast.hide()

    def show_toast(self, text):
        self.toast.setText(text)
        self.toast.adjustSize()
        # 与「艺术家 · 时长」同一行高，垂直居中对齐
        y = self.artist.geometry().center().y() - self.toast.height() // 2
        self.toast.move(self.width() - self.toast.width() - 16, y)
        self.toast.show()
        self.toast.raise_()
        self._toast_timer.start(1200)

    # ---------- 大小 ----------
    def _saved_size(self):
        s = self.cfg.get("size")
        try:
            w, h = int(s[0]), int(s[1])
        except (TypeError, ValueError, IndexError):
            return self.W, self.H
        return (max(self.MIN_W, min(self.MAX_W, w)),
                max(self.MIN_H, min(self.MAX_H, h)))

    def reset_size(self):
        """恢复默认大小，保持左下角位置不动"""
        g = self.geometry()
        self.setGeometry(g.x(), g.y() + g.height() - self.H, self.W, self.H)
        self.cfg.set("size", None)
        self.cfg.set("pos", [self.x(), self.y()])

    def _edges_at(self, pos):
        """返回鼠标所在的边：(左, 上, 右, 下)。靠近角落时自动判为对角"""
        g, c, w, h = self.GRIP, self.CORNER, self.width(), self.height()
        x, y = pos.x(), pos.y()
        l, t, r, b = x < g, y < g, x >= w - g, y >= h - g
        if t or b:            # 在上/下边带内，靠近左右两端 → 角
            l, r = l or x < c, r or x >= w - c
        if l or r:            # 在左/右边带内，靠近上下两端 → 角
            t, b = t or y < c, b or y >= h - c
        return (l, t, r, b)

    @staticmethod
    def _edge_cursor(edges):
        l, t, r, b = edges
        if (l and t) or (r and b):
            return Qt.SizeFDiagCursor
        if (r and t) or (l and b):
            return Qt.SizeBDiagCursor
        if l or r:
            return Qt.SizeHorCursor
        return Qt.SizeVerCursor

    def _do_resize(self, global_pos):
        edges, start, g0 = self._resize
        l, t, r, b = edges
        dx, dy = global_pos.x() - start.x(), global_pos.y() - start.y()
        x, y, w, h = g0.x(), g0.y(), g0.width(), g0.height()
        if l or r:
            nw = max(self.MIN_W, min(self.MAX_W, w - dx if l else w + dx))
            x = x + w - nw if l else x      # 拖左边时右边缘保持不动
            w = nw
        if t or b:
            nh = max(self.MIN_H, min(self.MAX_H, h - dy if t else h + dy))
            y = y + h - nh if t else y      # 拖上边时下边缘保持不动
            h = nh
        self.setGeometry(x, y, w, h)

    # ---------- 位置 ----------
    def place(self, reset=False):
        pos = None if reset else self.cfg.get("pos")
        if pos and QGuiApplication.screenAt(QPoint(int(pos[0]) + 20, int(pos[1]) + 20)):
            self.move(int(pos[0]), int(pos[1]))
            return
        g = QGuiApplication.primaryScreen().availableGeometry()
        self.move(g.left() + 32, g.bottom() - self.height() - 36 + 1)
        if reset:
            self.cfg.set("pos", None)

    # ---------- 交互 ----------
    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or self.cfg.get("locked"):
            return
        edges = self._edges_at(e.position().toPoint())
        if any(edges):
            self._resize = (edges, e.globalPosition().toPoint(), self.geometry())
        else:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._resize is not None and e.buttons() & Qt.LeftButton:
            self._do_resize(e.globalPosition().toPoint())
        elif self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)
        elif not e.buttons():
            edges = self._edges_at(e.position().toPoint())
            if any(edges) and not self.cfg.get("locked"):
                self.setCursor(self._edge_cursor(edges))
            else:
                self.unsetCursor()

    def mouseReleaseEvent(self, e):
        if self._resize is not None:
            self._resize = None
            self.cfg.set("size", [self.width(), self.height()], save=False)
            self.cfg.set("pos", [self.x(), self.y()])
        elif self._drag is not None:
            self._drag = None
            self.cfg.set("pos", [self.x(), self.y()])

    def leaveEvent(self, e):
        if self._resize is None:
            self.unsetCursor()
        super().leaveEvent(e)

    def contextMenuEvent(self, e):
        if self.context_menu:
            self.context_menu.exec(e.globalPos())

    def wheelEvent(self, e):
        dy = e.angleDelta().y()
        if dy:
            v = self.core.volume() + (5 if dy > 0 else -5)
            self.core.set_volume(v)
            self.show_toast(tr("volume", v=self.core.volume()))

    # ---------- 媒体键 ----------
    def set_media_keys(self, on: bool):
        hwnd = int(self.winId())
        winsys.unregister_media_keys(hwnd)
        self._hotkeys = winsys.register_media_keys(hwnd) if on else []

    def nativeEvent(self, event_type, message):
        hid = winsys.parse_hotkey(message)
        if hid == winsys.HOTKEY_PLAY:
            self.core.toggle()
        elif hid == winsys.HOTKEY_NEXT:
            self.core.next(auto=False)
        elif hid == winsys.HOTKEY_PREV:
            self.core.prev()
        if hid:
            return True, 0
        return super().nativeEvent(event_type, message)


# ---------------- 播放列表 ----------------
class TrackDelegate(QStyledItemDelegate):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel

    def sizeHint(self, opt, index):
        return QSize(max(100, self.panel.list.viewport().width() - 2),
                     round(48 * self.panel.cfg.get("font_scale") / 100))

    def paint(self, p, opt, index):
        cfg, core = self.panel.cfg, self.panel.core
        i = index.data(Qt.UserRole)
        if i is None or i >= len(core.tracks):
            return
        t = core.tracks[i]
        s = cfg.get("font_scale") / 100
        text, theme = cfg.get("text_color"), cfg.get("theme_color")
        accent = mix(theme, "#ffffff", 0.62)
        active = i == core.index
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(opt.rect).adjusted(4, 2, -4, -2)
        if active:
            p.setPen(Qt.NoPen)
            p.setBrush(qc(theme, 130))
            p.drawRoundedRect(r, 10, 10)
        elif opt.state & QStyle.State_MouseOver:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 16))
            p.drawRoundedRect(r, 10, 10)

        left = QRectF(r.left() + 6, r.top(), 28, r.height())
        if active:   # 音浪动画
            ph = self.panel.phase if core.is_playing() else 0.0
            for k in range(3):
                h = 4 + 8 * (0.5 + 0.5 * math.sin(ph + k * 1.9)) if core.is_playing() else 5 + k * 2
                x = left.center().x() - 5.5 + k * 4.5
                p.setPen(Qt.NoPen)
                p.setBrush(qc(accent))
                p.drawRoundedRect(QRectF(x, left.center().y() + 6 - h, 2.5, h), 1, 1)
        else:
            p.setFont(make_font(15 * s, latin=True))
            p.setPen(qc(text, 150))
            p.drawText(left, Qt.AlignCenter, f"{i + 1:02d}")

        tx = left.right() + 10
        tw = r.right() - tx - 52
        tf = make_font(14 * s)
        af = make_font(11 * s)
        th, ah = QFontMetrics(tf).height(), QFontMetrics(af).height()
        top = r.center().y() - (th + ah) / 2
        p.setFont(tf)
        p.setPen(QColor("#ffffff") if active else qc(text))
        p.drawText(QRectF(tx, top, tw, th), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetrics(tf).elidedText(t["title"], Qt.ElideRight, int(tw)))
        p.setFont(af)
        p.setPen(qc(text, 150))
        p.drawText(QRectF(tx, top + th, tw, ah), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetrics(af).elidedText(artist_name(t), Qt.ElideRight, int(tw)))
        p.setFont(make_font(14 * s, latin=True))
        p.setPen(qc(text, 180))
        p.drawText(QRectF(r.right() - 50, r.top(), 42, r.height()), Qt.AlignRight | Qt.AlignVCenter,
                   fmt_time(t["duration"]))
        p.restore()


class PlaylistPanel(GlassWindow):
    def __init__(self, cfg, core, anchor: QWidget):
        super().__init__(cfg, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.shadow_boost = 1.7     # 列表文字多，阴影稍深一点保证可读
        self.core = core
        self.anchor = anchor
        self.phase = 0.0
        self._hidden_at = 0.0
        self.setFixedWidth(PlayerWidget.W)   # 实际宽度在 open() 时跟随播放器

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 14, 12, 12)
        lay.setSpacing(6)
        head = QHBoxLayout()
        head.setContentsMargins(8, 0, 8, 6)
        self.h_title = QLabel(tr("playlist"))
        self.h_info = QLabel()
        head.addWidget(self.h_title)
        head.addStretch(1)
        head.addWidget(self.h_info)
        lay.addLayout(head)
        line = QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet("background: rgba(255,255,255,20);")
        lay.addWidget(line)

        self.list = QListWidget()
        self.list.setItemDelegate(TrackDelegate(self))
        self.list.setMouseTracking(True)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setFrameShape(QListWidget.NoFrame)
        self.list.setFocusPolicy(Qt.StrongFocus)
        self.list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { background: transparent; }
            QScrollBar:vertical { background: transparent; width: 6px; margin: 2px; }
            QScrollBar::handle:vertical { background: rgba(255,255,255,60); border-radius: 3px; min-height: 30px; }
            QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
            QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
        """)
        # 双击或回车播放
        self.list.itemActivated.connect(lambda it: self.core.play_index(it.data(Qt.UserRole)))
        lay.addWidget(self.list)

        self.empty = QLabel(tr("empty_list"))
        self.empty.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.empty)

        self._anim = QTimer(self)
        self._anim.timeout.connect(self._tick)

        core.tracksChanged.connect(self.rebuild)
        core.trackChanged.connect(lambda _: self.list.viewport().update())
        core.modeChanged.connect(lambda _: self.update_info())
        self.apply_style()
        self.rebuild()
        on_change(self.retranslate)

    def apply_style(self):
        s = self.cfg.get("font_scale") / 100
        text = self.cfg.get("text_color")
        self.h_title.setFont(make_font(20 * s, latin=True, italic=True))
        self.h_title.setStyleSheet(f"color:{text}; background: transparent;")
        self.h_info.setFont(make_font(12 * s))
        self.h_info.setStyleSheet(f"color:{css_rgba(text, 185)}; background: transparent;")
        self.empty.setFont(make_font(13 * s))
        self.empty.setStyleSheet(f"color:{css_rgba(text, 185)}; background: transparent; padding: 18px;")
        self.list.doItemsLayout()
        self.list.viewport().update()
        self.update()

    def update_info(self):
        n = len(self.core.tracks)
        count = tr("tracks_one" if n == 1 else "tracks_many", n=n)
        self.h_info.setText(f"{count} · {mode_name(self.core.mode)}")

    def retranslate(self):
        self.h_title.setText(tr("playlist"))
        self.empty.setText(tr("empty_list"))
        self.update_info()
        self.list.viewport().update()

    def rebuild(self):
        self.list.clear()
        for i in range(len(self.core.tracks)):
            it = QListWidgetItem()
            it.setData(Qt.UserRole, i)
            self.list.addItem(it)
        has = bool(self.core.tracks)
        self.list.setVisible(has)
        self.empty.setVisible(not has)
        self.update_info()

    def toggle(self):
        if self.isVisible():
            self.hide()
            return
        if time.monotonic() - self._hidden_at < 0.25:   # 刚被外部点击关掉，不再立刻打开
            return
        self.open()

    def open(self):
        self.setFixedWidth(self.anchor.width())
        s = self.cfg.get("font_scale") / 100
        rows = min(max(len(self.core.tracks), 1), 7)
        list_h = round(rows * 48 * s) + 4
        self.list.setFixedHeight(list_h)
        h = list_h + 14 + 12 + 6 + 1 + round(34 * s) if self.core.tracks else 160
        self.setFixedHeight(h)
        a = self.anchor.frameGeometry()
        y = a.top() - h - 12
        scr = self.anchor.screen().availableGeometry()
        if y < scr.top():
            y = a.bottom() + 12
        self.move(a.left(), y)
        self.show()
        self.apply_glass()
        if 0 <= self.core.index < self.list.count():
            self.list.setCurrentRow(self.core.index)
            self.list.scrollToItem(self.list.item(self.core.index), QAbstractItemView.PositionAtCenter)
        self.list.setFocus()
        self._anim.start(80)

    def hideEvent(self, e):
        self._hidden_at = time.monotonic()
        self._anim.stop()
        super().hideEvent(e)

    def _tick(self):
        if self.core.is_playing():
            self.phase += 0.55
            self.list.viewport().update()
