# GlassPlayer

**English** | [简体中文](README.zh-CN.md)

A minimalist, frosted-glass music player that sits in the bottom-left corner of your desktop (Windows, built with PySide6). The background is almost transparent, with just a soft, fading shadow, and playback progress is drawn as a ring around the play button.

## Features

- Ring-style play button with progress; click the ring to seek
- Play in order / Repeat all / Repeat one / Shuffle
- Expandable playlist; double-click or press Enter to play a track
- Mouse wheel volume control and keyboard media key support
- Tray icon, start with Windows, position lock
- Drag to move; drag an edge or corner to resize the window
- Interface language switchable between English and Chinese (Settings → Language), applied instantly
- Text color, icon color, theme color, shadow depth and font size are all customizable, with changes applied instantly

Supported formats: mp3 / flac / wav / m4a / ogg / aac / opus.

## Quick start

Requires Python 3.10 or newer (tick **Add python.exe to PATH** during installation).

**Run directly** (no packaging): double-click `run.bat`.

**Build an exe** (only needed once):

1. Double-click `build.bat`. It installs the dependencies and packages the app automatically. An internet connection is required and it takes a few minutes.
2. The finished program is at `dist\GlassPlayer.exe`, and can be moved anywhere.

Or install the dependencies manually:

```bash
pip install -r requirements.txt
python main.py
```

## First run

1. The player appears in the bottom-left corner of the screen.
2. By default it reads your Music folder (`C:\Users\<your user name>\Music`). If your music is elsewhere: right-click the player → **Choose music folder…**.
3. Right-click the player → tick **Start with Windows**.

## Controls

| Action | What it does |
| --- | --- |
| Round center button | Play / Pause; the outer ring shows progress, click it to seek |
| Left / right arrows | Previous / Next (after 3 seconds of playback, "Previous" first returns to the start of the current track) |
| Leftmost button | Play in order → Repeat all → Repeat one → Shuffle |
| Rightmost button | Open the playlist; double-click or press Enter to switch tracks, click outside to close it |
| Mouse wheel | Adjust volume while hovering over the player |
| Drag empty space | Move the player (can be locked in Settings) |
| Drag an edge / corner | Resize the window; right-click → **Restore default size** to reset it |
| Keyboard media keys | Play / Pause, Previous, Next |
| Tray icon | Left-click to play / pause, right-click for the menu |

The window can be resized from 300×136 to 900×260. Size and position are saved automatically. With **Lock position and size** on, both dragging and resizing are disabled.

Right-click menu: Play / Pause, Previous, Next, Choose music folder…, Rescan music, Settings…, Lock position and size, Start with Windows, Reset position, Restore default size, Quit.

## Settings

Right-click → **Settings…**: language (English / 中文), text color, button icon color, theme color (default `#675e55`), background shadow depth (set to 0 for an almost fully transparent look), font size, music folder, start with Windows, media keys, and lock position and size.

Changes take effect immediately and are saved automatically to `%APPDATA%\GlassPlayer\config.json`.

## Fonts (optional)

For the intended look, install these two free fonts (available from Google Fonts):

- Cormorant Garamond (Latin titles)
- Noto Serif SC (Chinese text)

The player works without them and falls back to Georgia / Microsoft YaHei.

## FAQ

- **Text is hard to read on a bright wallpaper**: increase "Background shadow depth" in Settings.
- **Media keys do nothing**: another player may be using them. Close it and restart GlassPlayer.
- **Some songs won't play**: the player skips them automatically.
- **Antivirus flags the exe**: apps packaged with PyInstaller are occasionally false-flagged; add it to your trusted list.
- **The build fails**: check the error message in the `build.bat` window.
