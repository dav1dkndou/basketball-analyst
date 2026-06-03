from dataclasses import dataclass, field

import cv2
import numpy as np

from utils.image_utils import detect_hoop_auto


@dataclass
class TrackingState:
    hoop_box_state: tuple | None = None
    ball_positions: list = field(default_factory=list)
    last_ball_center: tuple | None = None
    smoothed_ball_center: tuple | None = None
    last_ball_velocity: tuple = (0.0, 0.0)
    missing_ball_frames: int = 0
    ball_near_hand_prev: bool = False
    ball_near_hand_cooldown: int = 0
    last_pose_wrist_points: list = field(default_factory=list)


def smooth_hoop(prev_box, new_box, alpha=0.25):
    if new_box is None:
        return prev_box
    if prev_box is None:
        return new_box
    return tuple(int((1 - alpha) * p + alpha * n) for p, n in zip(prev_box, new_box))


def update_hoop_state(frame, tracking_state: TrackingState, hoop_detection_mode: str, manual_hoop_box, hoop_candidate):
    if hoop_detection_mode == 'manual':
        tracking_state.hoop_box_state = manual_hoop_box
        return tracking_state.hoop_box_state

    if hoop_detection_mode in ('trained_model', 'model_only', 'model'):
        tracking_state.hoop_box_state = smooth_hoop(tracking_state.hoop_box_state, hoop_candidate)
        return tracking_state.hoop_box_state

    if hoop_candidate is None:
        hoop_candidate = detect_hoop_auto(frame)
    tracking_state.hoop_box_state = smooth_hoop(tracking_state.hoop_box_state, hoop_candidate)
    return tracking_state.hoop_box_state


def draw_hoop_overlay(frame, hoop_box_state, hoop_detection_mode: str):
    if hoop_box_state is None:
        return

    hx1, hy1, hx2, hy2 = hoop_box_state
    cv2.rectangle(frame, (hx1, hy1), (hx2, hy2), (0, 255, 0), 2)
    label = f'hoop ({hoop_detection_mode})'
    cv2.putText(
        frame,
        label,
        (hx1, max(22, hy1 - 8)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 255, 0),
        2,
    )


def draw_ball_overlay(frame, best_ball):
    if best_ball is None:
        return None

    x1, y1, x2, y2 = best_ball
    ball_center = ((x1 + x2) // 2, (y1 + y2) // 2)
    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 165, 255), 2)
    cv2.circle(frame, ball_center, 5, (0, 165, 255), -1)
    return ball_center


def update_ball_tracking_state(
    tracking_state: TrackingState,
    ball_center,
    shot_in_progress: bool,
    width: int,
    height: int,
    ball_trace_max: int,
):
    if ball_center is not None:
        tracking_state.missing_ball_frames = 0
        if tracking_state.smoothed_ball_center is None:
            tracking_state.smoothed_ball_center = ball_center
        else:
            tracking_state.smoothed_ball_center = (
                int(0.65 * tracking_state.smoothed_ball_center[0] + 0.35 * ball_center[0]),
                int(0.65 * tracking_state.smoothed_ball_center[1] + 0.35 * ball_center[1]),
            )
    elif tracking_state.smoothed_ball_center is not None and shot_in_progress:
        tracking_state.missing_ball_frames += 1
        if tracking_state.missing_ball_frames <= 3:
            predicted_x = int(tracking_state.smoothed_ball_center[0] + tracking_state.last_ball_velocity[0])
            predicted_y = int(tracking_state.smoothed_ball_center[1] + tracking_state.last_ball_velocity[1])
            tracking_state.smoothed_ball_center = (
                int(np.clip(predicted_x, 0, width - 1)),
                int(np.clip(predicted_y, 0, height - 1)),
            )
        else:
            tracking_state.smoothed_ball_center = None
    else:
        tracking_state.missing_ball_frames = min(tracking_state.missing_ball_frames + 1, 999)

    tracked_ball_center = (
        tracking_state.smoothed_ball_center
        if tracking_state.smoothed_ball_center is not None
        else ball_center
    )
    if tracked_ball_center is not None:
        tracking_state.ball_positions.append(tracked_ball_center)
        if len(tracking_state.ball_positions) > ball_trace_max:
            tracking_state.ball_positions.pop(0)

    return tracked_ball_center


def draw_ball_trace(frame, ball_positions):
    if len(ball_positions) <= 1:
        return

    for i in range(1, len(ball_positions)):
        cv2.line(frame, ball_positions[i - 1], ball_positions[i], (0, 255, 255), 2)
