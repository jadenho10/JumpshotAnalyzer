"""
JumpshotAnalyzer — FastAPI WebSocket server

Protocol
────────
Client → Server  (binary)  : raw JPEG bytes of a single video frame
Server → Client  (text/JSON): AnalysisFrame payload (see schema below)

Special text messages the client can send:
  {"cmd": "reset"}           — reset all module state (new shot)
  {"cmd": "set_roi", "x": N, "y": N, "w": N, "h": N}
                             — manually override hoop ROI
  {"cmd": "get_arc"}         — trigger arc computation immediately
"""

import asyncio
import base64
import json
import logging
from contextlib import asynccontextmanager
from typing import Any

import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from modules import (
    BallTracker,
    MakeMissDetector,
    PoseAnalyzer,
    HoopROI,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

# ── App lifecycle ─────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("JumpshotAnalyzer backend starting…")
    yield
    log.info("JumpshotAnalyzer backend shutting down.")


app = FastAPI(title="JumpshotAnalyzer", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Per-connection analysis session ──────────────────────────────────────────

class AnalysisSession:
    def __init__(self):
        self.ball_tracker = BallTracker()
        self.pose_analyzer = PoseAnalyzer()
        self.make_miss = MakeMissDetector()
        self.frame_count = 0

    def reset(self):
        self.ball_tracker.reset()
        self.make_miss.reset()
        # Pose is stateless per frame; no reset needed.
        self.frame_count = 0
        log.info("Session reset.")

    def set_roi(self, x: int, y: int, w: int, h: int):
        self.make_miss.set_roi(HoopROI(x=x, y=y, w=w, h=h))

    def process(self, frame_bgr: np.ndarray) -> dict[str, Any]:
        self.frame_count += 1

        ball_det = self.ball_tracker.process_frame(frame_bgr)
        pose_res = self.pose_analyzer.process_frame(frame_bgr)
        mm_res = self.make_miss.process_frame(frame_bgr)
        arc_res = self.ball_tracker.compute_arc()

        payload: dict[str, Any] = {
            "frame": self.frame_count,
            "ball": None,
            "arc": None,
            "pose": None,
            "shot": None,
        }

        if ball_det:
            payload["ball"] = {
                "cx": ball_det.cx,
                "cy": ball_det.cy,
                "radius": ball_det.radius,
            }

        if arc_res:
            payload["arc"] = {
                "release_angle_deg": arc_res.release_angle_deg,
                "peak_height_px": arc_res.peak_height_px,
                "fit_quality": arc_res.fit_quality,
                "trajectory_points": arc_res.trajectory_points,
                "coaching_tip": arc_res.coaching_tip,
            }

        if pose_res.pose_detected:
            payload["pose"] = {
                "angles": pose_res.angles,
                "visibility": pose_res.visibility,
                "coaching_tips": pose_res.coaching_tips,
            }

        payload["shot"] = {
            "result": mm_res.shot_result.value,
            "motion_score": mm_res.motion_score,
            "hoop_roi": (
                {"x": mm_res.hoop_roi.x, "y": mm_res.hoop_roi.y,
                 "w": mm_res.hoop_roi.w, "h": mm_res.hoop_roi.h}
                if mm_res.hoop_roi else None
            ),
            "coaching_tip": mm_res.coaching_tip,
        }

        return payload

    def close(self):
        self.pose_analyzer.close()


# ── WebSocket endpoint ────────────────────────────────────────────────────────

@app.websocket("/ws/analyze")
async def analyze(ws: WebSocket):
    WS_TIMEOUT = 30.0
    await ws.accept()
    session = AnalysisSession()
    log.info("Client connected.")

    try:
        while True:
            # ── receive message ──────────────────────────────────────────────
            try:
                raw = await asyncio.wait_for(ws.receive(), timeout=WS_TIMEOUT)
            except asyncio.TimeoutError:
                await ws.send_text(json.dumps({"error": "timeout — send a frame or reset"}))
                continue

            # ── text command ─────────────────────────────────────────────────
            if "text" in raw and raw["text"]:
                try:
                    cmd = json.loads(raw["text"])
                except json.JSONDecodeError:
                    await ws.send_text(json.dumps({"error": "invalid JSON command"}))
                    continue

                if cmd.get("cmd") == "reset":
                    session.reset()
                    await ws.send_text(json.dumps({"status": "reset_ok"}))

                elif cmd.get("cmd") == "set_roi":
                    session.set_roi(cmd["x"], cmd["y"], cmd["w"], cmd["h"])
                    await ws.send_text(json.dumps({"status": "roi_set"}))

                elif cmd.get("cmd") == "get_arc":
                    arc = session.ball_tracker.compute_arc()
                    if arc:
                        await ws.send_text(json.dumps({
                            "arc": {
                                "release_angle_deg": arc.release_angle_deg,
                                "peak_height_px": arc.peak_height_px,
                                "fit_quality": arc.fit_quality,
                                "trajectory_points": arc.trajectory_points,
                                "coaching_tip": arc.coaching_tip,
                            }
                        }))
                    else:
                        await ws.send_text(json.dumps({"arc": None, "reason": "not enough data"}))
                else:
                    await ws.send_text(json.dumps({"error": f"unknown command: {cmd.get('cmd')}"}))

                continue

            # ── binary frame ─────────────────────────────────────────────────
            if "bytes" in raw and raw["bytes"]:
                frame_bytes = raw["bytes"]
            else:
                await ws.send_text(json.dumps({"error": "empty message"}))
                continue

            frame_bgr = _decode_frame(frame_bytes)
            if frame_bgr is None:
                await ws.send_text(json.dumps({"error": "could not decode frame"}))
                continue

            result = await asyncio.get_event_loop().run_in_executor(
                None, session.process, frame_bgr
            )
            await ws.send_text(json.dumps(result))

    except WebSocketDisconnect:
        log.info("Client disconnected.")
    except Exception as exc:
        log.exception("Unhandled error in WebSocket handler: %s", exc)
        try:
            await ws.send_text(json.dumps({"error": str(exc)}))
        except Exception:
            pass
    finally:
        session.close()


# ── helpers ───────────────────────────────────────────────────────────────────

def _decode_frame(data: bytes) -> np.ndarray | None:
    arr = np.frombuffer(data, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    return frame  # None if decode failed


# ── health check ─────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
