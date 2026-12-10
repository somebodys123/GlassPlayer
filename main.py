# -*- coding: utf-8 -*-
"""GlassPlayer —— 桌面左下角的毛玻璃音乐播放器（入口）"""
import os
import sys

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QAction, QColor, QGuiApplication, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QSystemTrayIcon

import winsys
from config import Config
from i18n import on_change, set_language, tr
from player import PlayerCore, artist_name, artist_name
from settings_dialog import SettingsDialog
from widgets import PlaylistPanel, PlayerWidget, draw_icon, mix


def resource(name: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def make_icon(theme: str) -> QIcon:
    path = resource("icon.ico")
    if os.path.exists(path):
        return QIcon(path)
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(28, 25, 23))
    p.setPen(QPen(QColor(mix(theme, "#ffffff", 0.62)), 4))
    p.drawEllipse(QRectF(4, 4, 56, 56))
    draw_icon(p, "play", "#ffffff", QRectF(18, 18, 28, 28))
    p.end()
    return QIcon(pm)


class App:
    def __init__(self, qapp: QApplication):
        self.qapp = qapp
        self.cfg = Config()
        set_language(self.cfg.get("language"))      # 必须在创建界面之前
        # exe 被移动过时，重新写入自启路径
        if self.cfg.get("autostart"):
            winsys.set_autostart(True)

        self.core = PlayerCore(self.cfg)
        self.widget = PlayerWidget(self.cfg, self.core)
        self.panel = PlaylistPanel(self.cfg, self.core, self.widget)
        self.settings = SettingsDialog(self.cfg)
        self.widget.list_btn.clicked.connect(self.panel.toggle)
        self.settings.changed.connect(self.on_setting)

        icon = make_icon(self.cfg.get("theme_color"))
        qapp.setWindowIcon(icon)
        self.menu = self.build_menu()
        self.widget.context_menu = self.menu
        self.tray = QSystemTrayIcon(icon)
        self.tray.setToolTip("GlassPlayer")
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.on_tray)
        self.tray.show()

        self.core.trackChanged.connect(self.update_tooltip)
        self.core.playingChanged.connect(lambda on: self.act_play.setText(tr("pause" if on else "play")))
        on_change(self.retranslate)

        self.widget.place()
        self.widget.show()
        self.widget.apply_glass()
        self.widget.set_media_keys(bool(self.cfg.get("media_keys")))
        self.core.scan(self.cfg.get("music_dir"))
        qapp.aboutToQuit.connect(self.on_quit)

    # ---------- 菜单 ----------
    def build_menu(self) -> QMenu:
        m = QMenu()
        m.setStyleSheet("""
            QMenu { background: #26221f; color: #E8E4DF; border: 1px solid rgba(255,255,255,40);
                    border-radius: 8px; padding: 6px; }
            QMenu::item { padding: 7px 22px 7px 14px; border-radius: 6px; }
            QMenu::item:selected { background: #675e55; }
            QMenu::separator { height: 1px; background: rgba(255,255,255,30); margin: 5px 8px; }
            QMenu::indicator { width: 14px; height: 14px; margin-left: 4px; }
        """)
        self._tr_actions = []           # (动作, 翻译键)，切换语言时统一刷新

        def add(key, checkable=False, triggered=None):
            a = QAction(tr(key), m, checkable=checkable)
            if triggered is not None:
                a.triggered.connect(triggered)
            m.addAction(a)
            self._tr_actions.append((a, key))
            return a

        self.act_play = QAction(tr("pause" if self.core.is_playing() else "play"), m,
                                triggered=self.core.toggle)
        m.addAction(self.act_play)
        add("prev", triggered=self.core.prev)
        add("next", triggered=lambda: self.core.next(auto=False))
        m.addSeparator()
        add("choose_folder_menu", triggered=self.choose_folder)
        add("rescan", triggered=lambda: self.core.scan(self.cfg.get("music_dir")))
        add("settings_menu", triggered=self.settings.open)
        m.addSeparator()
        self.act_lock = add("lock", checkable=True)
        self.act_lock.setChecked(bool(self.cfg.get("locked")))
        self.act_lock.toggled.connect(lambda v: self.menu_set("locked", v))
        self.act_auto = add("autostart", checkable=True)
        self.act_auto.setChecked(bool(self.cfg.get("autostart")))
        self.act_auto.toggled.connect(lambda v: self.menu_set("autostart", v))
        add("reset_pos", triggered=lambda: self.widget.place(reset=True))
        add("reset_size", triggered=self.widget.reset_size)
        m.addSeparator()
        add("quit", triggered=self.qapp.quit)
        return m

    def retranslate(self):
        """界面语言切换后刷新菜单和托盘提示"""
        for a, key in self._tr_actions:
            a.setText(tr(key))
        self.act_play.setText(tr("pause" if self.core.is_playing() else "play"))
        self.update_tooltip()

    def menu_set(self, key, value):
        self.cfg.set(key, value)
        self.on_setting(key, value)
        self.settings.sync()

    def choose_folder(self):
        d = QFileDialog.getExistingDirectory(None, tr("dlg_folder"), self.cfg.get("music_dir"))
        if d:
            self.cfg.set("music_dir", d)
            self.on_setting("music_dir", d)
            self.settings.sync()

    def on_tray(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.core.toggle()

    def update_tooltip(self, *_):
        t = self.core.current()
        self.tray.setToolTip(f'GlassPlayer\n{t["title"]} - {artist_name(t)}' if t else "GlassPlayer")

    # ---------- 设置生效 ----------
    def on_setting(self, key, value):
        if key == "language":
            set_language(value)     # 各窗口已通过 on_change 注册，会自动刷新文字
        elif key in ("text_color", "icon_color", "theme_color", "font_scale", "bg_opacity"):
            self.widget.apply_style()
            self.panel.apply_style()
            self.settings.apply_style()
        elif key == "music_dir":
            self.core.scan(value)
        elif key == "autostart":
            if not winsys.set_autostart(bool(value)) and value:
                self.cfg.set("autostart", False)
            self.act_auto.blockSignals(True)
            self.act_auto.setChecked(bool(self.cfg.get("autostart")))
            self.act_auto.blockSignals(False)
        elif key == "media_keys":
            self.widget.set_media_keys(bool(value))
        elif key == "locked":
            self.act_lock.blockSignals(True)
            self.act_lock.setChecked(bool(value))
            self.act_lock.blockSignals(False)

    def on_quit(self):
        self.core.save_state()
        winsys.unregister_media_keys(int(self.widget.winId()))
        self.tray.hide()


def main():
    if not winsys.acquire_single_instance():
        return
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    qapp = QApplication(sys.argv)
    qapp.setApplicationName("GlassPlayer")
    qapp.setQuitOnLastWindowClosed(False)
    app = App(qapp)  # noqa: F841  保持引用
    sys.exit(qapp.exec())


if __name__ == "__main__":
    main()
