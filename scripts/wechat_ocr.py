#!/usr/bin/env python3
"""OCR verification for WeChat GUI automation.

Uses tesseract to read chat titles and message content for verification.
Requires: tesseract, tesseract-langpack-chi_sim, tesseract-langpack-eng
"""
import subprocess, tempfile, os
from PIL import Image, ImageOps


def ocr_text(img, lang='chi_sim+eng', psm=7):
    """Run tesseract OCR on a PIL Image, return recognized text."""
    tmp = tempfile.mktemp(suffix='.png')
    img.save(tmp)
    try:
        result = subprocess.run(
            ['tesseract', tmp, 'stdout', '-l', lang, '--psm', str(psm)],
            capture_output=True, text=True, timeout=10
        )
        return result.stdout.strip()
    except Exception as e:
        return ''
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def preprocess_for_ocr(img, scale=5, threshold=100):
    """Scale up, grayscale, binarize for better OCR accuracy."""
    img = img.resize((img.width * scale, img.height * scale), Image.LANCZOS)
    img = img.convert('L')
    img = img.point(lambda x: 0 if x < threshold else 255)
    return img


def get_chat_title(screenshot, sidebar_width=260):
    """OCR the chat title from a WeChat window screenshot.

    Args:
        screenshot: PIL Image of the WeChat window
        sidebar_width: width of the left sidebar in pixels

    Returns:
        Recognized title text (str)
    """
    w, h = screenshot.size
    # Title is at top of right panel, ~50px height
    crop = screenshot.crop((sidebar_width + 5, 0, min(sidebar_width + 450, w), 50))
    processed = preprocess_for_ocr(crop, scale=5, threshold=100)
    return ocr_text(processed, psm=7)


def get_last_messages(screenshot, sidebar_width=260, n_lines=3):
    """OCR the last few message lines from a WeChat window screenshot.

    Args:
        screenshot: PIL Image of the WeChat window
        sidebar_width: width of the left sidebar
        n_lines: approximate number of lines to read

    Returns:
        Recognized message text (str)
    """
    w, h = screenshot.size
    # Messages are above the toolbar area (~160px from bottom)
    line_height = 25
    crop_height = line_height * n_lines + 20
    crop = screenshot.crop((sidebar_width + 40, h - 160 - crop_height, w - 20, h - 160))
    processed = preprocess_for_ocr(crop, scale=3, threshold=180)
    return ocr_text(processed, lang='chi_sim+eng', psm=6)


def verify_chat(screenshot, expected_name, sidebar_width=260):
    """Verify we're in the expected chat by OCR-ing the title.

    Args:
        screenshot: PIL Image of WeChat window
        expected_name: expected chat/group name (or substring)
        sidebar_width: sidebar width

    Returns:
        (bool, str) - (match, recognized_title)
    """
    title = get_chat_title(screenshot, sidebar_width)
    # Case-insensitive substring match
    match = expected_name.lower() in title.lower()
    return match, title


def verify_message_sent(before_screenshot, after_screenshot, sidebar_width=260):
    """Verify a message was sent by comparing before/after screenshots.

    Checks if the message area changed (new content appeared).

    Args:
        before_screenshot: PIL Image before sending
        after_screenshot: PIL Image after sending
        sidebar_width: sidebar width

    Returns:
        (bool, str) - (changed, description)
    """
    w1, h1 = before_screenshot.size
    w2, h2 = after_screenshot.size

    # Crop message area (right panel, above input)
    def get_msg_region(img):
        w, h = img.size
        return img.crop((sidebar_width, 50, w, h - 160))

    region1 = get_msg_region(before_screenshot)
    region2 = get_msg_region(after_screenshot)

    # Compare pixel differences
    if region1.size != region2.size:
        return True, "Window size changed"

    diff_pixels = 0
    total_pixels = region1.width * region1.height
    sample_step = max(1, total_pixels // 10000)  # Sample ~10000 pixels for speed

    for i in range(0, total_pixels, sample_step):
        x = i % region1.width
        y = i // region1.width
        if y >= region1.height:
            break
        p1 = region1.getpixel((x, y))[:3]
        p2 = region2.getpixel((x, y))[:3]
        if abs(p1[0] - p2[0]) + abs(p1[1] - p2[1]) + abs(p1[2] - p2[2]) > 30:
            diff_pixels += 1

    sampled = total_pixels // sample_step
    diff_ratio = diff_pixels / max(sampled, 1)

    if diff_ratio > 0.01:  # >1% pixels changed
        return True, f"Message area changed ({diff_ratio:.1%} pixels different)"
    else:
        return False, f"No significant change detected ({diff_ratio:.1%})"
