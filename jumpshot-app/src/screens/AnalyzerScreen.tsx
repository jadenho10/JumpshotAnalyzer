/**
 * AnalyzerScreen — main screen with live camera feed + analysis overlay.
 *
 * Flow:
 *  1. Request camera permission
 *  2. Open WebSocket to backend
 *  3. Capture frames from CameraView at ~10 fps
 *  4. Send JPEG bytes over WebSocket
 *  5. Render overlay + coaching panel from server response
 */

import { CameraView, CameraType, useCameraPermissions } from "expo-camera";
import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  Dimensions,
  Pressable,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import CoachingPanel from "../components/CoachingPanel";
import OverlayHUD from "../components/OverlayHUD";
import { useJumpshotWebSocket } from "../hooks/useJumpshotWebSocket";
import { WS_SERVER_URL } from "../utils/config";

const { width: SCREEN_W, height: SCREEN_H } = Dimensions.get("window");
const CAPTURE_FPS = 10;

export default function AnalyzerScreen() {
  const [permission, requestPermission] = useCameraPermissions();
  const [facing, setFacing] = useState<CameraType>("back");
  const [recording, setRecording] = useState(false);
  const cameraRef = useRef<CameraView>(null);
  const captureInterval = useRef<ReturnType<typeof setInterval> | null>(null);

  const { sendFrame, sendCommand, latestResult, status } =
    useJumpshotWebSocket(WS_SERVER_URL);

  // ── frame capture loop ───────────────────────────────────────────────────
  const startCapture = useCallback(() => {
    if (captureInterval.current) return;
    captureInterval.current = setInterval(async () => {
      if (!cameraRef.current) return;
      try {
        const photo = await cameraRef.current.takePictureAsync({
          quality: 0.4,          // lower quality = smaller payload
          base64: true,
          skipProcessing: true,
        });
        if (photo?.base64) sendFrame(photo.base64);
      } catch {
        // camera may not be ready yet — skip this tick
      }
    }, 1000 / CAPTURE_FPS);
    setRecording(true);
  }, [sendFrame]);

  const stopCapture = useCallback(() => {
    if (captureInterval.current) {
      clearInterval(captureInterval.current);
      captureInterval.current = null;
    }
    setRecording(false);
    sendCommand({ cmd: "reset" });
  }, [sendCommand]);

  useEffect(() => () => stopCapture(), [stopCapture]);

  // ── permission gate ──────────────────────────────────────────────────────
  if (!permission) return <View style={styles.center}><ActivityIndicator color="#f97316" /></View>;

  if (!permission.granted) {
    return (
      <View style={styles.center}>
        <Text style={styles.permText}>Camera permission is required.</Text>
        <Pressable style={styles.btn} onPress={requestPermission}>
          <Text style={styles.btnText}>Grant Permission</Text>
        </Pressable>
      </View>
    );
  }

  // ── main UI ──────────────────────────────────────────────────────────────
  return (
    <SafeAreaView style={styles.root} edges={["top"]}>
      {/* Camera + overlay */}
      <View style={styles.cameraContainer}>
        <CameraView
          ref={cameraRef}
          style={StyleSheet.absoluteFill}
          facing={facing}
        />
        <OverlayHUD
          result={latestResult}
          previewWidth={SCREEN_W}
          previewHeight={SCREEN_H * 0.72}
        />

        {/* Connection badge */}
        <View style={[styles.badge, badgeColor(status)]}>
          <Text style={styles.badgeText}>{status.toUpperCase()}</Text>
        </View>
      </View>

      {/* Controls */}
      <View style={styles.controls}>
        <Pressable
          style={styles.flipBtn}
          onPress={() => setFacing((f) => (f === "back" ? "front" : "back"))}
        >
          <Text style={styles.flipText}>Flip</Text>
        </Pressable>

        <Pressable
          style={[styles.recordBtn, recording && styles.recordBtnActive]}
          onPress={recording ? stopCapture : startCapture}
        >
          <Text style={styles.recordText}>{recording ? "Stop" : "Analyze"}</Text>
        </Pressable>

        <Pressable
          style={styles.flipBtn}
          onPress={() => sendCommand({ cmd: "get_arc" })}
        >
          <Text style={styles.flipText}>Arc</Text>
        </Pressable>
      </View>

      {/* Coaching panel */}
      <CoachingPanel result={latestResult} />
    </SafeAreaView>
  );
}

function badgeColor(status: string) {
  const colors: Record<string, string> = {
    open: "#16a34a",
    connecting: "#ca8a04",
    closed: "#64748b",
    error: "#dc2626",
  };
  return { backgroundColor: colors[status] ?? "#64748b" };
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    backgroundColor: "#0a0a0a",
  },
  cameraContainer: {
    flex: 1,
    overflow: "hidden",
    borderRadius: 12,
    margin: 8,
  },
  center: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "#0a0a0a",
    gap: 16,
  },
  permText: {
    color: "#f8fafc",
    fontSize: 16,
  },
  badge: {
    position: "absolute",
    top: 10,
    right: 10,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 20,
  },
  badgeText: {
    color: "#fff",
    fontSize: 11,
    fontWeight: "700",
  },
  controls: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 24,
    paddingVertical: 12,
  },
  flipBtn: {
    backgroundColor: "#1e293b",
    paddingHorizontal: 18,
    paddingVertical: 12,
    borderRadius: 30,
  },
  flipText: {
    color: "#94a3b8",
    fontSize: 14,
    fontWeight: "600",
  },
  recordBtn: {
    backgroundColor: "#f97316",
    paddingHorizontal: 40,
    paddingVertical: 16,
    borderRadius: 40,
  },
  recordBtnActive: {
    backgroundColor: "#dc2626",
  },
  recordText: {
    color: "#fff",
    fontSize: 16,
    fontWeight: "800",
  },
  btn: {
    backgroundColor: "#f97316",
    paddingHorizontal: 24,
    paddingVertical: 12,
    borderRadius: 30,
  },
  btnText: {
    color: "#fff",
    fontWeight: "700",
  },
});
