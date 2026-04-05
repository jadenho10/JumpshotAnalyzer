/**
 * OverlayHUD — transparent overlay rendered on top of the camera preview.
 * Shows ball position circle, trajectory dots, hoop ROI box, and live stats.
 */

import React from "react";
import { StyleSheet, Text, View } from "react-native";
import { AnalysisFrame } from "../utils/types";

interface Props {
  result: AnalysisFrame | null;
  previewWidth: number;
  previewHeight: number;
}

export default function OverlayHUD({ result, previewWidth, previewHeight }: Props) {
  if (!result) return null;

  const { ball, arc, shot } = result;

  // Scale factors (server processes frames at their native size;
  // overlay is rendered at previewWidth × previewHeight)
  // For now we assume a 1:1 mapping — adjust once you know your capture resolution.
  const sx = 1;
  const sy = 1;

  return (
    <View style={StyleSheet.absoluteFill} pointerEvents="none">
      {/* Ball circle */}
      {ball && (
        <View
          style={[
            styles.ballCircle,
            {
              left: ball.cx * sx - ball.radius,
              top: ball.cy * sy - ball.radius,
              width: ball.radius * 2,
              height: ball.radius * 2,
              borderRadius: ball.radius,
            },
          ]}
        />
      )}

      {/* Trajectory dots */}
      {arc?.trajectory_points.map(([x, y], i) => (
        <View
          key={i}
          style={[styles.trajDot, { left: x * sx - 3, top: y * sy - 3 }]}
        />
      ))}

      {/* Hoop ROI box */}
      {shot?.hoop_roi && (
        <View
          style={[
            styles.hoopBox,
            {
              left: shot.hoop_roi.x * sx,
              top: shot.hoop_roi.y * sy,
              width: shot.hoop_roi.w * sx,
              height: shot.hoop_roi.h * sy,
            },
          ]}
        />
      )}

      {/* Stats panel (bottom-left) */}
      <View style={styles.statsPanel}>
        {arc && (
          <>
            <StatRow label="Arc" value={`${arc.release_angle_deg}°`} />
            <StatRow label="Fit" value={`${(arc.fit_quality * 100).toFixed(0)}%`} />
          </>
        )}
        {shot && (
          <StatRow
            label="Shot"
            value={shot.result.toUpperCase()}
            color={shotColor(shot.result)}
          />
        )}
      </View>
    </View>
  );
}

function StatRow({
  label,
  value,
  color = "#fff",
}: {
  label: string;
  value: string;
  color?: string;
}) {
  return (
    <View style={styles.statRow}>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={[styles.statValue, { color }]}>{value}</Text>
    </View>
  );
}

function shotColor(result: string) {
  if (result === "made") return "#4ade80";
  if (result === "missed") return "#f87171";
  return "#facc15";
}

const styles = StyleSheet.create({
  ballCircle: {
    position: "absolute",
    borderWidth: 3,
    borderColor: "#f97316",
    backgroundColor: "transparent",
  },
  trajDot: {
    position: "absolute",
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: "#fbbf24",
  },
  hoopBox: {
    position: "absolute",
    borderWidth: 2,
    borderColor: "#34d399",
    backgroundColor: "transparent",
  },
  statsPanel: {
    position: "absolute",
    bottom: 16,
    left: 16,
    backgroundColor: "rgba(0,0,0,0.55)",
    borderRadius: 10,
    padding: 10,
    gap: 4,
  },
  statRow: {
    flexDirection: "row",
    gap: 8,
    alignItems: "center",
  },
  statLabel: {
    color: "#94a3b8",
    fontSize: 12,
    width: 36,
  },
  statValue: {
    color: "#fff",
    fontSize: 14,
    fontWeight: "700",
  },
});
