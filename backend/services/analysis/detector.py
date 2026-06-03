from dataclasses import dataclass
from typing import Any

import cv2

from services.model_service import get_model
from utils.analysis_utils import label_matches


@dataclass
class DetectorPipeline:
    model_id: str
    detection_conf: float
    imgsz: int
    active_model: Any = None
    detector_source: str = 'local'

    def run_local_detection(self, frame_for_detection):
        if self.active_model is None:
            self.active_model = get_model(self.model_id)

        local_detections = []
        results = self.active_model(
            frame_for_detection,
            conf=self.detection_conf,
            imgsz=self.imgsz,
            verbose=False,
        )
        for result in results:
            for box in result.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                cls_id = int(box.cls[0])
                class_name = str(self.active_model.names[cls_id]).strip().lower()
                conf = float(box.conf[0]) if box.conf is not None else 0.0
                local_detections.append(
                    {
                        'class_name': class_name,
                        'confidence': conf,
                        'bbox': (x1, y1, x2, y2),
                    }
                )
        return local_detections

    def run_frame_detection(self, frame_for_detection, frame_index):
        _ = frame_index
        return self.run_local_detection(frame_for_detection)


def extract_primary_candidates(
    frame,
    detections,
    ring_labels,
    board_labels,
    ball_labels,
    person_labels,
):
    best_ball = None
    best_ball_conf = -1.0
    ring_candidate = None
    ring_candidate_conf = -1.0
    board_candidate = None
    board_candidate_conf = -1.0

    for det in detections:
        x1, y1, x2, y2 = det['bbox']
        class_name = det['class_name']
        conf = float(det.get('confidence', 0.0))

        is_ring = label_matches(class_name, ring_labels)
        is_board = label_matches(class_name, board_labels)
        is_hoop = is_ring or is_board
        is_ball = label_matches(class_name, ball_labels)
        is_person = label_matches(class_name, person_labels)

        if is_ring and conf > ring_candidate_conf:
            ring_candidate_conf = conf
            ring_candidate = (x1, y1, x2, y2)
        elif is_board and conf > board_candidate_conf:
            board_candidate_conf = conf
            board_candidate = (x1, y1, x2, y2)
        elif is_ball and (not is_hoop):
            if conf > best_ball_conf:
                best_ball_conf = conf
                best_ball = (x1, y1, x2, y2)
        elif is_person:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 120, 0), 2)

    hoop_candidate = ring_candidate if ring_candidate is not None else board_candidate
    return hoop_candidate, best_ball
