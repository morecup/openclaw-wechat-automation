#!/usr/bin/env python3
"""Send a text message in WeChat via GUI automation with OCR verification.

Usage:
    python3 wechat_send_text.py --search "群名" --message "消息内容"
    python3 wechat_send_text.py --message "消息内容"  # send to current chat
"""
import argparse, subprocess, time, sys, os

sys.path.insert(0, os.path.dirname(__file__))
from wechat_find_ui import find_wechat_window, screenshot_window, analyze_layout
from wechat_ocr import verify_chat, verify_message_sent

from Xlib import X, display, XK
from Xlib.ext import xtest


def xtest_key(d, keysym):
    """Press and release a key via XTest."""
    keycode = d.keysym_to_keycode(keysym)
    xtest.fake_input(d, X.KeyPress, keycode)
    d.flush()
    time.sleep(0.02)
    xtest.fake_input(d, X.KeyRelease, keycode)
    d.flush()


def xtest_click(d, x, y):
    """Move mouse and click via XTest."""
    xtest.fake_input(d, X.MotionNotify, x=x, y=y)
    d.flush()
    time.sleep(0.3)
    xtest.fake_input(d, X.ButtonPress, detail=1)
    d.flush()
    time.sleep(0.05)
    xtest.fake_input(d, X.ButtonRelease, detail=1)
    d.flush()


def xtest_ctrl_key(d, keysym):
    """Press Ctrl+key via XTest."""
    ctrl = d.keysym_to_keycode(XK.XK_Control_L)
    kc = d.keysym_to_keycode(keysym)
    xtest.fake_input(d, X.KeyPress, ctrl)
    xtest.fake_input(d, X.KeyPress, kc)
    d.flush()
    time.sleep(0.02)
    xtest.fake_input(d, X.KeyRelease, kc)
    xtest.fake_input(d, X.KeyRelease, ctrl)
    d.flush()


def search_chat(d, geo, search_term):
    """Search for a chat using Ctrl+F and clipboard paste (supports Chinese)."""
    # Ctrl+F to open search
    xtest_ctrl_key(d, XK.XK_f)
    time.sleep(1)

    # Paste search term via clipboard (supports CJK)
    proc = subprocess.Popen(['xclip', '-selection', 'clipboard'], stdin=subprocess.PIPE)
    proc.communicate(search_term.encode('utf-8'))
    time.sleep(0.2)
    xtest_ctrl_key(d, XK.XK_v)
    time.sleep(2)

    # Press Enter to select first result
    xtest_key(d, XK.XK_Return)
    time.sleep(2)


def send_text(d, layout, message):
    """Paste text into input area and send."""
    if 'input_area' not in layout:
        print("ERROR: Could not find input area")
        return False

    # Click input area
    xtest_click(d, layout['input_area']['abs_x'], layout['input_area']['abs_y'])
    time.sleep(0.5)

    # Clear existing text: Ctrl+A then Delete
    xtest_ctrl_key(d, XK.XK_a)
    time.sleep(0.1)
    xtest_key(d, XK.XK_Delete)
    time.sleep(0.3)

    # Set clipboard and paste
    proc = subprocess.Popen(['xclip', '-selection', 'clipboard'], stdin=subprocess.PIPE)
    proc.communicate(message.encode('utf-8'))
    time.sleep(0.2)
    xtest_ctrl_key(d, XK.XK_v)
    time.sleep(1)

    # Press Enter to send
    xtest_key(d, XK.XK_Return)
    time.sleep(1)
    return True


def main():
    parser = argparse.ArgumentParser(description='Send text message via WeChat')
    parser.add_argument('--search', help='Search for chat/group name before sending')
    parser.add_argument('--message', required=True, help='Message text to send')
    parser.add_argument('--no-verify', action='store_true', help='Skip OCR verification')
    args = parser.parse_args()

    d = display.Display()
    wid, geo = find_wechat_window()
    if not wid:
        print("ERROR: WeChat window not found")
        sys.exit(1)

    subprocess.run(['xdotool', 'windowactivate', '--sync', wid])
    time.sleep(0.5)

    # Navigate to chat
    if args.search:
        search_chat(d, geo, args.search)

    # Get layout
    img = screenshot_window(wid)
    layout = analyze_layout(img)
    layout['window_id'] = wid
    layout['window_x'] = geo['X']
    layout['window_y'] = geo['Y']
    if 'input_area' in layout:
        layout['input_area']['abs_x'] = geo['X'] + layout['input_area']['click_x']
        layout['input_area']['abs_y'] = geo['Y'] + layout['input_area']['click_y']
    if 'send_button' in layout:
        layout['send_button']['abs_x'] = geo['X'] + layout['send_button']['x']
        layout['send_button']['abs_y'] = geo['Y'] + layout['send_button']['y']

    sidebar_w = layout.get('sidebar_width', 260)

    # Verify chat target (if --search was used)
    if args.search and not args.no_verify:
        match, title = verify_chat(img, args.search, sidebar_w)
        if match:
            print(f"✓ Chat verified: {title}")
        else:
            print(f"✗ Chat mismatch! Expected '{args.search}', got '{title}'")
            print("Aborting to avoid sending to wrong chat.")
            sys.exit(1)

    # Take before screenshot
    before_img = screenshot_window(wid) if not args.no_verify else None

    # Send message
    ok = send_text(d, layout, args.message)
    if not ok:
        sys.exit(1)

    # Verify message was sent
    if not args.no_verify and before_img:
        time.sleep(1)
        after_img = screenshot_window(wid)
        changed, desc = verify_message_sent(before_img, after_img, sidebar_w)
        if changed:
            print(f"✓ Send verified: {desc}")
        else:
            print(f"⚠ Send unverified: {desc}")

    print(f"Message sent: {args.message}")


if __name__ == '__main__':
    main()
