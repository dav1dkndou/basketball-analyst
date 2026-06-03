import base64

import cv2
import numpy as np


def decode_base64_image_to_bgr(image_b64_or_data_url: str):
    """Decode base64 image (raw base64 or data URL) into an OpenCV BGR ndarray."""
    if not image_b64_or_data_url or not isinstance(image_b64_or_data_url, str):
        raise ValueError('Empty image')

    if ',' in image_b64_or_data_url:
        _, image_b64_or_data_url = image_b64_or_data_url.split(',', 1)

    try:
        img_bytes = base64.b64decode(image_b64_or_data_url, validate=True)
    except Exception as base64_err:
        try:
            padding = '=' * (-len(image_b64_or_data_url) % 4)
            img_bytes = base64.b64decode(image_b64_or_data_url + padding)
        except Exception:
            raise ValueError(f'Invalid base64 image: {base64_err}')

    if not img_bytes:
        raise ValueError('Empty decoded bytes')

    np_arr = np.frombuffer(img_bytes, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError('Invalid image data')
    return frame


def maybe_resize_frame(frame: np.ndarray, max_width: int | None, max_height: int | None):
    """Optionally downscale a frame to fit max width/height while preserving aspect ratio."""
    if frame is None:
        return frame

    if not max_width and not max_height:
        return frame

    h, w = frame.shape[:2]
    scale_w = (max_width / w) if max_width and w else 1.0
    scale_h = (max_height / h) if max_height and h else 1.0
    scale = min(scale_w, scale_h, 1.0)

    if scale >= 1.0:
        return frame

    new_w = max(1, int(w * scale))
    new_h = max(1, int(h * scale))
    return cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)


def apply_simple_preprocess(frame: np.ndarray):
    """Apply CLAHE + light blur to improve detection robustness in uneven lighting."""
    if frame is None:
        return frame

    processed = frame

    lab = cv2.cvtColor(processed, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_channel)
    lab2 = cv2.merge((l_enhanced, a_channel, b_channel))
    processed = cv2.cvtColor(lab2, cv2.COLOR_LAB2BGR)

    processed = cv2.GaussianBlur(processed, (3, 3), 0)
    return processed


def detect_hoop_auto(frame: np.ndarray):
    """Best-effort heuristic hoop detector using orange/red contour candidates."""
    if frame is None:
        return None

    h, w = frame.shape[:2]
    top_roi = frame[: int(h * 0.7), :]
    hsv = cv2.cvtColor(top_roi, cv2.COLOR_BGR2HSV)

    mask_orange = cv2.inRange(hsv, (5, 70, 70), (25, 255, 255))
    mask_red1 = cv2.inRange(hsv, (0, 70, 70), (10, 255, 255))
    mask_red2 = cv2.inRange(hsv, (170, 70, 70), (180, 255, 255))
    mask = cv2.bitwise_or(mask_orange, cv2.bitwise_or(mask_red1, mask_red2))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    best_box = None
    best_score = -1

    for contour in contours:
        area = cv2.contourArea(contour)
        if area < 80 or area > 7000:
            continue

        x, y, box_w, box_h = cv2.boundingRect(contour)
        if box_w <= 0 or box_h <= 0:
            continue

        aspect = box_w / float(box_h)
        if aspect < 1.1 or aspect > 4.5:
            continue

        y_center = y + box_h / 2.0
        center_bias = 1.0 - min(1.0, abs((x + box_w / 2.0) - (w / 2.0)) / (w / 2.0 + 1e-6))
        upper_bias = 1.0 - min(1.0, y_center / (h * 0.7 + 1e-6))
        score = area * (0.55 + 0.25 * center_bias + 0.20 * upper_bias)

        if score > best_score:
            best_score = score
            best_box = (x, y, x + box_w, y + box_h)

    return best_box
