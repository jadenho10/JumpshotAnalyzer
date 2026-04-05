// ── Server → Client ──────────────────────────────────────────────────────────

export interface BallInfo {
  cx: number;
  cy: number;
  radius: number;
}

export interface ArcInfo {
  release_angle_deg: number;
  peak_height_px: number;
  fit_quality: number;
  trajectory_points: [number, number][];
  coaching_tip: string;
}

export interface PoseInfo {
  angles: Record<string, number>;
  visibility: Record<string, number>;
  coaching_tips: string[];
}

export interface ShotInfo {
  result: "made" | "missed" | "pending" | "unknown";
  motion_score: number;
  hoop_roi: { x: number; y: number; w: number; h: number } | null;
  coaching_tip: string;
}

export interface AnalysisFrame {
  frame: number;
  ball: BallInfo | null;
  arc: ArcInfo | null;
  pose: PoseInfo | null;
  shot: ShotInfo | null;
  error?: string;
  status?: string;
}

// ── Client → Server ──────────────────────────────────────────────────────────

export type WsCommand =
  | { cmd: "reset" }
  | { cmd: "get_arc" }
  | { cmd: "set_roi"; x: number; y: number; w: number; h: number };
