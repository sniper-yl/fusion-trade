/** useWebSocket - WebSocket 连接 hook（自动重连 + 指数退避 + 心跳 + 轮询兜底）
 *
 * 优先 WebSocket（/ws/messages），断线自动重连、指数退避 1s/2s/4s/8s/30s 封顶、心跳 30s
 * WebSocket 断开时自动切换到 5 秒轮询 /api/messages?since=
 *
 * 裁定 §五2：无真实消息源时消息流显示「暂无消息源」，禁 mock
 */
import { useEffect, useRef, useState, useCallback } from 'react';
import { useApp } from '../context/AppContext';

const WS_URL = '/ws/messages';
const POLL_INTERVAL = 5000;
const RECONNECT_DELAYS = [1000, 2000, 4000, 8000, 30000];
const HEARTBEAT_INTERVAL = 30000;

interface MessageItem {
  id: string;
  timestamp: number;
  level: 'red' | 'orange' | 'yellow' | 'blue';
  title: string;
  content: string;
  code?: string;
  read: boolean;
  source: string;
}

// ReturnType<typeof setTimeout> 兼容 Node/浏览器环境
type Timer = ReturnType<typeof setTimeout>;

export const useWebSocket = () => {
  const { state, dispatch } = useApp();
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectAttemptRef = useRef(0);
  const heartbeatRef = useRef<Timer | null>(null);
  const pollTimerRef = useRef<Timer | null>(null);
  const isConnectingRef = useRef(false);
  const lastTimestampRef = useRef(0);


  const [wsStatus, setWsStatus] = useState<'connecting' | 'connected' | 'disconnected' | 'polling'>('connecting');

  const pollMessages = useCallback(async () => {
    if (isConnectingRef.current) return;

    try {
      const response = await fetch(`/api/messages?since=${lastTimestampRef.current}`);
      if (!response.ok) {
        console.warn('[useWebSocket] Poll failed:', response.status);
        return;
      }
      const data = await response.json();
      if (data.messages && Array.isArray(data.messages)) {
        data.messages.forEach((m: any) => {
          const msg = {
            id: m.id ?? `${m.timestamp}-${m.title}`,
            timestamp: m.timestamp,
            level: m.level,
            title: m.title,
            content: m.content,
            code: m.code,
            read: false,
            source: m.source ?? 'poll',
          };
          dispatch({
            type: 'ADD_MESSAGE',
            message: msg,
          });
          if (m.timestamp > lastTimestampRef.current) {
            lastTimestampRef.current = m.timestamp;
          }
        });
      }
    } catch (err) {
      // Polling failed, silently continue
      console.warn('[useWebSocket] Poll error:', err);
    }
  }, [dispatch]);

  const startPolling = useCallback(() => {
    if (pollTimerRef.current) clearInterval(pollTimerRef.current);
    pollTimerRef.current = setInterval(pollMessages, POLL_INTERVAL);
    // Immediate poll
    pollMessages();
  }, [pollMessages]);

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  const startHeartbeat = useCallback(() => {
    if (heartbeatRef.current) clearInterval(heartbeatRef.current);
    heartbeatRef.current = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: 'heartbeat', timestamp: Date.now() }));
      }
    }, HEARTBEAT_INTERVAL);
  }, []);

  const stopHeartbeat = useCallback(() => {
    if (heartbeatRef.current) {
      clearInterval(heartbeatRef.current);
      heartbeatRef.current = null;
    }
  }, []);

  const connect = useCallback(() => {
    if (isConnectingRef.current || wsRef.current?.readyState === WebSocket.OPEN) return;

    isConnectingRef.current = true;
    setWsStatus('connecting');

    try {
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;

      ws.onopen = () => {
        // eslint-disable-next-line no-console
        console.log('[useWebSocket] WebSocket connected');
        isConnectingRef.current = false;
        reconnectAttemptRef.current = 0;
        setWsStatus('connected');
        stopPolling();
        startHeartbeat();
        // Request recent messages
        ws.send(JSON.stringify({ type: 'subscribe', since: lastTimestampRef.current }));
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === 'message' && data.payload) {
            const msg = data.payload;
            dispatch({
              type: 'ADD_MESSAGE',
              message: {
                id: msg.id ?? `${msg.timestamp}-${msg.title}`,
                timestamp: msg.timestamp,
                level: msg.level,
                title: msg.title,
                content: msg.content,
                code: msg.code,
                read: false,
                source: msg.source ?? 'websocket',
              },
            });
            if (msg.timestamp > lastTimestampRef.current) {
              lastTimestampRef.current = msg.timestamp;
            }
          } else if (data.type === 'heartbeat_ack') {
            // Heartbeat acknowledged
          }
        } catch (err) {
          console.warn('[useWebSocket] Message parse error:', err);
        }
      };

      ws.onclose = () => {
        // eslint-disable-next-line no-console
        console.log('[useWebSocket] WebSocket closed');
        isConnectingRef.current = false;
        stopHeartbeat();
        setWsStatus('disconnected');
        reconnect();
      };

      ws.onerror = (err) => {
        console.error('[useWebSocket] WebSocket error:', err);
        isConnectingRef.current = false;
      };
    } catch (err) {
      console.error('[useWebSocket] Connection error:', err);
      isConnectingRef.current = false;
      setWsStatus('disconnected');
      reconnect();
    }
  }, [dispatch]);

  const reconnect = useCallback(() => {
    if (reconnectAttemptRef.current >= RECONNECT_DELAYS.length) {
      console.warn('[useWebSocket] Max reconnect attempts reached, falling back to polling');
      setWsStatus('polling');
      startPolling();
      return;
    }

    const delay = RECONNECT_DELAYS[reconnectAttemptRef.current];
    // eslint-disable-next-line no-console
    console.log(`[useWebSocket] Reconnecting in ${delay}ms (attempt ${reconnectAttemptRef.current + 1})`);
    setTimeout(() => {
      reconnectAttemptRef.current++;
      connect();
    }, delay);
  }, [connect]);

  // Initial connection
  useEffect(() => {
    connect();
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
      stopHeartbeat();
      stopPolling();
    };
  }, [connect]);

  // Switch between WebSocket and polling based on status
  useEffect(() => {
    if (wsStatus === 'connected') {
      stopPolling();
    } else if (wsStatus === 'disconnected') {
      // Already handled in onclose
    }
  }, [wsStatus]);

  return {
    wsStatus,
    messages: [], // messages are in state via dispatch
    reconnect,
    forcePolling: () => {
      stopHeartbeat();
      if (wsRef.current) wsRef.current.close();
      startPolling();
    },
  };
};

export default useWebSocket;