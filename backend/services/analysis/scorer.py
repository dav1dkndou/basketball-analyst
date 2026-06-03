from dataclasses import dataclass
import math

import cv2


@dataclass
class ShotState:
    shots_taken: int = 0
    shots_made: int = 0
    last_shot_frame: int = -9999
    shot_in_progress: bool = False
    shot_start_frame: int = -1
    entered_hoop_from_top: bool = False


def update_near_hand_state(tracking_state, tracked_ball_center, wrist_points, near_hand_threshold: int):
    ball_near_hand_now = False
    if tracked_ball_center is not None and wrist_points:
        distances = [
            math.hypot(tracked_ball_center[0] - wx, tracked_ball_center[1] - wy)
            for wx, wy in wrist_points
        ]
        if distances and min(distances) <= near_hand_threshold:
            ball_near_hand_now = True

    if ball_near_hand_now:
        tracking_state.ball_near_hand_cooldown = 3
    else:
        tracking_state.ball_near_hand_cooldown = max(0, tracking_state.ball_near_hand_cooldown - 1)

    return ball_near_hand_now or tracking_state.ball_near_hand_cooldown > 0


def update_shot_state(
    shot_state: ShotState,
    tracking_state,
    tracked_ball_center,
    near_hand: bool,
    frame_index: int,
    enable_pose: bool,
    height: int,
    fps: int,
    hoop_box_state,
    horizontal_hoop_margin: int,
    release_min_upward_px: int,
):
    if tracked_ball_center is not None and tracking_state.last_ball_center is not None:
        vx = tracked_ball_center[0] - tracking_state.last_ball_center[0]
        vy = tracked_ball_center[1] - tracking_state.last_ball_center[1]
        tracking_state.last_ball_velocity = (vx, vy)

        upward = vy < -release_min_upward_px
        downward = vy > release_min_upward_px
        release_detected = tracking_state.ball_near_hand_prev and (not near_hand) and upward

        if (
            (not enable_pose)
            and upward
            and tracking_state.last_ball_center[1] > int(height * 0.60)
            and tracked_ball_center[1] < int(height * 0.58)
        ):
            release_detected = True

        if release_detected and (frame_index - shot_state.last_shot_frame) > int(0.45 * fps):
            shot_state.shots_taken += 1
            shot_state.shot_in_progress = True
            shot_state.shot_start_frame = frame_index
            shot_state.entered_hoop_from_top = False
            shot_state.last_shot_frame = frame_index

        if shot_state.shot_in_progress and hoop_box_state is not None:
            hx1, hy1, hx2, hy2 = hoop_box_state
            within_x = (hx1 - horizontal_hoop_margin) <= tracked_ball_center[0] <= (hx2 + horizontal_hoop_margin)
            if (
                (not shot_state.entered_hoop_from_top)
                and tracking_state.last_ball_center[1] < hy1
                and tracked_ball_center[1] >= hy1
                and within_x
            ):
                shot_state.entered_hoop_from_top = True
            if shot_state.entered_hoop_from_top and tracked_ball_center[1] > hy2 and within_x:
                shot_state.shots_made += 1
                shot_state.shot_in_progress = False
                shot_state.entered_hoop_from_top = False

            hoop_h = max(1, hy2 - hy1)
            timed_out = (frame_index - shot_state.shot_start_frame) > int(2.5 * fps)
            missed_fall = downward and tracked_ball_center[1] > (hy2 + 3 * hoop_h)
            if timed_out or missed_fall:
                shot_state.shot_in_progress = False
                shot_state.entered_hoop_from_top = False

    tracking_state.ball_near_hand_prev = near_hand if tracked_ball_center is not None else False
    if tracked_ball_center is not None:
        tracking_state.last_ball_center = tracked_ball_center


def draw_score_overlay(frame, shot_state: ShotState, analysis_priority: str, hoop_detection_mode: str, detector_source: str):
    cv2.putText(
        frame,
        f'Shots Taken: {shot_state.shots_taken}',
        (20, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (255, 255, 255),
        2,
    )
    cv2.putText(
        frame,
        f'Shots Made: {shot_state.shots_made}',
        (20, 62),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (0, 255, 0),
        2,
    )
    cv2.putText(
        frame,
        f'Mode: {analysis_priority} | Hoop: {hoop_detection_mode}',
        (20, 94),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.62,
        (180, 220, 255),
        2,
    )
    cv2.putText(
        frame,
        f'Detector: {detector_source}',
        (20, 124),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.62,
        (255, 225, 150),
        2,
    )
    if shot_state.shot_in_progress:
        cv2.putText(
            frame,
            'Shot In Flight',
            (20, 154),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (0, 220, 255),
            2,
        )
