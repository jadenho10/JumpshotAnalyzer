/**
 * Update WS_SERVER_URL to your machine's LAN IP when running on a physical device.
 * For iOS Simulator / Android Emulator on the same machine, localhost works.
 */
// Development: "ws://YOUR_LAN_IP:8000/ws/analyze"
// Production:  "wss://your-backend.fly.dev/ws/analyze"
const IS_DEV = process.env.NODE_ENV === "development";
export const WS_SERVER_URL = IS_DEV
  ? "ws://localhost:8000/ws/analyze"
  : (process.env.EXPO_PUBLIC_WS_URL ?? "wss://your-backend.fly.dev/ws/analyze");
