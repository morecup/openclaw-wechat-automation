#!/usr/bin/env python3
"""Read chat messages from WeChat via OCR, with scroll support for history.

Usage:
    python3 wechat_read_messages.py --search "群名"
    python3 wechat_read_messages.py --search "群名" --pages 5  # scroll up 5 pages
    python3 wechat_read_messages.py --json  # output as JSON
"""
import argparse, subprocess, time, sys, os, json

sys.path.insert(0, os.path.dirname(__file__))
from wechat_find_ui import find_wechat_window, screenshot_window, analyze_layout
from wechat_send_text import search_chat, xtest_click
from wechat_ocr import preprocess_for_ocr, ocr_text, get_chat_title

from Xlib import X, display, XK
from Xlib.ext import xtest
from PIL import Image


def scroll_up(d, x, y, clicks=5):
    """Scroll up using XTest mouse wheel (Button 4 = scroll up)."""
    # Move mouse to message area first
    xtest.fake_input(d, X.MotionNotify, x=x, y=y)
    d.flush()
    time.sleep(0.2)
    for _ in range(clicks):
        xtest.fake_input(d, X.ButtonPress, detail=4)  # Button 4 = scroll up
        d.flush()
        time.sleep(0.02)
        xtest.fake_input(d, X.ButtonRelease, detail=4)
        d.flush()
        time.sleep(0.05)


def ocr_message_area(img, sidebar_w):
    """OCR the message area of a WeChat screenshot."""
    w, h = img.size
    msg_region = img.crop((sidebar_w + 50, 50, w - 50, h - 160))
    processed = preprocess_for_ocr(msg_region, scale=3, threshold=160)
    text = ocr_text(processed, lang='chi_sim+eng', psm=6)
    # Clean: remove single-char noise lines
    lines = [l.strip() for l in text.split('\n') if len(l.strip()) > 1]
    return '\n'.join(lines)


def read_messages_with_scroll(d, wid, geo, layout, pages=0):
    """Read messages, optionally scrolling up to read history.

    Args:
        d: Xlib display
        wid: WeChat window ID
        geo: window geometry dict
        layout: analyzed layout dict
        pages: number of page-ups to scroll (0 = current view only)

    Returns:
        dict with 'title', 'messages' (deduplicated, chronological)
    """
    img = screenshot_window(wid)
    sidebar_w = layout.get('sidebar_width', 260)
    title = get_chat_title(img, sidebar_w)

    # Calculate scroll position (center of message area)
    scroll_x = geo['X'] + sidebar_w + (geo['WIDTH'] - sidebar_w) // 2
    scroll_y = geo['Y'] + geo['HEIGHT'] // 3

    all_chunks = []

    if pages > 0:
        # Scroll to top first, then read page by page downward
        # Scroll up: each "page" = 15 wheel clicks
        for i in range(pages):
            scroll_up(d, scroll_x, scroll_y, clicks=15)
            time.sleep(0.8)

        # Now read from top, scrolling down page by page
        for i in range(pages + 1):
            time.sleep(0.5)
            img = screenshot_window(wid)
            chunk = ocr_message_area(img, sidebar_w)
            if chunk:
                all_chunks.append(chunk)

            if i < pages:
                # Scroll down: Button 5 = scroll down
                xtest.fake_input(d, X.MotionNotify, x=scroll_x, y=scroll_y)
                d.flush()
                time.sleep(0.2)
                for _ in range(15):
                    xtest.fake_input(d, X.ButtonPress, detail=5)
                    d.flush()
                    time.sleep(0.02)
                    xtest.fake_input(d, X.ButtonRelease, detail=5)
                    d.flush()
                    time.sleep(0.05)
                time.sleep(0.8)
    else:
        # Just read current view
        chunk = ocr_message_area(img, sidebar_w)
        if chunk:
            all_chunks.append(chunk)

    # Deduplicate: remove repeated lines across chunks
    seen = set()
    unique_lines = []
    for chunk in all_chunks:
        for line in chunk.split('\n'):
            line = line.strip()
            if line and line not in seen:
                seen.add(line)
                unique_lines.append(line)

    return {
        'title': title,
        'messages': '\n'.join(unique_lines),
        'pages_read': pages + 1
    }


def main():
    parser = argparse.ArgumentParser(description='Read WeChat chat messages via OCR')
    parser.add_argument('--search', help='Search for chat/group name first')
    parser.add_argument('--pages', type=int, default=0, help='Pages to scroll up (0=current view)')
    parser.add_argument('--json', action='store_true', help='Output as JSON')
    args = parser.parse_args()

    os.environ.setdefault('DISPLAY', ':15')

    d = display.Display()
    wid, geo = find_wechat_window()
    if not wid:
        print("ERROR: WeChat window not found", file=sys.stderr)
        sys.exit(1)

    subprocess.run(['xdotool', 'windowactivate', '--sync', wid])
    time.sleep(0.5)

    if args.search:
        search_chat(d, geo, args.search)
        time.sleep(1)

    img = screenshot_window(wid)
    layout = analyze_layout(img)

    result = read_messages_with_scroll(d, wid, geo, layout, pages=args.pages)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"=== {result['title']} ({result['pages_read']} pages) ===")
        print(result['messages'])

    d.close()
    sys.stdout.flush()
    os._exit(0)


if __name__ == '__main__':
    main()
