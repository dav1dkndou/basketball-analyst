from utils.parsing import safe_float


def parse_manual_hoop_roi(form_data, frame_w: int, frame_h: int):
    """Parse manual hoop ROI from form data. Supports values in 0-1 or 0-100 scale."""
    x = safe_float(form_data.get('hoop_x'))
    y = safe_float(form_data.get('hoop_y'))
    w = safe_float(form_data.get('hoop_w'))
    h = safe_float(form_data.get('hoop_h'))

    if None in (x, y, w, h):
        return None

    if x > 1 or y > 1 or w > 1 or h > 1:
        x, y, w, h = x / 100.0, y / 100.0, w / 100.0, h / 100.0

    if w <= 0 or h <= 0:
        return None

    x1 = int(max(0, min(frame_w - 1, x * frame_w)))
    y1 = int(max(0, min(frame_h - 1, y * frame_h)))
    x2 = int(max(x1 + 1, min(frame_w, (x + w) * frame_w)))
    y2 = int(max(y1 + 1, min(frame_h, (y + h) * frame_h)))

    return (x1, y1, x2, y2)


def label_matches(class_name: str, keywords):
    normalized = (class_name or '').strip().lower()
    return any(keyword in normalized for keyword in keywords)
