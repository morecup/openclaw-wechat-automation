#!/usr/bin/env python3
"""Find WeChat UI elements by pixel analysis.
Returns JSON with coordinates of: sidebar, input_area, send_button, toolbar.
"""
import json, subprocess, sys, os, tempfile
from PIL import Image

def find_wechat_window():
    """Find WeChat main window ID and geometry."""
    result = subprocess.run(
        ['xdotool', 'search', '--name', '微信'],
        capture_output=True, text=True
    )
    wids = [w for w in result.stdout.strip().split('\n') if w]
    if not wids:
        result = subprocess.run(
            ['xdotool', 'search', '--class', 'wechat'],
            capture_output=True, text=True
        )
        wids = [w for w in result.stdout.strip().split('\n') if w]

    best_wid = None
    best_info = None
    best_area = 0
    for wid in wids:
        geo = subprocess.run(
            ['xdotool', 'getwindowgeometry', '--shell', wid],
            capture_output=True, text=True
        )
        info = {}
        for line in geo.stdout.strip().split('\n'):
            k, v = line.split('=')
            info[k] = int(v)
        area = info.get('WIDTH', 0) * info.get('HEIGHT', 0)
        if area > best_area and info.get('WIDTH', 0) > 300 and info.get('HEIGHT', 0) > 300:
            best_area = area
            best_wid = wid
            best_info = info
    return best_wid, best_info

def screenshot_window(wid):
    """Take screenshot of a window and return PIL Image."""
    tmp = tempfile.mktemp(suffix='.png')
    subprocess.run(['import', '-window', wid, tmp], check=True)
    img = Image.open(tmp)
    os.unlink(tmp)
    return img

def analyze_layout(img):
    """Analyze WeChat window layout by pixel colors."""
    w, h = img.size
    layout = {'width': w, 'height': h}

    # Find sidebar width
    sidebar_x = 260
    mid_y = h // 3
    prev_color = None
    for x in range(50, min(400, w)):
        r, g, b = img.getpixel((x, mid_y))[:3]
        color = (r // 16, g // 16, b // 16)
        if prev_color and color != prev_color and x > 200:
            sidebar_x = x
            break
        prev_color = color
    layout['sidebar_width'] = sidebar_x

    # Find send button FIRST (most reliable anchor)
    # Try green button first (active state, when text is entered)
    green_pixels = []
    for y in range(max(0, h - 150), h):
        for x in range(sidebar_x, w):
            r, g, b = img.getpixel((x, y))[:3]
            if g > 150 and r < 50 and b < 150:
                green_pixels.append((x, y))

    if green_pixels:
        gx = [p[0] for p in green_pixels]
        gy = [p[1] for p in green_pixels]
        layout['send_button'] = {
            'x': (min(gx) + max(gx)) // 2,
            'y': (min(gy) + max(gy)) // 2,
            'x_range': [min(gx), max(gx)],
            'y_range': [min(gy), max(gy)],
            'state': 'active'
        }
    else:
        # Try gray button (inactive state, no text entered)
        # Gray button is a rectangular block ~RGB(224,224,224) in bottom-right,
        # distinct from input background RGB(239,239,239)
        bg = (239, 239, 239)
        gray_btn_pixels = []
        for y in range(max(0, h - 80), h):
            for x in range(max(sidebar_x, w - 350), w - 10):
                r, g, b = img.getpixel((x, y))[:3]
                # Gray button color: ~(220-230, 220-230, 220-230), distinct from bg
                if (218 <= r <= 232 and 218 <= g <= 232 and 218 <= b <= 232
                        and (abs(r - bg[0]) > 8 or abs(g - bg[1]) > 8 or abs(b - bg[2]) > 8)):
                    gray_btn_pixels.append((x, y))

        if len(gray_btn_pixels) > 200:  # need enough pixels to be a button
            gx = [p[0] for p in gray_btn_pixels]
            gy = [p[1] for p in gray_btn_pixels]
            layout['send_button'] = {
                'x': (min(gx) + max(gx)) // 2,
                'y': (min(gy) + max(gy)) // 2,
                'x_range': [min(gx), max(gx)],
                'y_range': [min(gy), max(gy)],
                'state': 'inactive'
            }

    # Find toolbar/input separator by scanning BOTTOM-UP from send button area
    # The separator is a thin line with RGB ~(214,215,214)
    scan_x = sidebar_x + (w - sidebar_x) // 2
    bottom_limit = layout['send_button']['y_range'][0] if 'send_button' in layout else h - 40
    separator_y = None

    # Scan upward from send button to find the separator
    for y in range(bottom_limit, max(h // 2, bottom_limit - 200), -1):
        r, g, b = img.getpixel((scan_x, y))[:3]
        if 210 <= r <= 218 and 210 <= g <= 218 and 210 <= b <= 218:
            separator_y = y
            break

    # If no separator found, look for non-gray content scanning up from bottom
    if not separator_y:
        # Find where toolbar icons start (scan for non-gray pixels from bottom up)
        for y in range(bottom_limit - 10, h // 2, -1):
            non_gray = 0
            for x in range(sidebar_x, sidebar_x + 200):
                r, g, b = img.getpixel((x, y))[:3]
                if abs(r - 239) > 20 or abs(g - 239) > 20 or abs(b - 239) > 20:
                    non_gray += 1
            if non_gray > 10:  # Found toolbar icons
                separator_y = y + 5  # separator is just below the icons
                break

    # Calculate input area based on separator and send button
    if separator_y and 'send_button' in layout:
        layout['separator_y'] = separator_y
        layout['toolbar_y'] = separator_y - 70
        input_top = separator_y + 2
        input_bottom = layout['send_button']['y_range'][1] + 10
        layout['input_area'] = {
            'x': sidebar_x,
            'y': input_top,
            'width': w - sidebar_x - 130,
            'height': input_bottom - input_top,
            'click_x': sidebar_x + (w - sidebar_x) // 3,
            'click_y': (input_top + input_bottom) // 2
        }
    elif 'send_button' in layout:
        # Fallback: input is ~100px above send button
        btn_y = layout['send_button']['y']
        layout['input_area'] = {
            'x': sidebar_x,
            'y': btn_y - 100,
            'width': w - sidebar_x - 130,
            'height': 80,
            'click_x': sidebar_x + (w - sidebar_x) // 3,
            'click_y': btn_y - 60
        }
    else:
        # Last resort: assume standard layout ratios
        input_y = int(h * 0.82)
        layout['input_area'] = {
            'x': sidebar_x,
            'y': input_y,
            'width': w - sidebar_x - 130,
            'height': 80,
            'click_x': sidebar_x + (w - sidebar_x) // 3,
            'click_y': input_y + 40
        }

    return layout

def main():
    wid, geo = find_wechat_window()
    if not wid:
        print(json.dumps({'error': 'WeChat window not found'}))
        sys.exit(1)

    img = screenshot_window(wid)
    layout = analyze_layout(img)
    layout['window_id'] = wid
    layout['window_x'] = geo['X']
    layout['window_y'] = geo['Y']

    # Add absolute coordinates for click targets
    if 'input_area' in layout:
        layout['input_area']['abs_x'] = geo['X'] + layout['input_area']['click_x']
        layout['input_area']['abs_y'] = geo['Y'] + layout['input_area']['click_y']
    if 'send_button' in layout:
        layout['send_button']['abs_x'] = geo['X'] + layout['send_button']['x']
        layout['send_button']['abs_y'] = geo['Y'] + layout['send_button']['y']

    print(json.dumps(layout, indent=2, ensure_ascii=False))

if __name__ == '__main__':
    main()
