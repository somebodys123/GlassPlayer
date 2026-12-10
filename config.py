# -*- coding: utf-8 -*-
"""配置读写：保存在 %APPDATA%\\GlassPlayer\\config.json"""
import json
import os
from pathlib import Path

APP_NAME = "GlassPlayer"

DEFAULTS = {
    "music_dir": str(Path.home() / "Music"),
    "text_color": "#E8E4DF",     # 文字颜色
    "theme_color": "#675e55",    # 主题色（壁纸色调）
    "icon_color": "#F3E6D6",     # 功能按钮图标颜色
    "bg_opacity": 30,            # 播放器背景阴影深浅 %
    "font_scale": 100,           # 字体缩放 %
    "autostart": False,
    "media_keys": True,          # 接管键盘媒体键
    "locked": False,             # 锁定位置
    "pos": None,                 # [x, y]，None 表示默认左下角
    "size": None,                # [w, h]，None 表示默认大小
    "language": "en",            # 界面语言："en" 英文 / "zh" 简体中文
    "volume": 70,
    "mode": 0,                   # 0 顺序 1 列表循环 2 单曲循环 3 随机
    "last_track": None,
    "last_pos_ms": 0,
}


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    d = Path(base) / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


class Config:
    def __init__(self):
        self.path = config_dir() / "config.json"
        self.data = dict(DEFAULTS)
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                self.data.update({k: v for k, v in saved.items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value, save=True):
        self.data[key] = value
        if save:
            self.save()

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except OSError:
            pass
