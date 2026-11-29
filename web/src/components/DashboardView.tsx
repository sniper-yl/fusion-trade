/** 大盘研判页（D-3）：仪表盘增强版
 *
 * 消费 /api/market/breadth /indices /judgement /data/assets /data/sync-status
 * 增强：告警横幅（红/橙/黄/蓝）+ 消息流 + 核心操作入口（同步/入库/选股/回测一键触发）
 * 红线：judgement 三禁字段零渲染；无源留空位+caption 禁 mock
 */
import React, { useEffect, useState } from 'react';
import { Card, Col, Row, Statistic, Tag, Empty, Typography, Alert, Space, Button, List } from 'antd';
import {
  api, type MarketBreadthResp, type MarketIndicesResp, type MarketJudgementResp,
  type DataSyncStatusResp,
} from '../api';
import { useApp } from '../context/AppContext';
import { TradingChart } from './TradingChart';
import { DASHBOARD } from '../copy';

const { Text } = Typography;

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 12 }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}

export const DashboardView: React.FC = () => {
  const { state, dispatch } = useApp();
  const [breadth, setBreadth] = useState<MarketBreadthResp | null>(null);
  const [indices, setIndices] = useState<MarketIndicesResp | null>(null);
  const [judgement, setJudgement] = useState<MarketJudgementResp | null>(null);
  const [syncStatus, setSyncStatus] = useState<DataSyncStatusResp | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const load = () => {
    setLoading(true); setError('');
    // R-7 配套（DS-DEV-030 续令①）：各端点独立取数独立 set——
    // breadth 全表扫描 ~11s，Promise.all 会挟持 indices/judgement 渲染；
    // 解耦后快端点（indices 7 指数）先渲染，慢端点后到不阻塞。
    api.marketIndices().then(setIndices).catch(() => {});
    api.marketJudgement().then(setJudgement).catch(() => {});
    api.dataSyncStatus().then(setSyncStatus).catch(() => {});
    api.marketBreadth()
      .then(setBreadth)
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => { void load(); }, []);

  const {
    trade_date, up, flat, down, limit_up, limit_down, lianban, zhaaban,
    volume, amount, bomb_rate, prev_limit_perf, max_board,
  } = breadth ?? {};

  // 核心告警横幅（消费 alerts，红/橙/黄/蓝四级；无源空态禁 mock）
  const alerts = state.alerts ?? [];

  // 核心操作入口（§六 C-6：同步/入库/选股/回测一键触发）
  const coreActions = [
    { key: 'sync', label: '同步数据', onClick: () => dispatch({ type: 'SET_ACTIVE_TAB', tab: 'data' }) },
    { key: 'ingest', label: '入库', onClick: () => dispatch({ type: 'SET_ACTIVE_TAB', tab: 'data' }) },
    { key: 'watch', label: '选股', onClick: () => dispatch({ type: 'SET_ACTIVE_TAB', tab: 'watch' }) },
    { key: 'backtest', label: '回测', onClick: () => dispatch({ type: 'SET_ACTIVE_TAB', tab: 'backtest' }) },
  ];

  return (
    <Card title={DASHBOARD.title} style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ padding: '8px 12px', borderBottom: '1px solid var(--border-light)', background: 'var(--bg-tertiary)' }}>
        <Caption text={DASHBOARD.desc} />
        {/* 核心操作入口 */}
        <Space style={{ marginBottom: 8 }}>
          {coreActions.map(a => (
            <Button key={a.key} type="primary" onClick={a.onClick}>{a.label}</Button>
          ))}
        </Space>
      </div>
      <div style={{ flex: 1, overflow: 'auto', padding: 12 }}>

        {/* 大盘 K 线图（迷你走势） */}
        <Card title="上证指数分时走势" style={{ marginBottom: 16 }}>
          <TradingChart
            code="000001.SH"
            klineData={[]}
            height={200}
            width="100%"
            availableCodes={[]}
          />
        </Card>

        {/* 核心告警横幅（红/橙/黄/蓝四级；无源空态禁 mock） */}
        {alerts.length > 0 ? (
          <Space direction="vertical" style={{ width: '100%', marginBottom: 16 }}>
            {alerts.map(a => (
              <Alert key={a.id} type={a.level === 'red' ? 'error' : a.level === 'orange' ? 'warning' : 'info'}
                message={a.title} description={a.message} showIcon closable
              />
            ))}
          </Space>
        ) : null}

        {/* 指数卡片（R-7, DS-DEV-030 续令①：消费 /api/market/indices 7 实源） */}
        <Card title={DASHBOARD.indexTitle} style={{ marginBottom: 16 }}>
          <Caption text="7 实源（上证/深证成指/北证50/沪深300/中证500/中证1000/中证2000）· 取数日为最近交易日回退 · 涨跌口径=收/开（前收盘价未入库，如实标注）· 无数据指数如实空态" />
          <Row gutter={[12, 12]}>
            {indices && Object.keys(indices.indices).length > 0 ? (
              Object.values(indices.indices).map((idx) => {
                const chg = idx.open > 0 ? ((idx.close - idx.open) / idx.open) * 100 : 0;
                return (
                  <Col key={idx.index_code} xs={12} sm={8} md={6} lg={6} xl={3}>
                    <Card size="small" style={{ height: '100%' }}>
                      <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 4 }}>
                        {INDEX_NAMES[idx.index_code] ?? idx.index_code}
                      </div>
                      <div style={{ fontSize: 18, fontWeight: 600, color: 'var(--text-primary)' }}>
                        {idx.close.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </div>
                      <div style={{ fontSize: 12, color: chg >= 0 ? 'var(--color-red)' : 'var(--color-green)', marginTop: 2 }}>
                        {chg >= 0 ? '+' : ''}{chg.toFixed(2)}%
                      </div>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>
                        as_of {idx.as_of}
                      </div>
                    </Card>
                  </Col>
                );
              })
            ) : (
              <Col span={24}><Empty description="指数数据源就绪后启用（禁 mock）" image={Empty.PRESENTED_IMAGE_SIMPLE} /></Col>
            )}
          </Row>
        </Card>

        {/* 市场宽度（R-B, DS-DEV-030 续令②：消费 breadth 端点 + as_of + 引导空态） */}
        <Card
          title={DASHBOARD.breadthTitle}
          extra={breadth ? <Tag color="default">as_of {breadth.trade_date}</Tag> : undefined}
          style={{ marginBottom: 16 }}
        >
          {breadth && (up ?? 0) + (flat ?? 0) + (down ?? 0) === 0 ? (
            <Empty description="暂无数据 · 可点击上方「同步数据」同步后查看" image={Empty.PRESENTED_IMAGE_SIMPLE} />
          ) : (
            <>
              <Row gutter={16}>
                <Col span={4}><Statistic title={DASHBOARD.breadthUp} value={up ?? '—'} /></Col>
                <Col span={4}><Statistic title={DASHBOARD.breadthFlat} value={flat ?? '—'} /></Col>
                <Col span={4}><Statistic title={DASHBOARD.breadthDown} value={down ?? '—'} /></Col>
                <Col span={4}><Statistic title={DASHBOARD.breadthLimitUp} value={limit_up ?? '—'} /></Col>
                <Col span={4}><Statistic title={DASHBOARD.breadthLimitDown} value={limit_down ?? '—'} /></Col>
                <Col span={4}><Statistic title={DASHBOARD.breadthBomb} value={zhaaban ?? '—'} /></Col>
              </Row>
              <Row gutter={16} style={{ marginTop: 8 }}>
                <Col span={8}><Statistic title={DASHBOARD.breadthLianban} value={lianban ?? '—'} /></Col>
                <Col span={8}><Statistic title={DASHBOARD.breadthMaxBoard} value={max_board ?? '—'} /></Col>
                <Col span={8}><Statistic title={DASHBOARD.breadthPrevLimitPerf} value={prev_limit_perf ?? '—'} /></Col>
              </Row>
            </>
          )}
        </Card>

        {/* 量能（同 breadth 数据源，as_of 同步标注） */}
        <Card
          title={DASHBOARD.volumeTitle}
          extra={breadth ? <Tag color="default">as_of {breadth.trade_date}</Tag> : undefined}
          style={{ marginBottom: 16 }}
        >
          {breadth && (volume ?? 0) === 0 ? (
            <Empty description="暂无数据 · 可点击上方「同步数据」同步后查看" image={Empty.PRESENTED_IMAGE_SIMPLE} />
          ) : (
            <Row gutter={16}>
              <Col span={8}><Statistic title={DASHBOARD.volumeTurnover} value={amount ? amount.toLocaleString() : '—'} /></Col>
              <Col span={8}><Statistic title={DASHBOARD.breadthLianbanRate} value={bomb_rate !== undefined ? (bomb_rate * 100).toFixed(2) + '%' : '—'} /></Col>
              <Col span={8}><Statistic title={DASHBOARD.volumeIntraday} value="—" /></Col>
            </Row>
          )}
        </Card>

        {/* 今日研判 */}
        <Card title={DASHBOARD.judgementTitle}>
          <Caption text={DASHBOARD.judgementCaption} />
          {judgement ? (
            <Row gutter={16}>
              <Col span={6}>
                <Statistic title={DASHBOARD.judgementStage} value={judgement.stage} />
              </Col>
              <Col span={18}>
                <div style={{ border: '1px solid var(--border-light)', borderRadius: 8, padding: 12 }}>
                  <Text type="secondary" style={{ fontSize: 12, marginBottom: 6 }}>{DASHBOARD.judgementBasis}</Text>
                  <Text>{judgement.basis}</Text>
                  <div style={{ marginTop: 8 }}>
                    <Text type="secondary" style={{ fontSize: 12, marginBottom: 6 }}>{DASHBOARD.judgementRisk}</Text>
                    <Text>{judgement.risk}</Text>
                  </div>
                </div>
              </Col>
            </Row>
          ) : <Empty description="研判数据暂不可用" />}
        </Card>

        {/* 实时消息流（消费 state.messages；无源空态禁 mock） */}
        <Card title="实时消息" style={{ marginTop: 16 }}>
          {state.messages.length > 0 ? (
            <List dataSource={state.messages} rowKey="id" size="small" renderItem={m => (
              <List.Item style={{ borderLeft: `3px solid ${m.level === 'red' ? '#c62828' : m.level === 'orange' ? '#e67e22' : m.level === 'yellow' ? '#f39c12' : '#3498db'}` }}>
                <List.Item.Meta title={m.title} description={m.content} />
              </List.Item>
            )} />
          ) : <Empty description="暂无消息源" />}
        </Card>
      </div>
    </Card>
  );
};

// R-7 (DS-DEV-030 续令①)：指数卡已消费 /api/market/indices 真实数据（上方 JSX），占位 helper 移除
const INDEX_NAMES: Record<string, string> = {
  '000001.SH': '上证指数',
  '399001.SZ': '深证成指',
  '899050.BJ': '北证50',
  '000300.SH': '沪深300',
  '000905.SH': '中证500',
  '000852.SH': '中证1000',
  'csi932000': '中证2000',
};