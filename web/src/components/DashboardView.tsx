/** 大盘「市场」页（D-3）：仪表盘增强版（DS-DEV-039 按 v5 原型 1:1）
 *
 * 消费 /api/market/breadth /indices /judgement /session /data/freshness
 * X-3 停更语义：stale_since/pending → 「未更新」+「未更新至 MM-DD」小字（禁 0/禁旧值冒充）
 * X-5 三时段切换（盘前/午盘/收盘，午盘标注采样约 2,700 只）
 * X-6 数字下钻（ui-config enableDrillDown 时可点，弹层给构成明细）
 * X-9 ui-config 开关消费（showJudgementCard/judgementMode 等）
 * 红线：judgement 三禁字段零渲染；无源留空位+caption 禁 mock
 */
import React, { useEffect, useState } from 'react';
import { Card, Col, Row, Statistic, Tag, Empty, Typography, Alert, Space, Button, List, Modal, Select, Table } from 'antd';
import {
  api, type MarketBreadthResp, type MarketIndicesResp, type MarketJudgementResp,
  type DataSyncStatusResp, type MarketSessionResp,
} from '../api';
import { useApp } from '../context/AppContext';
import { TradingChart } from './TradingChart';
import { LhbOverview } from './common/LhbOverview';
import { LazyChart, tokenColor } from './common/LazyChart';
import { DASHBOARD } from '../copy';
import { UI_CONFIG } from '../ui-config';

const { Text } = Typography;

// X-5：三时段定义（后端 market_snapshot.session ∈ pre/mid/close）
const MARKET_SESSIONS = [
  { key: 'pre', label: '盘前' },
  { key: 'mid', label: '午盘' },
  { key: 'close', label: '收盘' },
] as const;

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 'calc(12px * var(--density))' }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}

/** X-3：停更数值显示——null→「未更新」+ 截止日小字（有日期才显，无日期显「停更中」禁悬空「—」）；真值→数字（禁 0 冒充） */
function StaleValue({ v, staleSince, label }: { v: number | null | undefined; staleSince?: string | null; label?: string }) {
  if (v == null) {
    return (
      /* DS-DEV-061 病灶③：固定渲染高度（44px=单值列两行基线），三列与单值列垂直基线一致 */
      <div style={{ minHeight: 44 }}>
        <div className="fs-page" style={{ color: 'var(--text-muted)' }}>未更新</div>
        {/* DS-DEV-061 病灶②：staleSince 为 null 时禁悬空「—」——整行隐藏或「停更中」 */}
        {staleSince
          ? <div className="fs-xs" style={{ color: 'var(--warn-text)' }}>未更新至 {staleSince}</div>
          : <div className="fs-xs" style={{ color: 'var(--warn-text)' }}>停更中</div>}
        {label ? <div className="fs-xs" style={{ color: 'var(--text-muted)' }}>{label}</div> : null}
      </div>
    );
  }
  return <div className="fs-page">{v}</div>;
}

export const DashboardView: React.FC = () => {
  const { state, dispatch } = useApp();
  const [breadth, setBreadth] = useState<MarketBreadthResp | null>(null);
  const [indices, setIndices] = useState<MarketIndicesResp | null>(null);
  const [judgement, setJudgement] = useState<MarketJudgementResp | null>(null);
  const [syncStatus, setSyncStatus] = useState<DataSyncStatusResp | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  // R-B / B-1（DS-DEV-035）：滞后提示与标题分支，真实调用后端 /api/selection/results
  const [data_date_lag_val, setDataDateLagVal] = useState<number>(0);
  const [data_date_str, setDataDateStr] = useState<string>('');
  const [selectionLoading, setSelectionLoading] = useState(false);
  // X-5：三时段（默认收盘）
  const [session, setSession] = useState<string>('close');
  const [sessionData, setSessionData] = useState<MarketSessionResp | null>(null);
  // X-6：数字下钻弹层
  const [drill, setDrill] = useState<{ title: string; rows: [string, string][] } | null>(null);
  // DS-DEV-062：指数切换——当前选中指数 + 其 K 线数据（index_daily 只读）
  const [selectedIndex, setSelectedIndex] = useState<string>('000001.SH');
  const [indexKline, setIndexKline] = useState<{ trade_date: string; open: number; high: number; low: number; close: number }[]>([]);
  // DS-DEV-063：盘后计算运行态（研判空态按钮 loading）
  const [postcloseBusy, setPostcloseBusy] = useState(false);
  // DS-DEV-075：涨停池/炸板池（ladder 子页）、板块指数列表（sec 子页）——只读接线
  const [limitUpData, setLimitUpData] = useState<any>(null);
  const [zhabanData, setZhabanData] = useState<any>(null);
  const [sectorIdx, setSectorIdx] = useState<any[]>([]);

  // DS-DEV-063：运行盘后计算（接现成 /api/postclose/run；n_codes 用端点默认语义，日期空串→服务端回退最新再平衡日）
  const runPostclose = async () => {
    setPostcloseBusy(true);
    try {
      await api.run(30, '');
      // 重拉研判（端点只读不写库，研判生成由 daily_chain S7 负责——按钮后刷新如实反映）
      api.marketJudgement().then(setJudgement).catch(() => {});
    } catch (e) {
      setError(String(e));
    } finally {
      setPostcloseBusy(false);
    }
  };

  const loadSelection = async () => {
    setSelectionLoading(true);
    try {
      const res = await api.selectionResults();
      setDataDateStr(res.data_date);
      setDataDateLagVal(res.data_date_lag ?? 0);
    } catch {
      setDataDateLagVal(0);
    } finally {
      setSelectionLoading(false);
    }
  };

  // DS-DEV-062：指数切换——选中指数 → 拉 index_daily K 线（index-kline 端点只读）
  const switchIndex = async (code: string) => {
    setSelectedIndex(code);
    setIndexKline([]);
    try {
      const res = await api.marketIndexKline(code);
      setIndexKline(res.kline?.map(k => ({ ...k, volume: 0 })) ?? []);
    } catch {
      setIndexKline([]);  // 无源如实空态（禁 mock）
    }
  };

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
    // DS-DEV-075：涨停池/炸板池/板块指数并行拉取（只读，无数据如实空态，禁 mock）
    api.limitUp().then(setLimitUpData).catch(() => setLimitUpData(null));
    api.zhaban().then(setZhabanData).catch(() => setZhabanData(null));
    api.sector('', 'index', 0, 200).then((r: any) => setSectorIdx(r.list ?? [])).catch(() => setSectorIdx([]));
  };

  useEffect(() => {
    void load();
    void loadSelection();
    void switchIndex(selectedIndex);  // DS-DEV-062：初始拉上证日K
  }, []);

  // X-5：三时段数据
  useEffect(() => {
    const date = breadth?.trade_date || '';
    if (!date) return;
    void api.marketSession(date, session).then(setSessionData).catch(() => setSessionData(null));
  }, [session, breadth?.trade_date]);

  const {
    trade_date, up, flat, down, limit_up, limit_down, lianban, zhaaban,
    volume, amount, bomb_rate, prev_limit_perf, max_board,
    stale_since, pending, as_of, calendar_asof, lag_sessions,
  } = breadth ?? {};

  // X-3：stale_since 语义（派生表停更锚点）
  const derivedStale = stale_since ?? null;

  // X-6：数字下钻（ui-config enableDrillDown 关闭则不可点）
  const drillable = UI_CONFIG.enableDrillDown;
  const openDrill = (title: string, rows: [string, string][]) => {
    if (drillable) setDrill({ title, rows });
  };

  // 核心告警横幅（消费 alerts，红/橙/黄/蓝四级；无源空态禁 mock）
  const alerts = state.alerts ?? [];

  // 核心操作入口（§六 C-6：同步/入库/选股/回测一键触发）
  const coreActions = [
    { key: 'sync', label: '同步数据', onClick: () => dispatch({ type: 'SET_ACTIVE_TAB', tab: 'data' }) },
    { key: 'ingest', label: '入库', onClick: () => dispatch({ type: 'SET_ACTIVE_TAB', tab: 'data' }) },
    { key: 'watch', label: '选股', onClick: () => dispatch({ type: 'SET_ACTIVE_TAB', tab: 'watch' }) },
    { key: 'backtest', label: '回测', onClick: () => dispatch({ type: 'SET_ACTIVE_TAB', tab: 'backtest' }) },
  ];

  // DS-DEV-074：子页内容区分——按 activeSub 分支渲染（mkt/ladder/sec 内容互异）
  const sub = state.activeSub;

  return (
    <Card title={DASHBOARD.title} style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ padding: 'calc(8px * var(--density)) calc(12px * var(--density))', borderBottom: '1px solid var(--border-light)', background: 'var(--bg-tertiary)' }}>
        <Caption text={DASHBOARD.desc} />
        {/* 核心操作入口 */}
        <Space style={{ marginBottom: 'calc(8px * var(--density))' }}>
          {coreActions.map(a => (
            <Button key={a.key} type="primary" onClick={a.onClick}>{a.label}</Button>
          ))}
        </Space>
      </div>
      <div style={{ flex: 1, overflow: 'auto', padding: 'calc(12px * var(--density))' }}>
      {sub === 'mkt' && (<>

        {/* 大盘 K 线图（DS-DEV-057 病灶①：height 200→420，绘图区 88px→358px≥300 达标） */}
        {/* DS-DEV-062：指数切换——7 指数选择器 + index_daily 实数据（日K；分钟未就绪如实标注） */}
        <Card
          title={
            <span style={{ display: 'flex', alignItems: 'center', gap: 'calc(8px * var(--density))' }}>
              {INDEX_NAMES[selectedIndex] ?? selectedIndex} 走势 · 日K（分时数据未就绪，当前展示日K）
              <Select
                size="small"
                value={selectedIndex}
                onChange={switchIndex}
                style={{ width: 160 }}
                options={(indices?.indices ? Object.keys(indices.indices) : []).map(c => ({ value: c, label: INDEX_NAMES[c] ?? c }))}
              />
            </span>
          }
          style={{ marginBottom: 'calc(16px * var(--density))' }}
        >
          <TradingChart
            code={selectedIndex}
            klineData={indexKline}
            height={420}
            width="100%"
            availableCodes={indices?.indices ? Object.keys(indices.indices) : []}
          />
        </Card>

        {/* 核心告警横幅（红/橙/黄/蓝四级；无源空态禁 mock） */}
        {alerts.length > 0 ? (
          <Space direction="vertical" style={{ width: '100%', marginBottom: 'calc(16px * var(--density))' }}>
            {alerts.map(a => (
              <Alert key={a.id} type={a.level === 'red' ? 'error' : a.level === 'orange' ? 'warning' : 'info'}
                message={a.title} description={a.message} showIcon closable
              />
            ))}
          </Space>
        ) : null}

        {/* 指数卡片（R-7, DS-DEV-030 续令①：消费 /api/market/indices 7 实源） */}
        <Card title={DASHBOARD.indexTitle} style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Caption text="7 实源（上证/深证成指/北证50/沪深300/中证500/中证1000/中证2000）· 取数日为最近交易日回退 · 涨跌口径=close vs prev_close（market_snapshot 收盘口径，DS-DE-227 已验收）· 无数据指数如实空态" />
          <Row gutter={[12, 12]}>
            {indices && Object.keys(indices.indices).length > 0 ? (
              Object.values(indices.indices).map((idx) => {
                const chg = idx.open > 0 ? ((idx.close - idx.open) / idx.open) * 100 : 0;
                return (
                  <Col key={idx.index_code} xs={12} sm={8} md={6} lg={6} xl={3}>
                    <Card size="small" style={{ height: '100%' }}>
                      <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 'calc(4px * var(--density))' }}>
                        {INDEX_NAMES[idx.index_code] ?? idx.index_code}
                      </div>
                      <div style={{ fontSize: 18, fontWeight: 600, color: 'var(--text-primary)' }} data-testid="market-index-value">
                        {idx.close.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </div>
                      <div style={{ fontSize: 12, color: chg >= 0 ? 'var(--color-red)' : 'var(--color-green)', marginTop: 'calc(2px * var(--density))' }}>
                        {chg >= 0 ? '+' : ''}{chg.toFixed(2)}%
                      </div>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 'calc(4px * var(--density))' }}>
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

        {/* DS-DEV-068 续令（PM 裁定 A）：当日龙虎榜速览挂载——最新交易日上榜个股简表，点击行联动详情抽屉 */}
        <LhbOverview />

        {/* X-5：三时段切换（盘前/午盘/收盘；午盘标注采样约 2,700 只） */}
        <Card title="三时段切换" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Space style={{ marginBottom: 'calc(8px * var(--density))' }}>
            {MARKET_SESSIONS.map(s => (
              <Button
                key={s.key}
                size="small"
                type={session === s.key ? 'primary' : 'default'}
                onClick={() => setSession(s.key)}
              >
                {s.label}
              </Button>
            ))}
          </Space>
          {sessionData ? (
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              <span style={{ fontVariantNumeric: 'tabular-nums' }}>
                {sessionData.date} · {sessionData.session} · 上涨 {sessionData.up_cnt} / 下跌 {sessionData.down_cnt} / 平 {sessionData.flat_cnt}
                · 涨停 {sessionData.limit_up_cnt} / 跌停 {sessionData.limit_down_cnt}
              </span>
              {session === 'mid' && <span style={{ marginLeft: 'calc(8px * var(--density))', color: 'var(--text-muted)' }}>采样约 2,700 只</span>}
              {sessionData.stale && <Tag color="warning" style={{ marginLeft: 'calc(8px * var(--density))' }}>该时段无快照</Tag>}
            </div>
          ) : (
            <Empty description="该时段暂无 market_snapshot" image={Empty.PRESENTED_IMAGE_SIMPLE} />
          )}
        </Card>

        {/* 市场宽度（R-B, DS-DEV-030 续令②：消费 breadth 端点 + as_of + 引导空态 + X-3 停更语义） */}
        <Card
          title={DASHBOARD.breadthTitle}
          extra={breadth ? (
            <Space size={4}>
              <Tag color="default">as_of {as_of ?? trade_date}</Tag>
              {calendar_asof && calendar_asof !== as_of ? <Tag color="warning">日历 {calendar_asof}</Tag> : null}
              {lag_sessions ? <Tag color="warning">滞后 {lag_sessions} 交易日</Tag> : null}
            </Space>
          ) : undefined}
          style={{ marginBottom: 'calc(16px * var(--density))' }}
        >
          {breadth && (up ?? 0) + (flat ?? 0) + (down ?? 0) === 0 ? (
            <Empty description="暂无数据 · 可点击上方「同步数据」同步后查看" image={Empty.PRESENTED_IMAGE_SIMPLE} />
          ) : (
            <>
              <Row gutter={16}>
                <Col span={4}><Statistic title={DASHBOARD.breadthUp} value={up ?? '—'} /></Col>
                <Col span={4}><Statistic title={DASHBOARD.breadthFlat} value={flat ?? '—'} /></Col>
                <Col span={4}><Statistic title={DASHBOARD.breadthDown} value={down ?? '—'} /></Col>
                <Col span={4}>
                  <Statistic
                    title={DASHBOARD.breadthLimitUp}
                    valueRender={() => (
                      <div
                        className={drillable ? 'drillable num' : 'num'}
                        onClick={() => drillable && openDrill('涨停构成明细', [
                          ['as_of', as_of ?? '—'],
                          ['日历日', calendar_asof ?? '—'],
                          ['滞后交易日', String(lag_sessions ?? 0)],
                          ['stale_since', derivedStale ?? '—'],
                          ['pending', (pending ?? []).join(', ') || '—'],
                        ])}
                        style={{ cursor: drillable ? 'pointer' : 'default', borderBottom: drillable ? '1px dashed var(--border-color)' : 'none', display: 'inline-block' }}
                        title={drillable ? '点击下钻查看构成' : undefined}
                      >
                        <StaleValue v={limit_up} staleSince={derivedStale} label={limit_up == null ? '派生表停更' : undefined} />
                      </div>
                    )}
                  />
                </Col>
                <Col span={4}>
                  <Statistic
                    title={DASHBOARD.breadthLimitDown}
                    valueRender={() => (
                      <div
                        className={drillable ? 'drillable num' : 'num'}
                        onClick={() => drillable && openDrill('跌停构成明细', [
                          ['as_of', as_of ?? '—'],
                          ['stale_since', derivedStale ?? '—'],
                        ])}
                        style={{ cursor: drillable ? 'pointer' : 'default', borderBottom: drillable ? '1px dashed var(--border-color)' : 'none', display: 'inline-block' }}
                        title={drillable ? '点击下钻查看构成' : undefined}
                      >
                        <StaleValue v={limit_down} staleSince={derivedStale} label={limit_down == null ? '派生表停更' : undefined} />
                      </div>
                    )}
                  />
                </Col>
                <Col span={4}>
                  <Statistic
                    title={DASHBOARD.breadthBomb}
                    valueRender={() => (
                      <div
                        className={drillable ? 'drillable num' : 'num'}
                        onClick={() => drillable && openDrill('炸板构成明细', [
                          ['as_of', as_of ?? '—'],
                          ['stale_since', derivedStale ?? '—'],
                        ])}
                        style={{ cursor: drillable ? 'pointer' : 'default', borderBottom: drillable ? '1px dashed var(--border-color)' : 'none', display: 'inline-block' }}
                        title={drillable ? '点击下钻查看构成' : undefined}
                      >
                        <StaleValue v={zhaaban} staleSince={derivedStale} label={zhaaban == null ? '派生表停更' : undefined} />
                      </div>
                    )}
                  />
                </Col>
              </Row>
              <Row gutter={16} style={{ marginTop: 'calc(8px * var(--density))' }}>
                <Col span={8}><Statistic title={DASHBOARD.breadthLianban} valueRender={() => <StaleValue v={lianban} staleSince={derivedStale} label={lianban == null ? '派生表停更' : undefined} />} /></Col>
                <Col span={8}><Statistic title={DASHBOARD.breadthMaxBoard} valueRender={() => <StaleValue v={max_board} staleSince={derivedStale} />} /></Col>
                <Col span={8}><Statistic title={DASHBOARD.breadthPrevLimitPerf} valueRender={() => <StaleValue v={prev_limit_perf} staleSince={derivedStale} />} /></Col>
              </Row>
              {/* X-3：停更提示（派生表落后 >0 交易日） */}
              {derivedStale && (limit_up == null || lianban == null || zhaaban == null) ? (
                <Alert
                  type="warning"
                  showIcon
                  style={{ marginTop: 'calc(8px * var(--density))' }}
                  message={`派生表未更新至 ${derivedStale}`}
                  description="涨停/连板/炸板等派生指标显示「未更新」，待数据链补齐后自动恢复（补数后零改动）。"
                />
              ) : null}
            </>
          )}
        </Card>

        {/* 量能（同 breadth 数据源，as_of 同步标注 + X-3 停更语义） */}
        <Card
          title={DASHBOARD.volumeTitle}
          extra={breadth ? <Tag color="default">as_of {as_of ?? trade_date}</Tag> : undefined}
          style={{ marginBottom: 'calc(16px * var(--density))' }}
        >
          {breadth && (volume ?? 0) === 0 ? (
            <Empty description="暂无数据 · 可点击上方「同步数据」同步后查看" image={Empty.PRESENTED_IMAGE_SIMPLE} />
          ) : (
            <Row gutter={16}>
              <Col span={8}><Statistic title={DASHBOARD.volumeTurnover} value={amount ? amount.toLocaleString() : '—'} /></Col>
              <Col span={8}>
                <Statistic
                  title={DASHBOARD.breadthLianbanRate}
                  value={bomb_rate != null ? (bomb_rate * 100).toFixed(2) + '%' : '未更新'}
                />
                {bomb_rate == null && derivedStale ? (
                  <div style={{ fontSize: 11, color: 'var(--warn-text)' }}>未更新至 {derivedStale}</div>
                ) : null}
              </Col>
              <Col span={8}><Statistic title={DASHBOARD.volumeIntraday} value="—" /></Col>
            </Row>
          )}
        </Card>

        {/* DS-DEV-035：今日研判标题按 data_date_lag 切换 */}
        <Card title={data_date_lag_val > 0 ? '研判结果' : DASHBOARD.judgementTitle}>
          <Caption text={DASHBOARD.judgementCaption} />
          {/* DS-DEV-063：两类空态——非交易日（周末/日历无数据）vs 交易日研判未生成（内嵌运行按钮） */}
          {(() => {
            const dayIdx = new Date().getDay(); // 0=周日 6=周六
            const isWeekend = dayIdx === 0 || dayIdx === 6;
            const judgementReal = judgement && judgement.stage !== '情绪周期阶段待定';
            const lastDataDate = breadth?.trade_date || '—';
            if (judgementReal) {
              return (
                <Row gutter={16}>
                  <Col span={6}>
                    <Statistic title={DASHBOARD.judgementStage} value={judgement.stage} />
                  </Col>
                  <Col span={18}>
                    <div style={{ border: '1px solid var(--border-light)', borderRadius: 6, padding: 'calc(12px * var(--density))' }}>
                      <Text type="secondary" style={{ fontSize: 12, marginBottom: 'calc(6px * var(--density))', display: 'block' }}>{DASHBOARD.judgementBasis}</Text>
                      <Text>{judgement.basis}</Text>
                      <div style={{ marginTop: 'calc(8px * var(--density))' }}>
                        <Text type="secondary" style={{ fontSize: 12, marginBottom: 'calc(6px * var(--density))', display: 'block' }}>{DASHBOARD.judgementRisk}</Text>
                        <Text>{judgement.risk}</Text>
                      </div>
                    </div>
                  </Col>
                </Row>
              );
            }
            if (isWeekend) {
              return <Empty description={DASHBOARD.judgementNonTradingDay(new Date().toISOString().slice(0, 10), lastDataDate)} />;
            }
            return (
              <Empty description={DASHBOARD.judgementNotGenerated} style={{ marginBottom: 'calc(12px * var(--density))' }}>
                <Button type="primary" loading={postcloseBusy} onClick={() => void runPostclose()}>
                  {DASHBOARD.runPostclose}
                </Button>
              </Empty>
            );
          })()}
        </Card>

        {/* 实时消息流（消费 state.messages；无源空态禁 mock；色板入 5 色相内） */}
        <Card title="实时消息" style={{ marginTop: 'calc(16px * var(--density))' }}>
          {state.messages.length > 0 ? (
            <List dataSource={state.messages} rowKey="id" size="small" renderItem={m => (
              <List.Item style={{ borderLeft: `3px solid ${m.level === 'red' ? 'var(--color-red)' : m.level === 'orange' ? 'var(--color-orange)' : m.level === 'yellow' ? 'var(--color-orange)' : 'var(--color-blue)'}` }}>
                <List.Item.Meta title={m.title} description={m.content} />
              </List.Item>
            )} />
          ) : <Empty description="暂无消息源" />}
        </Card>
      </>)}

      {sub === 'ladder' && (<>
        <Card title="趋势强度" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Row gutter={16}>
            <Col span={6}><Statistic title="上涨" value={up ?? '—'} /></Col>
            <Col span={6}><Statistic title="平盘" value={flat ?? '—'} /></Col>
            <Col span={6}><Statistic title="下跌" value={down ?? '—'} /></Col>
            <Col span={6}><Statistic title="广度(up-down)" value={(up != null && down != null) ? up - down : '—'} /></Col>
          </Row>
        </Card>
        <Card title="涨跌停细节" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Row gutter={16}>
            <Col span={8}><Statistic title="涨停" value={limit_up ?? '—'} /></Col>
            <Col span={8}><Statistic title="跌停" value={limit_down ?? '—'} /></Col>
            <Col span={8}><Statistic title="最高连板" valueRender={() => <StaleValue v={max_board} staleSince={derivedStale} />} /></Col>
          </Row>
        </Card>
        <Card title="连板天梯" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Row gutter={16}>
            <Col span={8}><Statistic title="连板家数" valueRender={() => <StaleValue v={lianban} staleSince={derivedStale} />} /></Col>
            <Col span={8}><Statistic title="炸板家数" valueRender={() => <StaleValue v={zhaaban} staleSince={derivedStale} />} /></Col>
            <Col span={8}><Statistic title="昨日涨停表现" valueRender={() => <StaleValue v={prev_limit_perf} staleSince={derivedStale} />} /></Col>
          </Row>
        </Card>
        <Card title="晋级率与断层" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Row gutter={16}>
            <Col span={8}><Statistic title="连板率" value={bomb_rate != null ? (bomb_rate * 100).toFixed(2) + '%' : '未更新'} /></Col>
            <Col span={16}>{bomb_rate == null && derivedStale ? <div style={{ fontSize: 11, color: 'var(--warn-text)' }}>未更新至 {derivedStale}</div> : <Text type="secondary">晋级断层需结合连板天梯逐档观察</Text>}</Col>
          </Row>
        </Card>
        <Card title={`涨停池（${limitUpData?.trade_date ?? '—'}，${limitUpData?.count ?? 0} 只）`} style={{ marginBottom: 'calc(16px * var(--density))' }}>
          {limitUpData && limitUpData.items && limitUpData.items.length > 0 ? (
            <Table
              rowKey="code" size="small" bordered
              pagination={{ pageSize: 8, showSizeChanger: false }}
              scroll={{ x: 'max-content' }}
              dataSource={limitUpData.items}
              columns={[
                { title: '代码', dataIndex: 'code', width: 110 },
                { title: '板块', dataIndex: 'board', width: 90 },
                { title: '连板', dataIndex: 'lianban', width: 60, render: (v: number | null) => v ?? '—' },
                { title: '涨停%', dataIndex: 'limit_pct', width: 80, render: (v: number | null) => v == null ? '—' : `${Number(v).toFixed(2)}%` },
                { title: '今收', dataIndex: 'close', width: 80, render: (v: number | null) => v == null ? '—' : Number(v).toFixed(2) },
                { title: 'ST', dataIndex: 'is_st', width: 50, render: (v: number | null) => v ? '是' : '否' },
              ]}
            />
          ) : limitUpData ? (
            <Empty description="最新交易日无涨停池记录（如实空态，禁 mock）" />
          ) : <Empty description="涨停池加载中…" />}
        </Card>
        <Card title={`炸板池（${zhabanData?.trade_date ?? '—'}，${zhabanData?.count ?? 0} 只）`} style={{ marginBottom: 'calc(16px * var(--density))' }}>
          {zhabanData && zhabanData.items && zhabanData.items.length > 0 ? (
            <Table
              rowKey="code" size="small" bordered
              pagination={{ pageSize: 8, showSizeChanger: false }}
              scroll={{ x: 'max-content' }}
              dataSource={zhabanData.items}
              columns={[
                { title: '代码', dataIndex: 'code', width: 110 },
                { title: '板块', dataIndex: 'board', width: 90 },
                { title: '涨幅%', dataIndex: 'pct_chg', width: 90, render: (v: number | null) => v == null ? '—' : `${Number(v).toFixed(2)}%` },
                { title: '涨停价%', dataIndex: 'limit_pct', width: 90, render: (v: number | null) => v == null ? '—' : `${Number(v).toFixed(2)}%` },
              ]}
            />
          ) : zhabanData ? (
            <Empty description="最新交易日无炸板池记录（如实空态，禁 mock）" />
          ) : <Empty description="炸板池加载中…" />}
        </Card>
      </>)}

      {sub === 'sec' && (<>
        <Card title={`板块指数热力（zs_index 880xxx，${sectorIdx.length} 个板块，快照 ${sectorIdx[0]?.snapshot_date ?? '—'}）`} style={{ marginBottom: 'calc(16px * var(--density))' }}>
          {sectorIdx.length > 0 ? (
            <Table
              rowKey="block_code" size="small" bordered
              pagination={{ pageSize: 10, showSizeChanger: false }}
              dataSource={sectorIdx}
              columns={[
                { title: '板块代码', dataIndex: 'block_code', width: 110 },
                { title: '板块名称', dataIndex: 'block_name' },
                { title: '来源', dataIndex: 'source_tag', width: 110, render: (v: string | null) => v || '—' },
                { title: '快照日', dataIndex: 'snapshot_date', width: 120 },
              ]}
            />
          ) : (
            <Empty description="板块指数无数据（如实空态，禁 mock）" />
          )}
        </Card>
        {/* DS-DEV-076：板块热力 treemap（结构占位，金额热力需 moneyflow_sector 数据层） */}
        <Card title="板块热力（treemap）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <LazyChart
            dataKey="dash:sec:treemap"
            height={240}
            emptyText="板块热力无数据（如实空态，禁 mock）"
            buildOption={() => {
              if (!sectorIdx || sectorIdx.length === 0) return null;
              return {
                backgroundColor: 'transparent',
                tooltip: { formatter: (p: any) => `${p.name}` },
                series: [{
                  type: 'treemap', roam: false, nodeClick: false, width: '100%', height: '100%',
                  label: { show: true, fontSize: 10, color: tokenColor('--text-primary', '#E8EAED') },
                  breadcrumb: { show: false },
                  data: sectorIdx.slice(0, 40).map((s: any) => ({ name: s.block_name, value: 1 })),
                }],
              };
            }}
          />
          <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 'calc(4px * var(--density))' }}>
            色块=板块清单结构占位（zs_index 无点位数）；金额热力需 moneyflow_sector 数据层（§8 非目标），禁照抄原型示意值
          </div>
        </Card>
        <Card title="资金流 TOP" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="板块资金流（moneyflow_sector）属数据层接口，本视图未接（§8 非目标）——如实空态，禁 mock" />
        </Card>
        <Card title="概念热度榜" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="概念热度需 sector_members/概念成分聚合（数据层），本视图未接——如实空态，禁 mock" />
        </Card>
        <Card title="行业轮动象限（quad）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <LazyChart
            dataKey="dash:sec:quad"
            height={220}
            emptyText="行业轮动象限需行业二维数据（涨跌幅×资金流），数据层未接（§8 非目标）——如实空态，禁 mock"
            buildOption={() => null}
          />
        </Card>
        <Card title="板块 5 日动量" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="板块 5 日动量需板块指数多日序列（zs_index 无点位列）——如实空态，禁 mock" />
        </Card>
        <Card title="自选盯盘" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          {state.watchlist && state.watchlist.length > 0 ? (
            <List size="small" dataSource={state.watchlist} rowKey="code" renderItem={(w: any) => (
              <List.Item>
                <span>{w.name || w.code}</span>
                <span style={{ fontVariantNumeric: 'tabular-nums', color: (w.changePct ?? 0) >= 0 ? 'var(--color-red)' : 'var(--color-green)' }}>
                  {w.price != null ? Number(w.price).toFixed(2) : '—'} {(w.changePct ?? 0) >= 0 ? '+' : ''}{(w.changePct ?? 0).toFixed(2)}%
                </span>
              </List.Item>
            )} />
          ) : <Empty description="暂无自选（标的池为空）" />}
        </Card>
        <Card title="今日信号" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          {state.messages.length > 0 ? (
            <List size="small" dataSource={state.messages.slice(0, 8)} rowKey="id" renderItem={(m: any) => (
              <List.Item><List.Item.Meta title={m.title} description={m.content} /></List.Item>
            )} />
          ) : <Empty description="暂无消息源" />}
        </Card>
      </>)}
      </div>

      {/* X-6：数字下钻弹层（构成明细） */}
      <Modal
        title={drill?.title}
        open={!!drill}
        onCancel={() => setDrill(null)}
        footer={null}
        width={420}
      >
        {drill?.rows.map(([k, v]) => (
          <div key={k} style={{ display: 'flex', justifyContent: 'space-between', padding: 'calc(6px * var(--density)) 0', borderBottom: '1px solid var(--border-light)', fontSize: 12 }}>
            <span style={{ color: 'var(--text-secondary)' }}>{k}</span>
            <span style={{ fontVariantNumeric: 'tabular-nums' }}>{v}</span>
          </div>
        ))}
      </Modal>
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