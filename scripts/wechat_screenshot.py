#!/usr/bin/env python3
"""Take screenshots of WeChat window.

Usage:
    python3 wechat_screenshot.py                              # full window 2x
    python3 wechat_screenshot.py --output /tmp/shot.png       # custom path
    python3 wechat_screenshot.py --desktop                    # full desktop
    python3 wechat_screenshot.py --scale 3                    # 3x zoom
"""
import argparse, subprocess, sys, os, tempfile

sys.path.insert(0, os.path.dirname(__file__))
from wechat_find_ui import find_wechat_window


def main():
    parser = argparse.ArgumentParser(description='Screenshot WeChat')
    parser.add_argument('--output', '-o', default='/tmp/wechat_screenshot.png')
    parser.add_argument('--desktop', action='store_true', help='Full desktop screenshot')
    parser.add_argument('--scale', type=int, default=2, help='Zoom scale (default 2x)')
    args = parser.parse_args()

    if args.desktop:
        subprocess.run(['import', '-window', 'root', args.output], check=True)
    else:
        wid, geo = find_wechat_window()
        if not wid:
            print("ERROR: WeChat window not found")
            sys.exit(1)

        tmp = tempfile.mktemp(suffix='.png')
        subprocess.run(['import', '-window', wid, tmp], check=True)

        if args.scale != 1:
            subprocess.run([
                'convert', tmp, '-resize', f'{args.scale * 100}%', args.output
            ], check=True)
            os.unlink(tmp)
        else:
            os.rename(tmp, args.output)

    print(f"Screenshot saved: {args.output}")
    print(f"Size: {os.path.getsize(args.output)} bytes")


if __name__ == '__main__':
    main()
