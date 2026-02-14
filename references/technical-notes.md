# WeChat Linux Automation — Technical Reference

## Key Lessons Learned

### 1. Qt Window Event Handling

WeChat Linux is a Qt5/Qt6 application. Qt processes events through its own event loop, NOT standard X11 event dispatching.

**Impact:**
- `XSendEvent` (used by `xdotool key/click`) sets the `send_event` flag → Qt ignores these
- `XTest fake_input` generates events through the X server's input pipeline → Qt treats them as real hardware input
- Qt utility/popup windows (like image paste dialog) can't be raised or focused via standard EWMH (`_NET_ACTIVE_WINDOW`)

### 2. Chinese Text Input

X11 keyboard input uses keysym mapping, which doesn't support CJK characters natively. Solutions:

| Method | Works for CJK? | Notes |
|--------|----------------|-------|
| `xdotool type` | ❌ Garbled | Uses XStringToKeysym, fails on CJK |
| `xclip` + Ctrl+V | ✅ | Set clipboard, then paste via keyboard |
| `xsel` + middle-click | ✅ | PRIMARY selection paste |
| Input method (fcitx/ibus) | ✅ | Requires IM framework setup |

**Recommended**: Clipboard paste via `xclip -selection clipboard` + Ctrl+V (XTest)

### 3. Window Geometry

WeChat on Xvnc/xrdp uses the virtual display geometry. The window position is in **absolute screen coordinates**.

```
Absolute click position = Window position (X,Y) + Element offset within window
```

Always use `xdotool getwindowgeometry --shell $WID` to get current position before clicking.

### 4. Image Send Flow

```
1. Copy image to clipboard:
   xclip -selection clipboard -t image/png -i /path/to/image.png

2. Focus input area and Ctrl+V:
   → WeChat shows image preview dialog (Qt utility window)

3. Press Enter via XTest:
   xtest.fake_input(d, X.KeyPress, return_keycode)
   → Dialog accepts and sends image

4. Dialog window ID may persist (Qt reuses window objects)
   → Don't rely on window count to verify send
```

### 5. Color Signatures

| Element | RGB | Notes |
|---------|-----|-------|
| Send button | (8, 195, 99) | WeChat signature green |
| Background | (239, 239, 239) | Input area, chat bg |
| Separator | (214, 215, 214) | Between toolbar and input |
| Header bar | (206, 207, 206) | Top of window, bottom border |
| Message bubble | (255, 255, 255) | White bubbles for messages |

### 6. Reliability Tips

- **Always use XTest** for keyboard/mouse — never `xdotool` for Qt apps
- **Add delays** between actions (0.3-1s) — Qt event loop needs time
- **Double-tap Enter** when confirming dialogs — first tap may not register
- **Verify via pixel analysis** — screenshot and check for changes before/after
- **Search by name** to find chats — more reliable than clicking sidebar positions
