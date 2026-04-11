"""
Make/miss detector module: monitors a manually-defined or auto-detected hoop
ROI using frame differencing. A spike in motion within the ROI after the ball
leaves the frame indicates a shot attempt; sustained motion signals a make,
while a quick fade signals a miss.
"""

import cv2
import numpy as np
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ShotResult(str, Enum):
    MADE = "made"
    MISSED = "missed"
    PENDING = "pending"
    UNKNOWN = "unknown"


@dataclass
class HoopROI:
    x: int
    y: int
    w: int
    h: int


@dataclass
class DetectorResult:
    shot_result: ShotResult
    motion_score: float          # frame-diff magnitude in ROI (0–255 range)
    hoop_roi: Optional[HoopROI]
    frame_idx: int
    coaching_tip: str


# Tuning constants
MOTION_THRESHOLD = 18.0          # mean pixel diff that counts as motion
MAKE_MOTION_FRAMES = 3           # consecutive high-motion frames → make
MISS_MOTION_FRAMES = 1           # brief spike with no follow-through → miss
DECISION_WINDOW = 40             # frames after ball last seen to decide


class MakeMissDetector:
    def __init__(self, hoop_roi: Optional[HoopROI] = None):
        self._roi = hoop_roi
        self._prev_gray: Optional[np.ndarray] = None
        self._motion_history: list[float] = []
        self._frame_idx: int = 0
        self._shot_decided: bool = False
        self._result: ShotResult = ShotResult.PENDING

    def set_roi(self, roi: HoopROI):
        self._roi = roi

    def reset(self):
        self._prev_gray = None
        self._motion_history.clear()
        self._frame_idx = 0
        self._shot_decided = False
        self._result = ShotResult.PENDING

    def process_frame(self, frame_bgr: np.ndarray) -> DetectorResult:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        motion_score = 0.0

        if self._roi is None:
            self._roi = _auto_detect_hoop(frame_bgr)

        if self._roi is not None and self._prev_gray is not None:
            roi = self._roi
            curr_crop = gray[roi.y:roi.y + roi.h, roi.x:roi.x + roi.w]
            prev_crop = self._prev_gray[roi.y:roi.y + roi.h, roi.x:roi.x + roi.w]

            if curr_crop.shape == prev_crop.shape and curr_crop.size > 0:
                diff = cv2.absdiff(curr_crop, prev_crop)
                motion_score = float(diff.mean())

        self._motion_history.append(motion_score)
        if len(self._motion_history) > DECISION_WINDOW:
            self._motion_history.pop(0)

        if not self._shot_decided:
            self._result = self._evaluate()

        self._prev_gray = gray
        self._frame_idx += 1

        return DetectorResult(
            shot_result=self._result,
            motion_score=round(motion_score, 2),
            hoop_roi=self._roi,
            frame_idx=self._frame_idx,
            coaching_tip=_make_miss_tip(self._result),
        )

    # ── decision logic ───────────────────────────────────────────────────────
    def _evaluate(self) -> ShotResult:
        if len(self._motion_history) < 5:
            return ShotResult.PENDING

        highs = [s > MOTION_THRESHOLD for s in self._motion_history]
        # Count longest consecutive high-motion run
        max_run = _longest_run(highs)

        if max_run >= MAKE_MOTION_FRAMES:
            self._shot_decided = True
            return ShotResult.MADE
        if len(self._motion_history) >= DECISION_WINDOW:
            self._shot_decided = True
            return ShotResult.MISSED
        return ShotResult.PENDING


# ── auto hoop detection (Hough circles on bright rim) ────────────────────────

def _auto_detect_hoop(frame_bgr: np.ndarray) -> Optional[HoopROI]:
    """
    Rough heuristic: basketball hoops tend to appear as orange/red arcs in
    the upper portion of the frame. We use HoughCircles as a quick pass.
    """
    h, w = frame_bgr.shape[:2]
    HOOP_SEARCH_REGION_RATIO = 0.5
    upper = frame_bgr[:int(HOOP_SEARCH_REGION_RATIO * h) // 2, :]           # hoop is in the upper half
    gray = cv2.cvtColor(upper, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (9, 9), 2)

    circles = cv2.HoughCircles(
        gray, cv2.HOUGH_GRADIENT, dp=1.2,
        minDist=50,
        param1=60, param2=40,
        minRadius=15, maxRadius=80,
    )
    if circles is None:
        return None

    circles = np.round(circles[0, :]).astype(int)
    # Pick the topmost large circle
    circles = sorted(circles, key=lambda c: c[1])
    cx, cy, r = circles[0]
    margin = int(r * 1.5)
    x = max(0, cx - margin)
    y = max(0, cy - margin)
    roi_w = min(w - x, margin * 2)
    roi_h = min(h // 2 - y, margin * 2)
    if roi_w < 10 or roi_h < 10: return None
    
    return HoopROI(x=x, y=y, w=roi_w, h=roi_h)


def _longest_run(bools: list[bool]) -> int:
    max_run = cur = 0
    for b in bools:
        cur = cur + 1 if b else 0
        max_run = max(max_run, cur)
    return max_run


def _make_miss_tip(result: ShotResult) -> str:
    tips = {
        ShotResult.MADE:    "Great shot! Ball went through the hoop.",
        ShotResult.MISSED:  "Shot missed — check your arc and follow-through.",
        ShotResult.PENDING: "Tracking shot...",
        ShotResult.UNKNOWN: "Could not determine shot outcome.",
    }
    return tips[result]
