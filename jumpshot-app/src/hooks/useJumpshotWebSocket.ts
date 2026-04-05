/**
 * useJumpshotWebSocket
 * ─────────────────────
 * Manages the WebSocket lifecycle and exposes:
 *  - sendFrame(jpegBase64)  → sends a raw frame to the server
 *  - sendCommand(cmd)       → sends a JSON command (reset, set_roi, get_arc)
 *  - latestResult           → most recent AnalysisFrame from server
 *  - status                 → "connecting" | "open" | "closed" | "error"
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { AnalysisFrame, WsCommand } from "../utils/types";

const RECONNECT_DELAY_MS = 3000;

export type WsStatus = "connecting" | "open" | "closed" | "error";

interface UseJumpshotWebSocketResult {
  sendFrame: (jpegBase64: string) => void;
  sendCommand: (cmd: WsCommand) => void;
  latestResult: AnalysisFrame | null;
  status: WsStatus;
}

export function useJumpshotWebSocket(
  serverUrl: string
): UseJumpshotWebSocketResult {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [status, setStatus] = useState<WsStatus>("connecting");
  const [latestResult, setLatestResult] = useState<AnalysisFrame | null>(null);

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    setStatus("connecting");
    const ws = new WebSocket(serverUrl);
    ws.binaryType = "arraybuffer";
    wsRef.current = ws;

    ws.onopen = () => setStatus("open");

    ws.onmessage = (evt) => {
      try {
        const data = JSON.parse(evt.data as string) as AnalysisFrame;
        setLatestResult(data);
      } catch {
        // ignore malformed messages
      }
    };

    ws.onerror = () => setStatus("error");

    ws.onclose = () => {
      setStatus("closed");
      // Auto-reconnect
      reconnectTimer.current = setTimeout(connect, RECONNECT_DELAY_MS);
    };
  }, [serverUrl]);

  useEffect(() => {
    connect();
    return () => {
      reconnectTimer.current && clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, [connect]);

  const sendFrame = useCallback((jpegBase64: string) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;

    // Decode base64 to binary and send as ArrayBuffer
    const binary = atob(jpegBase64);
    const buf = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) buf[i] = binary.charCodeAt(i);
    ws.send(buf.buffer);
  }, []);

  const sendCommand = useCallback((cmd: WsCommand) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify(cmd));
  }, []);

  return { sendFrame, sendCommand, latestResult, status };
}
