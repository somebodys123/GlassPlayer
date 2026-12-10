# -*- coding: utf-8 -*-
"""播放核心：扫描曲库、播放控制、播放模式"""
import random
from pathlib import Path

from PySide6.QtCore import QObject, QThread, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from i18n import tr

AUDIO_EXT = {".mp3", ".flac", ".wav", ".m4a", ".ogg", ".aac", ".wma", ".opus"}


def mode_name(i: int) -> str:
    return tr(f"mode_{i}")


def artist_name(track: dict) -> str:
    """歌手名；标签里没有时按当前语言显示"未知艺术家" """
    return track.get("artist") or tr("unknown_artist")


def read_meta(path: Path) -> dict:
    title, artist, length = path.stem, "", 0.0
    try:
        import mutagen
        f = mutagen.File(str(path), easy=True)
        if f is not None:
            if f.tags:
                title = (f.tags.get("title") or [title])[0] or title
                artist = (f.tags.get("artist") or [artist])[0] or artist
            if getattr(f, "info", None) is not None:
                length = float(getattr(f.info, "length", 0) or 0)
    except Exception:
        pass
    return {"path": str(path), "title": str(title), "artist": str(artist), "duration": length}


class ScanThread(QThread):
    """后台扫描音乐文件夹（含子文件夹），避免卡住界面"""
    done = Signal(list)

    def __init__(self, folder: str, parent=None):
        super().__init__(parent)
        self.folder = folder

    def run(self):
        root = Path(self.folder)
        files = []
        if root.is_dir():
            try:
                files = sorted((p for p in root.rglob("*") if p.suffix.lower() in AUDIO_EXT),
                               key=lambda p: str(p).lower())
            except OSError:
                files = []
        self.done.emit([read_meta(p) for p in files])


def fmt_time(seconds: float) -> str:
    s = int(seconds or 0)
    return f"{s // 60}:{s % 60:02d}"


class PlayerCore(QObject):
    trackChanged = Signal(int)
    playingChanged = Signal(bool)
    progressChanged = Signal(float)     # 0.0 ~ 1.0
    tracksChanged = Signal()
    modeChanged = Signal(int)

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.tracks = []
        self.index = -1
        self.mode = int(cfg.get("mode")) % 4
        self.history = []
        self._pending_pos = 0
        self._errors = 0
        self._scan = None

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.audio.setVolume(max(0, min(100, int(cfg.get("volume")))) / 100)

        self.player.positionChanged.connect(self._on_position)
        self.player.mediaStatusChanged.connect(self._on_status)
        self.player.playbackStateChanged.connect(
            lambda s: self.playingChanged.emit(s == QMediaPlayer.PlaybackState.PlayingState))
        self.player.errorOccurred.connect(self._on_error)

        # 定时保存播放进度
        self._save_timer = QTimer(self)
        self._save_timer.timeout.connect(self.save_state)
        self._save_timer.start(5000)

    # ---------- 曲库 ----------
    def scan(self, folder: str):
        if self._scan is not None and self._scan.isRunning():
            return
        self._scan = ScanThread(folder, self)
        self._scan.done.connect(self._on_scanned)
        self._scan.start()

    def _on_scanned(self, tracks):
        was_path = self.current()["path"] if self.current() else self.cfg.get("last_track")
        self.tracks = tracks
        self.history.clear()
        self.tracksChanged.emit()
        if not tracks:
            self.index = -1
            self.player.stop()
            self.trackChanged.emit(-1)
            return
        idx = next((i for i, t in enumerate(tracks) if t["path"] == was_path), -1)
        if idx >= 0 and self.index == -1:
            self.load(idx, autoplay=False, pos_ms=int(self.cfg.get("last_pos_ms") or 0))
        elif idx >= 0:
            self.index = idx
            self.trackChanged.emit(idx)
        else:
            self.load(0, autoplay=False)

    def current(self):
        if 0 <= self.index < len(self.tracks):
            return self.tracks[self.index]
        return None

    # ---------- 控制 ----------
    def load(self, i: int, autoplay=True, pos_ms=0):
        if not (0 <= i < len(self.tracks)):
            return
        self.index = i
        self._pending_pos = pos_ms
        self.player.setSource(QUrl.fromLocalFile(self.tracks[i]["path"]))
        if autoplay:
            self.player.play()
        self.trackChanged.emit(i)
        self.progressChanged.emit(0.0)

    def is_playing(self) -> bool:
        return self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    def toggle(self):
        if not self.tracks:
            return
        if self.index < 0:
            self.load(0)
        elif self.is_playing():
            self.player.pause()
        else:
            self.player.play()

    def next(self, auto=False):
        n = len(self.tracks)
        if not n:
            return
        if auto and self.mode == 2:                    # 单曲循环
            self.player.setPosition(0)
            self.player.play()
            return
        if self.mode == 3 and n > 1:                    # 随机
            self.history.append(self.index)
            self.history = self.history[-200:]
            i = random.choice([k for k in range(n) if k != self.index])
        else:
            i = self.index + 1
            if i >= n:
                if auto and self.mode == 0:             # 顺序播放到末尾就停
                    self.load(0, autoplay=False)
                    return
                i = 0
        self.load(i)

    def prev(self):
        n = len(self.tracks)
        if not n:
            return
        if self.player.position() > 3000:
            self.player.setPosition(0)
            return
        if self.mode == 3 and self.history:
            i = self.history.pop()
        else:
            i = (self.index - 1) % n
        self.load(i)

    def play_index(self, i: int):
        if self.mode == 3 and self.index >= 0:
            self.history.append(self.index)
        self.load(i)

    def cycle_mode(self):
        self.mode = (self.mode + 1) % 4
        self.cfg.set("mode", self.mode)
        self.modeChanged.emit(self.mode)

    def seek_fraction(self, f: float):
        d = self.player.duration()
        if d > 0:
            self.player.setPosition(int(max(0.0, min(1.0, f)) * d))

    def volume(self) -> int:
        return round(self.audio.volume() * 100)

    def set_volume(self, v: int):
        v = max(0, min(100, int(v)))
        self.audio.setVolume(v / 100)
        self.cfg.set("volume", v)

    # ---------- 回调 ----------
    def _on_position(self, pos):
        d = self.player.duration()
        self.progressChanged.emit(pos / d if d > 0 else 0.0)

    def _on_status(self, status):
        S = QMediaPlayer.MediaStatus
        if status in (S.LoadedMedia, S.BufferedMedia) and self._pending_pos:
            self.player.setPosition(self._pending_pos)
            self._pending_pos = 0
        if status in (S.LoadedMedia, S.BufferedMedia):
            self._errors = 0
        if status == S.EndOfMedia:
            self.next(auto=True)

    def _on_error(self, *_):
        # 文件无法播放时跳到下一首，全部失败就停下
        self._errors += 1
        if self._errors < len(self.tracks):
            QTimer.singleShot(300, lambda: self.next(auto=False))

    def save_state(self):
        cur = self.current()
        if cur:
            self.cfg.data["last_track"] = cur["path"]
            self.cfg.data["last_pos_ms"] = int(self.player.position())
            self.cfg.save()
