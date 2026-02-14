---
name: wechat-automation
description: Automate WeChat Linux desktop client via GUI automation. Install WeChat, send text messages, send images, send files, search chats, and take screenshots — all through pixel-level analysis and XTest kernel-level input simulation. Use when the user wants to operate WeChat on a Linux desktop (send messages, images, files, find groups/contacts, or interact with the WeChat GUI programmatically).
---

# WeChat Linux Automation

Automate the WeChat Linux native client through X11 GUI automation on headless or desktop Linux.

## Prerequisites

Ensure these are installed before using (install via `scripts/setup_deps.sh`):

- **WeChat Linux** (`wechat` RPM/DEB from Tencent)
- **Xvfb or Xvnc** (virtual display if headless)
- **xdotool** (window management)
- **xclip** (clipboard operations)
- **ImageMagick** (`import`/`convert` for screenshots)
- **Python3** with `Pillow` and `python-xlib`

## Core Techniques

### 1. Window Management
```bash
# Find WeChat windows
export DISPLAY=:15  # or your display
xdotool search --class "wechat"
xdotool windowactivate --sync $WINDOW_ID
```

### 2. Input Simulation — XTest vs xdotool

**Critical**: `xdotool key` uses X11 `SendEvent` which Qt apps (like WeChat) can ignore.
Use **XTest fake_input** for reliable keyboard/mouse simulation:

```python
from Xlib import X, display
from Xlib.ext import xtest

d = display.Display()
# Keyboard
xtest.fake_input(d, X.KeyPress, d.keysym_to_keycode(0xff0d))  # Enter
xtest.fake_input(d, X.KeyRelease, d.keysym_to_keycode(0xff0d))
# Mouse
xtest.fake_input(d, X.MotionNotify, x=abs_x, y=abs_y)
xtest.fake_input(d, X.ButtonPress, detail=1)
xtest.fake_input(d, X.ButtonRelease, detail=1)
d.flush()
```

### 3. XDND Drag-and-Drop (File & Image Sending)

Image and file sending both use **XDND v5 protocol** via ctypes X11 bindings (`scripts/xdnd.py`).
This simulates dragging a file from a file manager to WeChat — more reliable than clipboard paste.

```python
from xdnd import xdnd_send
# target_wid = WeChat window ID, drop_x/y = absolute coords of input area
xdnd_send(target_wid, '/path/to/file', drop_x, drop_y)
```

XDND flow: `XdndEnter → XdndPosition → XdndDrop → handle SelectionRequest with file:// URI → Enter to confirm`

### 4. Chinese Text Input

`xdotool type` **cannot** handle CJK characters. Use clipboard paste:
```bash
echo -n "中文消息" | xclip -selection clipboard
xdotool key --clearmodifiers ctrl+v  # or use XTest for ctrl+v
```

### 4. Pixel Analysis for UI Element Location

WeChat is a single Qt window — no child widget inspection. Locate UI elements by color:
```python
from PIL import Image
img = Image.open('screenshot.png')
# Green send button: RGB(8, 195, 99)
# Toolbar separator: RGB(214, 215, 214)
# Input area background: RGB(239, 239, 239)
```

## Workflows

### Install WeChat
Run `scripts/setup_deps.sh` then `scripts/install_wechat.sh`.

### Send Text Message
```bash
python3 scripts/wechat_send_text.py --search "群名或联系人" --message "消息内容"
```

### Send Image (XDND)
```bash
python3 scripts/wechat_send_image.py --search "群名或联系人" --image /path/to/image.png
```

### Send File (XDND)
```bash
python3 scripts/wechat_send_file.py --search "群名或联系人" --file /path/to/file.pdf
# Multiple files:
python3 scripts/wechat_send_file.py --search "群名" --file file1.txt file2.pdf file3.docx
```

Both use **XDND v5 drag-and-drop protocol** — no clipboard dependency, works regardless of focus state.

### Screenshot WeChat
```bash
python3 scripts/wechat_screenshot.py [--window-only] [--output /path/to/output.png]
```

## Window Layout Reference

WeChat Linux 4.x window layout (within window coordinates):

| Region | Y Range | Description |
|--------|---------|-------------|
| Header | 0-5 | Chat name, buttons |
| Messages | 5-485 | Chat message bubbles |
| Toolbar | 490-560 | Emoji, file attach, screenshot icons |
| Separator | 560 | Thin line (214,215,214) |
| Input Area | 562-660 | Text input (gray background 239,239,239) |
| Send Button | 660-700 | Green button right side (8,195,99) |
| Sidebar | x: 0-260 | Chat list on the left |

**Note**: These coordinates vary with window size. Always use `scripts/wechat_find_ui.py` to dynamically locate elements.

## Troubleshooting

- **Garbled text**: Never use `xdotool type` for Chinese — always clipboard paste
- **Click not registering**: Use XTest `fake_input`, not `xdotool click`
- **Dialog won't close**: Qt utility windows can't be raised via X11; use XTest Enter key
- **No display**: Set `DISPLAY` env var to your Xvfb/Xvnc display number
