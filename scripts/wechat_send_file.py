#!/usr/bin/env python3
"""Send a file in WeChat via XDND drag-and-drop with OCR verification.

Usage:
    python3 wechat_send_file.py --search "群名" --file /path/to/file.pdf
    python3 wechat_send_file.py --file /path/to/file.txt  # send to current chat
    python3 wechat_send_file.py --file a.txt b.pdf  # send multiple files
"""
import argparse, subprocess, time, sys, os

sys.path.insert(0, os.path.dirname(__file__))
from wechat_find_ui import find_wechat_window, screenshot_window, analyze_layout
from wechat_send_text import search_chat, xtest_key
from wechat_ocr import verify_chat, verify_message_sent
from xdnd import xdnd_send

from Xlib import X, display, XK
from Xlib.ext import xtest


def send_file(d, geo, layout, file_path):
    """Send a file via XDND to WeChat, then press Enter to confirm."""
    abs_path = os.path.abspath(file_path)
    if not os.path.exists(abs_path):
        print(f"ERROR: File not found: {abs_path}")
        return False

    if 'input_area' in layout:
        drop_x = layout['input_area']['abs_x']
        drop_y = layout['input_area']['abs_y']
    else:
        drop_x = geo['X'] + geo['WIDTH'] // 2
        drop_y = geo['Y'] + int(geo['HEIGHT'] * 0.85)

    target_wid = int(layout.get('window_id', 0))

    print(f"Sending file via XDND: {abs_path}")
    ok = xdnd_send(target_wid, abs_path, drop_x, drop_y)
    if not ok:
        print("ERROR: XDND handshake failed")
        return False

    time.sleep(2)
    xtest_key(d, XK.XK_Return)
    time.sleep(2)

    print(f"File sent: {abs_path}")
    return True


def main():
    parser = argparse.ArgumentParser(description='Send file via WeChat (XDND)')
    parser.add_argument('--search', help='Search for chat/group name before sending')
    parser.add_argument('--file', required=True, nargs='+', help='Path to file(s) to send')
    parser.add_argument('--no-verify', action='store_true', help='Skip OCR verification')
    args = parser.parse_args()

    d = display.Display()
    wid, geo = find_wechat_window()
    if not wid:
        print("ERROR: WeChat window not found")
        sys.exit(1)

    subprocess.run(['xdotool', 'windowactivate', '--sync', wid])
    time.sleep(0.5)

    if args.search:
        search_chat(d, geo, args.search)

    img = screenshot_window(wid)
    layout = analyze_layout(img)
    layout['window_id'] = wid
    layout['window_x'] = geo['X']
    layout['window_y'] = geo['Y']
    if 'input_area' in layout:
        layout['input_area']['abs_x'] = geo['X'] + layout['input_area']['click_x']
        layout['input_area']['abs_y'] = geo['Y'] + layout['input_area']['click_y']

    sidebar_w = layout.get('sidebar_width', 260)

    # Verify chat target
    if args.search and not args.no_verify:
        match, title = verify_chat(img, args.search, sidebar_w)
        if match:
            print(f"✓ Chat verified: {title}")
        else:
            print(f"✗ Chat mismatch! Expected '{args.search}', got '{title}'")
            sys.exit(1)

    success = 0
    for fp in args.file:
        before_img = screenshot_window(wid) if not args.no_verify else None

        if send_file(d, geo, layout, fp):
            success += 1
            if not args.no_verify and before_img:
                time.sleep(1)
                after_img = screenshot_window(wid)
                changed, desc = verify_message_sent(before_img, after_img, sidebar_w)
                if changed:
                    print(f"✓ Send verified: {desc}")
                else:
                    print(f"⚠ Send unverified: {desc}")
        time.sleep(1)

    if len(args.file) > 1:
        print(f"Sent {success}/{len(args.file)} files")

    sys.exit(0 if success == len(args.file) else 1)


if __name__ == '__main__':
    main()
