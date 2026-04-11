"""
Pose analyzer module: uses MediaPipe Pose to extract key joint angles
relevant to a basketball jumpshot — elbow, knee, and shoulder.
"""

import cv2
import numpy as np
import mediapipe as mp
from dataclasses import dataclass
from typing import Optional

mp_pose = mp.solutions.pose

# Joint landmark triplets for angle computation: (A, vertex, B)
ANGLE_TRIPLETS = {
    "elbow_right":    (mp_pose.PoseLandmark.RIGHT_SHOULDER,
                       mp_pose.PoseLandmark.RIGHT_ELBOW,
                       mp_pose.PoseLandmark.RIGHT_WRIST),
    "elbow_left":     (mp_pose.PoseLandmark.LEFT_SHOULDER,
                       mp_pose.PoseLandmark.LEFT_ELBOW,
                       mp_pose.PoseLandmark.LEFT_WRIST),
    "knee_right":     (mp_pose.PoseLandmark.RIGHT_HIP,
                       mp_pose.PoseLandmark.RIGHT_KNEE,
                       mp_pose.PoseLandmark.RIGHT_ANKLE),
    "knee_left":      (mp_pose.PoseLandmark.LEFT_HIP,
                       mp_pose.PoseLandmark.LEFT_KNEE,
                       mp_pose.PoseLandmark.LEFT_ANKLE),
    "shoulder_right": (mp_pose.PoseLandmark.RIGHT_ELBOW,
                       mp_pose.PoseLandmark.RIGHT_SHOULDER,
                       mp_pose.PoseLandmark.RIGHT_HIP),
    "shoulder_left":  (mp_pose.PoseLandmark.LEFT_ELBOW,
                       mp_pose.PoseLandmark.LEFT_SHOULDER,
                       mp_pose.PoseLandmark.LEFT_HIP),
}

# Ideal angle ranges (degrees) for a well-formed jumpshot
IDEAL_RANGES = {
    "elbow_right":    (80, 100),   # shooting elbow ~90°
    "elbow_left":     (80, 120),   # guide hand elbow
    "knee_right":     (140, 175),  # legs near extension at release
    "knee_left":      (140, 175),
    "shoulder_right": (70, 110),   # shooting shoulder elevated
    "shoulder_left":  (40, 90),
}


@dataclass
class PoseResult:
    angles: dict[str, float]          # joint_name → degrees
    visibility: dict[str, float]      # joint_name → mediapipe visibility score
    coaching_tips: list[str]
    pose_detected: bool


class PoseAnalyzer:
    def __init__(self):
        self._pose = mp_pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            smooth_landmarks=True,
            min_detection_confidence=0.55,
            min_tracking_confidence=0.55,
        )

    def process_frame(self, frame_bgr: np.ndarray) -> PoseResult:
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        results = self._pose.process(rgb)

        if not results.pose_landmarks:
            return PoseResult(angles={}, visibility={}, coaching_tips=[], pose_detected=False)

        lm = results.pose_landmarks.landmark
        h, w = frame_bgr.shape[:2]

        angles: dict[str, float] = {}
        visibility: dict[str, float] = {}

        for name, (a_lm, v_lm, b_lm) in ANGLE_TRIPLETS.items():
            pts = [lm[a_lm.value], lm[v_lm.value], lm[b_lm.value]]
            vis = min(p.visibility for p in pts)
            visibility[name] = round(float(vis), 3)
            if vis > 0.4:
                coords = [(int(p.x * w), int(p.y * h)) for p in pts]
                angles[name] = round(_angle_deg(*coords), 1)

        tips = _generate_tips(angles)

        return PoseResult(
            angles=angles,
            visibility=visibility,
            coaching_tips=tips,
            pose_detected=True,
        )

    def close(self):
        self._pose.close()


# ── helpers ──────────────────────────────────────────────────────────────────

def _angle_deg(a: tuple, vertex: tuple, b: tuple) -> float:
    """Compute interior angle at `vertex` between rays to `a` and `b`."""
    va = np.array(a) - np.array(vertex)
    vb = np.array(b) - np.array(vertex)
    norm_product = np.linalg.norm(va) * np.linalg.norm(vb)
    cos_theta = np.dot(va, vb) / max(norm_product, 1e-9)
    return float(np.degrees(np.arccos(np.clip(cos_theta, -1.0, 1.0))))


def _generate_tips(angles: dict[str, float]) -> list[str]:
    tips = []

    elbow = angles.get("elbow_right")
    if elbow is not None:
        lo, hi = IDEAL_RANGES["elbow_right"]
        if elbow < lo:
            tips.append(f"Shooting elbow too closed ({elbow}°) — open it to ~90° at release.")
        elif elbow > hi:
            tips.append(f"Shooting elbow too open ({elbow}°) — tuck it to ~90° for more control.")

    for side in ("right", "left"):
        knee = angles.get(f"knee_{side}")
        if knee is not None:
            lo, hi = IDEAL_RANGES[f"knee_{side}"]
            if knee < lo:
                tips.append(f"{side.capitalize()} knee bent too much ({knee}°) at release — extend your legs fully.")

    shoulder = angles.get("shoulder_right")
    if shoulder is not None:
        lo, hi = IDEAL_RANGES["shoulder_right"]
        if shoulder < lo:
            tips.append(f"Shooting shoulder too low ({shoulder}°) — raise your elbow above shoulder height.")

    if not tips:
        tips.append("Solid form! Elbow, knees, and shoulders are well-positioned.")

    return tips
