import { WS_BASE_URL } from "./client";

export function connectMarketStream(
  symbol,
  exchange = "NSE",
  onMessage,
  onStatusChange
) {
  let ws = null;
  let closedByCaller = false;
  let pingTimer = null;
  let reconnectTimer = null;
  let attempt = 0;

  const connect = () => {
    if (closedByCaller) return;
    const url = `${WS_BASE_URL}/ws/market/${encodeURIComponent(
      symbol
    )}?exchange=${encodeURIComponent(exchange)}`;
    ws = new WebSocket(url);

    ws.onopen = () => {
      attempt = 0;
      onStatusChange?.("connected");
      pingTimer = window.setInterval(() => {
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send("ping");
        }
      }, 12000);
    };

    ws.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data);
        onMessage?.(parsed);
      } catch {
        // Ignore malformed non-JSON frame
      }
    };

    ws.onclose = () => {
      if (pingTimer) window.clearInterval(pingTimer);
      onStatusChange?.("disconnected");
      if (!closedByCaller) {
        const delay = Math.min(15000, 1000 * 2 ** attempt);
        attempt += 1;
        reconnectTimer = window.setTimeout(connect, delay);
      }
    };

    ws.onerror = () => {
      onStatusChange?.("error");
    };
  };

  connect();

  return () => {
    closedByCaller = true;
    if (pingTimer) window.clearInterval(pingTimer);
    if (reconnectTimer) window.clearTimeout(reconnectTimer);
    if (ws) ws.close();
  };
}

