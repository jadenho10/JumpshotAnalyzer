import cv2
import numpy as np
from scipy.optimize import curve_fit
from dataclasses import dataclass, field
from typing import Optional


# ── HSV range for a standard orange basketball ──────────────────────────────
# Tune these if lighting conditions differ significantly.
BALL_HSV_LOWER = np.array([5, 100, 100])
BALL_HSV_UPPER = np.array([25, 255, 255])

MIN_BALL_RADIUS = 10   # px — ignore tiny blobs
MAX_BALL_RADIUS = 120  # px — ignore enormous blobs (e.g. court lines)
TRAJECTORY_WINDOW = 30  # frames to keep for parabola fitting


@dataclass
class BallDetection:
    cx: float          # centroid x (pixels)
    cy: float          # centroid y (pixels)
    radius: float      # estimated radius (pixels)
    frame_idx: int


@dataclass
class ArcResult:
    release_angle_deg: float        # angle at first detected frame (deg above horizontal)
    peak_height_px: float           # parabola vertex y displacement (pixels above release)
    trajectory_points: list         # [(x, y), ...] raw detections used for fit
    fit_quality: float              # R² of parabola fit (0–1)
    coaching_tip: str


class BallTracker:
    def __init__(self):
        self._history: list[BallDetection] = []
        self._frame_idx: int = 0

    def reset(self):
        self._history.clear()
        self._frame_idx = 0

    # ── per-frame entry point ────────────────────────────────────────────────
    def process_frame(self, frame_bgr: np.ndarray) -> Optional[BallDetection]:
        """
        Detect ball in one BGR frame. Returns BallDetection or None.
        Internally appends to trajectory history.
        """
        det = self._detect(frame_bgr)
        if det is not None:
            self._history.append(det)
            # Keep only the most recent window
            if len(self._history) > TRAJECTORY_WINDOW:
                self._history.pop(0)
        self._frame_idx += 1
        return det

    def compute_arc(self) -> Optional[ArcResult]:
        """
        Fit a parabola to the accumulated trajectory and derive shot metrics.
        Requires at least 5 detections.
        """
        if len(self._history) < 5:
            return None

        xs = np.array([d.cx for d in self._history], dtype=float)
        ys = np.array([d.cy for d in self._history], dtype=float)

        # Image y increases downward; invert so "up" is positive
        ys_inv = -ys

        try:
            coeffs, _ = curve_fit(_parabola, xs, ys_inv, maxfev=5000)
        except RuntimeError:
            return None

        a, b, c = coeffs
        if a >= 0:
            # Not a downward-opening parabola in normal space — bad fit
            return None

        # R² fit quality
        y_pred = _parabola(xs, *coeffs)
        ss_res = np.sum((ys_inv - y_pred) ** 2)
        ss_tot = np.sum((ys_inv - ys_inv.mean()) ** 2)
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0

        # Release angle: derivative at first detection point
        x0 = xs[0]
        dy_dx = 2 * a * x0 + b          # parabola derivative
        release_angle_deg = float(np.degrees(np.arctan(abs(dy_dx))))

        # Peak height in pixels above release point
        x_vertex = -b / (2 * a)
        y_vertex = _parabola(x_vertex, *coeffs)
        y_release = _parabola(x0, *coeffs)
        peak_height_px = float(max(0.0, y_vertex - y_release))

        tip = _arc_coaching_tip(release_angle_deg, peak_height_px)

        return ArcResult(
            release_angle_deg=round(release_angle_deg, 1),
            peak_height_px=round(peak_height_px, 1),
            trajectory_points=[(d.cx, d.cy) for d in self._history],
            fit_quality=round(r2, 3),
            coaching_tip=tip,
        )

    # ── internal helpers ─────────────────────────────────────────────────────
    def _detect(self, frame_bgr: np.ndarray) -> Optional[BallDetection]:
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, BALL_HSV_LOWER, BALL_HSV_UPPER)

        # Morphological cleanup
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None

        # Pick the most-circular contour within radius bounds
        best = None
        best_score = -1.0
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < np.pi * MIN_BALL_RADIUS ** 2:
                continue
            (cx, cy), radius = cv2.minEnclosingCircle(cnt)
            if not (MIN_BALL_RADIUS <= radius <= MAX_BALL_RADIUS):
                continue
            # Circularity score
            circularity = area / (np.pi * radius ** 2)
            if circularity > best_score:
                best_score = circularity
                best = BallDetection(cx=float(cx), cy=float(cy),
                                     radius=float(radius),
                                     frame_idx=self._frame_idx)
        return best


def _parabola(x, a, b, c):
    return a * x ** 2 + b * x + c


def _arc_coaching_tip(angle_deg: float, peak_px: float) -> str:
    if angle_deg < 42:
        return "Arc too flat — aim for a 45–55° release angle to maximize shooting percentage."
    if angle_deg > 60:
        return "Arc too steep — a high arc sacrifices distance control; target 45–55°."
    if peak_px < 20:
        return "Ball barely rising — focus on a full wrist snap and higher follow-through."
    return "Arc looks good! Keep a consistent 45–55° release."
