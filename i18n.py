# -*- coding: utf-8 -*-
"""Tiny UI translation layer: English / Simplified Chinese, switchable at runtime."""

LANGS = {"en": "English", "zh": "中文"}

# key: (English, 简体中文)
_STRINGS = {
    # menu / transport
    "play": ("Play", "播放"),
    "pause": ("Pause", "暂停"),
    "prev": ("Previous", "上一首"),
    "next": ("Next", "下一首"),
    "choose_folder_menu": ("Choose music folder…", "选择音乐文件夹…"),
    "rescan": ("Rescan music", "重新扫描音乐"),
    "settings_menu": ("Settings…", "设置…"),
    "lock": ("Lock position and size", "锁定位置和大小"),
    "autostart": ("Start with Windows", "开机自启"),
    "reset_pos": ("Reset position", "回到左下角"),
    "reset_size": ("Restore default size", "恢复默认大小"),
    "quit": ("Quit", "退出"),
    # dialogs
    "dlg_folder": ("Choose Music Folder", "选择音乐文件夹"),
    "dlg_color": ("Choose Color", "选择颜色"),
    # playback modes
    "mode_0": ("Play in order", "顺序播放"),
    "mode_1": ("Repeat all", "列表循环"),
    "mode_2": ("Repeat one", "单曲循环"),
    "mode_3": ("Shuffle", "随机播放"),
    # player widget
    "unknown_artist": ("Unknown artist", "未知艺术家"),
    "tip_ring": ("Play / Pause (click the ring to seek)", "播放 / 暂停（点击圆环可跳转）"),
    "playlist": ("Playlist", "播放列表"),
    "tracks_one": ("{n} track", "{n} 首"),
    "tracks_many": ("{n} tracks", "{n} 首"),
    "volume": ("Volume {v}%", "音量 {v}%"),
    "no_music": ("No music found", "未找到音乐"),
    "no_music_hint": ("Right-click → Choose music folder", "右键 → 选择音乐文件夹"),
    "empty_list": ("No music in this folder yet\nRight-click the player → Choose music folder",
                   "文件夹里还没有音乐\n右键播放器 → 选择音乐文件夹"),
    # settings window
    "settings_window": ("GlassPlayer Settings", "GlassPlayer 设置"),
    "language": ("Language", "语言"),
    "text_color": ("Text color", "文字颜色"),
    "icon_color": ("Button icon color", "按钮图标颜色"),
    "theme_color": ("Theme color", "主题色"),
    "bg_depth": ("Background shadow depth", "播放器背景阴影深浅"),
    "font_size": ("Font size", "字体大小"),
    "music_folder": ("Music folder", "音乐文件夹"),
    "browse": ("Browse", "浏览"),
    "media_keys": ("Media keys (play, prev, next)", "接管键盘媒体键（播放/暂停、上一首、下一首）"),
    "hex_color": ("Hex color", "十六进制颜色"),
    "custom": ("Custom", "自定义"),
    "default": ("Default", "默认"),
    "close": ("Close", "关闭"),
}

_cur = "en"
_listeners = []


def language() -> str:
    return _cur


def set_language(code: str):
    """Switch language and notify every registered listener."""
    global _cur
    if code not in LANGS:
        code = "en"
    if code == _cur:
        return
    _cur = code
    for cb in list(_listeners):
        cb()


def on_change(cb):
    """Register a no-argument callback that re-applies translated text."""
    _listeners.append(cb)


def tr(key: str, **kw) -> str:
    en, zh = _STRINGS[key]
    s = zh if _cur == "zh" else en
    return s.format(**kw) if kw else s
