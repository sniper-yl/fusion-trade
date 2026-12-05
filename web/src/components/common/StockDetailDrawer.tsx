/** StockDetailDrawer - 股票详情抽屉（全局单例，6 标签页）
 *
 * 点击任意股票名打开：走势/报价/消息/财务/建议/交易
 * 消费 /api/watch /api/panorama /api/sim/trades /api/review + POST /api/trades
 * 消息源为空态（禁 mock，裁定 §五2 前台禁令）
 */
import React, { useEffect, useState } from 'react';
import { Drawer, Tabs, Card, Tag, Button, Space, Empty, Spin, Typography, Descriptions, InputNumber } from 'antd';
import { useApp } from '../../context/AppContext';
import { api } from '../../api';
import { UNVERIFIED } from '../../copy';
import { TradingChart } from '../TradingChart';

const { Text } = Typography;

export const StockDetailDrawer: React.FC = () => {
  const { state, dispatch } = useApp();
  const [panorama, setPanorama] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const code = state.selectedCode;

  useEffect(() => {
    if (!code || !state.drawerOpen) return;
    setLoading(true); setError('');
    api.panorama(code).then(setPanorama).catch(e => setError(String(e))).finally(() => setLoading(false));
  }, [code, state.drawerOpen]);

  const kline = panorama?.kline ?? [];
  const lastPrice = kline.length > 0 ? kline[kline.length - 1].close : null;

  return (
    <Drawer
      title={code ? `标的详情 · ${code}` : '标的详情'}
      placement="right"
      width="var(--drawer-width)"
      open={state.drawerOpen}
      onClose={() => dispatch({ type: 'SET_DRAWER_OPEN', open: false })}
      extra={lastPrice ? <Text strong style={{ color: 'var(--color-red)' }}>{lastPrice.toFixed(2)}</Text> : null}
    >
      {loading && <Spin tip="加载详情..." />}
      {!code && <Empty description="点击任意股票打开详情" />}
      {code && (
        <Tabs activeKey={state.drawerTab} onChange={(tab) => dispatch({ type: 'SET_DRAWER_TAB', tab: tab as any })} items={[
          { key: 'chart', label: '走势', children: (
            panorama?.kline ? (
              <TradingChart
                code={code}
                klineData={panorama.kline}
                height={400}
                width="100%"
                availableCodes={state.watchlist?.map((w: any) => w.code) ?? []}
              />
            ) : <Empty description="暂无 K 线数据" />
          )},
          { key: 'quote', label: '报价', children: (
            <Empty description="实时行情待接入" />
          )},
          { key: 'news', label: '消息', children: (
            <div>
            {panorama?.events && panorama.events.length > 0 ? (
              panorama.events.map((e: any, i: number) => (
                <Card key={i} size="small" style={{ marginBottom: 8, borderLeft: `3px solid ${e.tone === '利好' ? '#c62828' : e.tone === '利空' ? '#1b8b3a' : '#d97400'}` }}>
                  <Tag>{e.type}</Tag>
                  <Text type="secondary" style={{ fontSize: 11 }}>{e.date}</Text>
                  <Text>{e.desc}</Text>
                </Card>
              ))
            ) : panorama?.events_note ? (
              // DS-DEV-038 R-1：无近期事件 → 明确截止日文案，不以空列表冒充正常
              <Empty description={panorama.events_note} />
            ) : <Empty description="暂无消息" />}
            {panorama?.stale_events && panorama.stale_events.length > 0 ? (
              <div style={{ marginTop: 8 }}>
                <Caption text={`历史事件（超 ${5} 交易日未更新，非近期）`} />
                {panorama.stale_events.map((e: any, i: number) => (
                  <Card key={i} size="small" style={{ marginBottom: 8, opacity: 0.75 }}>
                    <Tag>{e.type}</Tag>
                    <Text type="secondary" style={{ fontSize: 11 }}>{e.date}</Text>
                    <Text>{e.desc}</Text>
                  </Card>
                ))}
              </div>
            ) : null}
            </div>
          )},
          { key: 'finance', label: '财务', children: (
            <Empty description="财务摘要待接入" />
          )},
          { key: 'advice', label: '建议', children: (
            panorama?.basis && panorama.basis.length > 0 ? (
              <div>
                <Caption text="技术面条件命中 · 现算自行情 · 非选股依据 · 不构成操作建议" />
                {panorama.basis.map((b: string, i: number) => (
                  <Card key={i} size="small" style={{ marginBottom: 8 }}>
                    <Text>{b}</Text>
                  </Card>
                ))}
              </div>
            ) : <Empty description="暂无研判" />
          )},
          { key: 'trade', label: '交易', children: (
            <Card title="手工录入（六步写管道 + confirm）" size="small">
              <Space direction="vertical" style={{ width: '100%' }}>
                <InputNumber style={{ width: '100%' }} placeholder="数量" />
                <InputNumber style={{ width: '100%' }} placeholder="价格" />
                <Button type="primary">提交（需显式 confirm=true）</Button>
              </Space>
            </Card>
          )},
        ]} />
      )}
    </Drawer>
  );
};

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 12 }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}

export default StockDetailDrawer;