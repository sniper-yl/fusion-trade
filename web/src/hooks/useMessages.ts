/** useMessages - 实时消息轮询 hook（5 秒轮询兜底，WebSocket 后续补）
 *
 * 红色 #c62828：涨停/跌停/巨量异动/重大公告
 * 橙色 #e67e22：快速拉升/放量突破/大单买入
 * 黄色 #f39c12：价格异动/技术形态触发
 * 蓝色 #3498db：研报发布/公告披露/资金流向
 *
 * 裁定 §五2：无真实消息源时消息流显示「暂无消息源」，禁 mock（不造数）
 */
import { useEffect, useState } from 'react';
import { api } from '../api';
import { useApp } from '../context/AppContext';

const POLL_INTERVAL = 5000;

// DS-DEV-058 批A：告警四色改消费 token var() 字符串——内联样式按渲染时解析，
// 主题切换自适应（U-1 强制暗色；亮色成对值由 styles.css [data-theme] 切换）
const LEVEL_COLORS: Record<string, string> = {
  red: 'var(--warn-red)',
  orange: 'var(--warn-orange)',
  yellow: 'var(--warn-yellow)',
  blue: 'var(--warn-blue)',
};

export const useMessages = () => {
  const { state, dispatch } = useApp();
  const [lastTimestamp, setLastTimestamp] = useState<number>(0);

  useEffect(() => {
    const poll = async () => {
      try {
        // 尝试 GET /api/messages?since=（若后端已补）
        const r = await fetch(`/api/messages?since=${lastTimestamp}`);
        if (!r.ok) return; // 后端未补端点，静默跳过（不造数）
        const data = await r.json();
        if (data.messages && Array.isArray(data.messages)) {
          data.messages.forEach((m: any) => {
            dispatch({
              type: 'ADD_MESSAGE',
              message: {
                id: m.id ?? `${m.timestamp}-${m.title}`,
                timestamp: m.timestamp,
                level: m.level,
                title: m.title,
                content: m.content,
                code: m.code,
                read: false,
                source: m.source ?? 'poll',
              },
            });
          });
        }
      } catch {
        // 轮询失败静默跳过
      }
    };

    const timer = setInterval(poll, POLL_INTERVAL);
    return () => clearInterval(timer);
  }, [lastTimestamp, dispatch]);

  return { messages: state.messages, levelColors: LEVEL_COLORS };
};

export default useMessages;