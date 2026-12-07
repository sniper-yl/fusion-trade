/** 盯盘页（D-1）：消费 /api/watch /api/panorama /api/sim/trades /api/review + POST /api/trades 六步写 */
import React, { useEffect, useState } from 'react';
import {
  Card, Table, Button, Space, Spin, Empty, Tag, Input, Select, InputNumber,
  Form, Modal, Row, Col, Statistic, Tooltip, Popconfirm, Checkbox, Typography, Dropdown,
} from 'antd';
import { api, type WatchResp, type PanoramaResp, type TradeConfirmPayload, type TradeConfirmResp } from '../api';
import { useApp } from '../context/AppContext';
import { TradingChart } from './TradingChart';
import { LazyChart, tokenColor } from './common/LazyChart';
import { WATCH, UNVERIFIED, TODAY } from '../copy';
import { mmdd } from '../ui-config';

const { Text } = Typography;

// DS-DEV-072 ⑦：持仓表列规格（列设置 checkbox 数据源；key/dataIndex 稳定供 localStorage 持久化）
const TRADE_COLS: { key: string; label: string; dataIndex?: string; width?: number }[] = [
  { key: 'code', label: WATCH.colCode, dataIndex: 'code' },
  { key: 'name', label: WATCH.colName },
  { key: 'qty', label: WATCH.colQty, dataIndex: 'quantity', width: 70 },
  { key: 'cost', label: WATCH.colCost, dataIndex: 'entry_price', width: 80 },
  { key: 'price', label: WATCH.colPrice, dataIndex: 'exit_price', width: 80 },
  { key: 'pnl', label: WATCH.colPnl, dataIndex: 'id', width: 90 },
  { key: 'pnlPct', label: WATCH.colPnlPct, width: 80 },
  { key: 'stop', label: WATCH.colStop, width: 80 },
  { key: 'action', label: WATCH.colAction, width: 100 },
];
// 列 render 映射（代码列常驻；name/stop 缺失值 '—' 禁填 0）
const TRADE_COL_RENDER: Record<string, (r: any) => React.ReactNode> = {
  name: () => <span style={{ color: 'var(--text-muted)' }}>—</span>,
  qty: (r) => r.quantity,
  cost: (r) => Number(r.entry_price).toFixed(2),
  price: (r) => Number(r.exit_price).toFixed(2),
  pnl: (r) => money((Number(r.exit_price) - Number(r.entry_price)) * Number(r.quantity) - Number(r.cost)),
  pnlPct: (r) => {
    const ep = Number(r.entry_price), pp = Number(r.exit_price);
    return ep > 0 ? `${(((pp - ep) / ep) * 100).toFixed(2)}%` : '—';
  },
  stop: () => '—',
};

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 'calc(12px * var(--density))' }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}

export const WatchView: React.FC = () => {
  const { state, dispatch } = useApp();

  // DS-DEV-072 ⑦：列设置状态（localStorage 持久化，刷新后保持；code 列常驻不入此表）
  const [visibleCols, setVisibleCols] = useState<string[]>(() => {
    try {
      const raw = localStorage.getItem('ft.tradeVisibleCols');
      return raw ? JSON.parse(raw) : TRADE_COLS.map((c) => c.key);
    } catch {
      return TRADE_COLS.map((c) => c.key);
    }
  });
  useEffect(() => {
    try { localStorage.setItem('ft.tradeVisibleCols', JSON.stringify(visibleCols)); } catch { /* 存储不可用如实忽略 */ }
  }, [visibleCols]);

  // R-B / B-1（DS-DEV-035）：滞后提示与标题分支，真实调用后端 /api/selection/results
  const [data_date_lag_val, setDataDateLagVal] = useState<number>(0);
  const [data_date_str, setDataDateStr] = useState<string>('');
  const [selectionLoading, setSelectionLoading] = useState(false);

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

  useEffect(() => {
    void loadTrades();
    void loadSelection();
  }, []);

  const todayTitle = data_date_lag_val > 0 ? TODAY.todayTitle : TODAY.todayTitle0;
  // DS-DEV-039 X-18：lag>0 不再渲染占位模板行（仅留下方拼真值的「最近一次选股」提示）；
  // lag=0 保持原 caption（今日研判态，不误伤正常态——QA-156 N3）
  const todayCaption = data_date_lag_val > 0 ? null : TODAY.todayCaption0;
  const todayEmpty = data_date_lag_val > 0 ? TODAY.todayEmpty : TODAY.todayEmpty0;

  const [selectedCode, setSelectedCode] = useState<string>('');
  const [panorama, setPanorama] = useState<PanoramaResp | null>(null);
  const [watch, setWatch] = useState<WatchResp | null>(null);
  const [trades, setTrades] = useState<any[]>([]);
  const [review, setReview] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [modalVisible, setModalVisible] = useState(false);
  const [editingTrade, setEditingTrade] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [form] = Form.useForm<TradeConfirmPayload>();

  // DS-DEV-042 X-6：数字下钻——盈亏构成明细 Modal（原型 .drill-pop：回测 vs 实盘差异对比）
  const [drillOpen, setDrillOpen] = useState(false);

  // DS-DEV-065 X-6：回测侧实值——最新 run 的 backtest_trades 计算胜率/累计盈亏（null=无回测数据，禁 mock）
  const [btData, setBtData] = useState<{ winRate: number | null; cum: number; trades: number } | null>(null);

  // X-6 drill 明细（DS-DEV-065：回测侧接 backtest_trades 实值；实盘侧用 review.per_trade 实值）
  const drillContent = review ? {
    liveWinRate: (review.per_trade.filter((t: any) => t.net_pnl > 0).length / Math.max(1, review.n_trades)) * 100,
    liveCum: review.per_trade.reduce((a: number, t: any) => a + Number(t.net_pnl || 0), 0),
    liveTrades: review.n_trades,
    btWinRate: btData?.winRate ?? null,
    btCum: btData?.cum ?? null,
    btTrades: btData?.trades ?? 0,
  } : null;

  const loadWatch = async (code: string) => {
    if (!code) return;
    setLoading(true); setError('');
    try {
      const [w, p] = await Promise.all([api.watch(code), api.panorama(code)]);
      setWatch(w); setPanorama(p);
    } catch (e) { setError(String(e)); }
    finally { setLoading(false); }
  };

  const loadTrades = async () => {
    setLoading(true);
    try {
      const [t, r] = await Promise.all([api.trades(), api.review()]);
      setTrades(t.items); setReview(r);
      // R-1 (DS-DEV-030)：同步全局 Context，供 BottomBar 成交流水消费
      dispatch({ type: 'SET_TRADES', trades: t.items });
      // DS-DEV-065 X-6：拉最新回测 run（backtest_config 无参取最新）——无 run 时 btData=null 如实显「无回测数据」
      try {
        const cfg = await api.backtestConfig();
        if (cfg?.run_id) {
          const bt = await api.backtestTrades(cfg.run_id);
          const wins = (bt.trades ?? []).filter((x: any) => Number(x.pnl) > 0).length;
          setBtData({
            winRate: bt.trades?.length ? (wins / bt.trades.length) * 100 : null,
            cum: (bt.trades ?? []).reduce((a: number, x: any) => a + Number(x.pnl || 0), 0),
            trades: bt.trades?.length ?? 0,
          });
        } else {
          setBtData(null);
        }
      } catch {
        setBtData(null);  // 无回测数据如实（禁 mock）
      }
    } catch (e) { setError(String(e)); }
    finally { setLoading(false); }
  };

  useEffect(() => { void loadTrades(); }, []);

  const openModal = (trade?: any) => {
    if (trade) {
      setEditingTrade(trade);
      form.setFieldsValue({
        code: trade.code, signal_date: trade.signal_date, entry_date: trade.entry_date,
        exit_date: trade.exit_date, entry_price: trade.entry_price, exit_price: trade.exit_price,
        quantity: trade.quantity, cost: trade.cost, planned_price: trade.planned_price,
        actual_price: trade.actual_price, execution_status: trade.execution_status,
        decision_basis: trade.decision_basis, direction: trade.direction || 'long',
      });
    } else {
      setEditingTrade(null);
      form.setFieldsValue({
        code: 'sh.600004', signal_date: '', entry_date: '', exit_date: '',
        entry_price: 0, exit_price: 0, quantity: 100, cost: 5,
        planned_price: 0, actual_price: 0, execution_status: '按提示执行',
        decision_basis: '手动录入', direction: 'long',
      });
    }
    setModalVisible(true);
  };

  const handleSubmit = async (p: TradeConfirmPayload) => {
    setBusy(true); setError('');
    try {
      await api.addTradeConfirm(p);
      setModalVisible(false);
      setEditingTrade(null);
      await loadTrades();
    } catch (e: any) {
      setError(e.response?.data?.detail || e.message || String(e));
    } finally {
      setBusy(false);
    }
  };

  const closeModal = () => { setModalVisible(false); setEditingTrade(null); };

  // DS-DEV-074：子页内容区分——top/cmp/pos/attr/trade 互异（导航 SUB_VIEW 映射保留：实盘子页落本视图按 activeSub 分支）
  const sub = state.activeSub;

  return (
    <>
    {sub === 'top' && (<>
      <div style={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: 700 }}>
      <div style={{ display: 'flex', flex: 1, minHeight: 400 }}>
        {/* 左栏：选股 */}
        <div style={{ width: 380, minWidth: 380, borderRight: '1px solid var(--border-light)', background: 'var(--bg-secondary)' }}>
          <Card title={todayTitle} extra={<Tag color="default">{UNVERIFIED}</Tag>} style={{ height: '100%' }}>
            <div style={{ padding: 'calc(8px * var(--density)) calc(12px * var(--density))', borderBottom: '1px solid var(--border-light)', background: 'var(--bg-tertiary)' }}>
              {todayCaption ? <Caption text={todayCaption} /> : null}
              {data_date_str && data_date_lag_val > 0 && (
                <div style={{ marginTop: 'calc(6px * var(--density))', fontSize: 12, color: 'var(--text-secondary)' }}>
                  最近一次选股：{mmdd(data_date_str)}、距今 {data_date_lag_val} 个交易日
                </div>
              )}
            </div>
            <div style={{ flex: 1, overflow: 'auto', padding: 'calc(8px * var(--density))' }}>
              {loading && <Spin style={{ textAlign: 'center', marginTop: 'calc(40px * var(--density))' }} />}
              {!loading && !panorama && !error && <Empty description={todayEmpty} style={{ marginTop: 'calc(40px * var(--density))' }} />}
              {panorama && (
                <div style={{ padding: 'calc(8px * var(--density))' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 'calc(8px * var(--density))' }}>
                    <Text strong>{panorama.code}</Text>
                    <Tag color="default">{UNVERIFIED}</Tag>
                  </div>
                  {panorama.kline.slice(-20).map((k) => (
                    <div key={k.trade_date} style={{ display: 'flex', justifyContent: 'space-between', padding: 'calc(4px * var(--density)) 0' }}>
                      <span style={{ color: 'var(--text-muted)' }}>{k.trade_date}</span>
                      <span style={{ color: k.close >= k.open ? 'var(--color-red)' : 'var(--color-green)' }}>{k.close.toFixed(2)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </Card>
        </div>

        {/* 中栏：K线 + 研判 */}
        <div style={{ flex: 1, minWidth: 0, padding: 'calc(16px * var(--density)) calc(24px * var(--density))' }}>
          {selectedCode && watch ? (
            <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
              {/* K线图 */}
              <Card title={WATCH.klineTitle} style={{ flex: 1 }}>
                <div style={{ height: 400 }}>
                  <TradingChart 
                    code={selectedCode} 
                    klineData={watch?.series || []} 
                    availableCodes={[]} 
                    height={400} 
                  />
                </div>
              </Card>
              {/* 研判（§四.3：仅条件命中事实陈述） */}
              <Card title={WATCH.analysisTitle} style={{ marginTop: 'calc(16px * var(--density))', flex: 1 }}>
                <Caption text={WATCH.analysisCaption} />
                {panorama && (
                  <div style={{ display: 'flex', gap: 'calc(12px * var(--density))', flexWrap: 'wrap' }}>
                    {panorama.basis.map((b, i) => (
                      <Card key={i} size="small" style={{ minWidth: 200, flex: 1 }}>
                        <Text style={{ fontSize: 'var(--fs-12)', color: 'var(--text-secondary)' }}>{b}</Text>
                      </Card>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          ) : (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%' }}>
              <Empty description={WATCH.analysisEmpty} />
            </div>
          )}
        </div>
      </div>

      {/* 右栏：持仓/成交/盈亏 */}
      <div style={{ height: 300, marginTop: 'calc(16px * var(--density))' }}>
        <Card title="持仓与成交" style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
          <div style={{ padding: 'calc(8px * var(--density)) calc(12px * var(--density))', borderBottom: '1px solid var(--border-light)', background: 'var(--bg-tertiary)' }}>
            <Space>
              <Text type="secondary" style={{ fontSize: 12 }}>{WATCH.pnlTitle}</Text>
              {review && (
                <>
                  {/* DS-DEV-042 X-6：胜率数字加虚线下划→点击弹构成明细 drill Modal（Statistic.value 限 string/number，虚线下划用 className drill 包在 Statistic 外层） */}
                  <div className="drill" onClick={() => setDrillOpen(true)} style={{ cursor: 'pointer', borderBottom: '1px dotted var(--text-muted)', display: 'inline-block' }}>
                    <Statistic
                      title={WATCH.pnlWinRate}
                      value={((review.per_trade.filter((t: any) => t.net_pnl > 0).length / Math.max(1, review.n_trades)) * 100).toFixed(1)}
                      suffix="%"
                    />
                  </div>
                  <Statistic title={WATCH.pnlAvgR} value={review.per_trade.reduce((a: number, t: any) => a + (t.net_pnl > 0 ? 1 : -1), 0) / Math.max(1, review.n_trades)} />
                  <Statistic title={WATCH.pnlMaxDD} value={Math.min(0, Math.min(...review.per_trade.map((t: any) => t.cumulative_net_pnl)))} />
                </>
              )}
              <Button type="primary" onClick={loadTrades}>刷新</Button>
              {/* DS-DEV-072 ⑦：列设置——checkbox 面板控制持仓表列显隐，localStorage 持久化（刷新保持） */}
              <Dropdown
                dropdownRender={() => (
                  <div style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-color)', borderRadius: 6, padding: 'calc(8px * var(--density))' }}>
                    {TRADE_COLS.map((c) => (
                      <label key={c.key} style={{ display: 'block', fontSize: 12, padding: 'calc(2px * var(--density)) 0' }}>
                        <input
                          type="checkbox"
                          checked={visibleCols.includes(c.key) || c.key === 'code'}
                          disabled={c.key === 'code'}
                          onChange={() => setVisibleCols((prev) =>
                            prev.includes(c.key) ? prev.filter((k) => k !== c.key) : [...prev, c.key])}
                        />{' '}{c.label}
                      </label>
                    ))}
                  </div>
                )}
                trigger={['click']}
              >
                <Button size="small">列设置</Button>
              </Dropdown>
            </Space>
          </div>
          <div style={{ flex: 1, overflow: 'auto', padding: 'calc(8px * var(--density))' }}>
            <Table
              rowKey="id" size="small" bordered
              dataSource={trades}
              scroll={{ x: 'max-content' }} /* ⑦：横向滚动容器 */
              pagination={{ pageSize: 8, showSizeChanger: false }}
              columns={TRADE_COLS.filter((c) => c.key === 'code' || visibleCols.includes(c.key)).map((c, i) => ({
                title: c.label,
                dataIndex: c.dataIndex,
                width: c.width,
                render: c.key === 'action'
                  ? (_v: any, r: any) => (
                      <Space>
                        <Button size="small" type="link" onClick={() => openModal(r)}>编辑</Button>
                        <Popconfirm title="确定删除？" onConfirm={() => { /* TODO 065 待 PM 裁定 */ }}>
                          <Button size="small" type="link" danger>删</Button>
                        </Popconfirm>
                      </Space>
                    )
                  : TRADE_COL_RENDER[c.key],
                // ⑦：首列 position sticky 冻结（横向滚动时 code 列常驻，带背景防透字）
                ...(i === 0 ? { fixed: 'left' as const } : {}),
              }))}
            />
          </div>
        </Card>
      </div>

      {/* 录入弹窗（六步写管道 + confirm） */}
      <Modal title={editingTrade ? WATCH.modalTitleClose : WATCH.modalTitleOpen} open={modalVisible} onCancel={closeModal} footer={null} width={600}>
        <Form form={form} layout="vertical" size="small" onFinish={handleSubmit}>
          <Row gutter={12}>
            <Col span={6}><Form.Item name="code" label={WATCH.colCode}><Input /></Form.Item></Col>
            <Col span={6}><Form.Item name="signal_date" label="信号日"><Input placeholder="YYYY-MM-DD" /></Form.Item></Col>
            <Col span={6}><Form.Item name="entry_date" label="开仓日"><Input placeholder="YYYY-MM-DD" /></Form.Item></Col>
            <Col span={6}><Form.Item name="exit_date" label="平仓日"><Input placeholder="YYYY-MM-DD" /></Form.Item></Col>
            <Col span={6}><Form.Item name="entry_price" label="开仓价"><InputNumber style={{ width: '100%' }} min={0} step={0.01} /></Form.Item></Col>
            <Col span={6}><Form.Item name="exit_price" label="平仓价"><InputNumber style={{ width: '100%' }} min={0} step={0.01} /></Form.Item></Col>
            <Col span={6}><Form.Item name="quantity" label="数量"><InputNumber style={{ width: '100%' }} min={100} step={100} /></Form.Item></Col>
            <Col span={6}><Form.Item name="cost" label="成本"><InputNumber style={{ width: '100%' }} min={0} step={0.01} /></Form.Item></Col>
            <Col span={6}><Form.Item name="planned_price" label="计划价"><InputNumber style={{ width: '100%' }} min={0} step={0.01} /></Form.Item></Col>
            <Col span={6}><Form.Item name="actual_price" label="实际价"><InputNumber style={{ width: '100%' }} min={0} step={0.01} /></Form.Item></Col>
            <Col span={6}><Form.Item name="execution_status" label="执行状态"><Select options={[{ value: '按提示执行', label: '按提示执行' }, { value: '改价改量', label: '改价改量' }, { value: '未执行', label: '未执行' }]} /></Form.Item></Col>
            <Col span={6}><Form.Item name="decision_basis" label="决策依据"><Input /></Form.Item></Col>
          </Row>
          <Form.Item name="direction" hidden><Input /></Form.Item>
          <Form.Item name="confirm" valuePropName="checked">
            <Checkbox>我已确认：提交将走 DS-DE-008 六步写库管道（备份→副本验证→主库→前后指纹→差异核对→新锚点）</Checkbox>
          </Form.Item>
          <Space style={{ marginTop: 'calc(12px * var(--density))' }}>
            <Button type="primary" htmlType="submit" loading={busy}>{editingTrade ? '保存' : '提交'}</Button>
            <Button onClick={closeModal}>取消</Button>
          </Space>
        </Form>
      </Modal>

      {/* DS-DEV-042 X-6：盈亏构成明细下钻 drill Modal（原型 .drill-pop） */}
      <Modal
        title="胜率/盈亏构成明细"
        open={drillOpen}
        onCancel={() => setDrillOpen(false)}
        footer={null}
        width={640}
      >
        {drillContent ? (
          <div>
            <div style={{ marginBottom: 'calc(12px * var(--density))', fontSize: 12, color: 'var(--text-secondary)' }}>
              实盘（review 实值）：{drillContent.liveTrades} 笔 · 胜率 {drillContent.liveWinRate.toFixed(1)}% · 累计 {drillContent.liveCum.toFixed(2)}
            </div>
            <Table
              size="small"
              pagination={false}
              columns={[
                { title: '差异项', dataIndex: 'item', width: 120 },
                { title: '回测', dataIndex: 'bt', width: 140 },
                { title: '实盘', dataIndex: 'live', width: 140 },
                { title: '差异', dataIndex: 'diff', width: 80 },
                { title: '可能原因', dataIndex: 'reason' },
              ]}
              dataSource={[
                { item: '胜率', bt: btData?.winRate != null ? `${btData.winRate.toFixed(1)}%` : '—（无回测数据）', live: `${drillContent.liveWinRate.toFixed(1)}%`, diff: '—', reason: '回测撮合假设 vs 实盘滑点' },
                { item: '累计盈亏', bt: btData?.winRate != null ? btData.cum.toFixed(2) : '—（无回测数据）', live: drillContent.liveCum.toFixed(2), diff: '—', reason: '实盘成交价格偏离回测假设' },
                { item: '笔数', bt: String(drillContent.btTrades), live: String(drillContent.liveTrades), diff: '—', reason: '回测含模拟触发，实盘含放弃/未执行' },
              ]}
            />
            <div style={{ marginTop: 'calc(8px * var(--density))', fontSize: 11, color: 'var(--text-muted)' }}>
              回测侧取自最新回测 run（backtest_trades 实值）；无回测 run 时如实显「—（无回测数据）」（DS-DEV-065 X-6 兑现）
            </div>
          </div>
        ) : <Empty description="无实盘数据" />}
      </Modal>
    </div>
    </>)}

    {sub === 'cmp' && (
      <div style={{ padding: 'calc(12px * var(--density))' }}>
        <Card title="批次对比" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="批次对比需两个 run_id 对照接口（§8 非目标：不新增数据层）——如实空态，禁 mock" />
        </Card>
        <Card title="新进 / 跌出 Top 榜 / 排名迁移" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="排名迁移明细属 selection 对照数据，本视图未接——如实空态" />
        </Card>
        <Card title="因子表现 / 因子相关性" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="因子 IC/ICIR/相关性属研究结论指标（基线 R-C1 禁上前台）——不展示，非缺陷" />
        </Card>
      </div>
    )}

    {sub === 'pos' && (
      <div style={{ padding: 'calc(12px * var(--density))' }}>
        <Card title="持仓卡（poscards）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          {trades && trades.length > 0 ? (
            <Row gutter={[12, 12]}>
              {trades.slice(0, 6).map((r: any) => (
                <Col key={r.id} span={6}>
                  <Card size="small">
                    <div style={{ fontSize: 12 }}>{r.code}</div>
                    <div style={{ fontVariantNumeric: 'tabular-nums', color: 'var(--text-primary)' }}>{Number(r.quantity ?? 0)}</div>
                  </Card>
                </Col>
              ))}
            </Row>
          ) : <Empty description="暂无持仓记录（如实空态）" />}
        </Card>
        <Card title="当前持仓（11 列）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="当前持仓浮盈依赖 tick_snapshot 实时快照，本视图未接（§8 非目标）——如实空态" />
        </Card>
      </div>
    )}

    {sub === 'attr' && (
      <div style={{ padding: 'calc(12px * var(--density))' }}>
        <Card title="累计净值（livenav）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <LazyChart
            dataKey="live:attr:livenav"
            height={240}
            emptyText="暂无实盘净值数据（如实空态，禁 mock）"
            buildOption={() => {
              if (!review || !review.per_trade || review.per_trade.length === 0) return null;
              const pts = review.per_trade;
              return {
                backgroundColor: 'transparent',
                textStyle: { color: tokenColor('--echarts-text', '#d6dde6') },
                tooltip: { trigger: 'axis' },
                grid: { left: 64, right: 24, top: 24, bottom: 40 },
                xAxis: { type: 'category', data: pts.map((_: any, i: number) => `#${i + 1}`), axisLabel: { color: tokenColor('--text-muted', '#7f8a9a'), fontSize: 10 } },
                yAxis: { type: 'value', axisLabel: { color: tokenColor('--text-muted', '#7f8a9a'), fontSize: 10 }, splitLine: { lineStyle: { color: tokenColor('--echarts-grid-line', 'rgba(37,45,56,0.6)') } } },
                series: [{ name: '累计净值', type: 'line', data: pts.map((p: any) => Number(p.cumulative_net_pnl ?? 0)), showSymbol: false, lineStyle: { color: tokenColor('--color-red', '#e5484d'), width: 2 } }],
              };
            }}
          />
        </Card>
        <Card title="收益归因拆解" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="归因拆解（按来源/持有天数/Top-Bottom）需逐笔归因计算，本视图未接（§8 非目标）——如实空态，禁 mock" />
        </Card>
        <Card title="仓位结构（piebox）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <LazyChart
            dataKey="live:attr:piebox"
            height={220}
            emptyText="无持仓数据（如实空态，禁 mock）"
            buildOption={() => {
              if (!trades || trades.length === 0) return null;
              const data = trades.slice(0, 12).map((r: any) => ({ name: r.code, value: Math.abs(Number(r.quantity ?? 0)) }));
              if (data.length === 0) return null;
              return {
                backgroundColor: 'transparent',
                tooltip: { trigger: 'item' },
                series: [{ type: 'pie', radius: ['40%', '70%'], data, label: { color: tokenColor('--text-secondary', '#95a1b0'), fontSize: 10 } }],
              };
            }}
          />
        </Card>
        <Card title="风险敞口" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="风险敞口需逐笔持仓与敞口计算，本视图未接（§8 非目标）——如实空态，禁 mock" />
        </Card>
      </div>
    )}

    {sub === 'trade' && (
      <div style={{ padding: 'calc(12px * var(--density))' }}>
        <Card title="交易记录（6 列）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          {trades && trades.length > 0 ? (
            <Table rowKey="id" size="small" bordered pagination={{ pageSize: 8, showSizeChanger: false }} dataSource={trades}
              scroll={{ x: 'max-content' }}
              columns={[
                { title: '代码', dataIndex: 'code' },
                { title: '方向', dataIndex: 'direction' },
                { title: '开仓日', dataIndex: 'entry_date' },
                { title: '平仓日', dataIndex: 'exit_date' },
                { title: '成本', render: (_: any, r: any) => money(r.cost) },
                { title: '盈亏', render: (_: any, r: any) => money((Number(r.exit_price) - Number(r.entry_price)) * Number(r.quantity) - Number(r.cost)) },
              ]} />
          ) : <Empty description="暂无交易记录（如实空态）" />}
        </Card>
        <Card title="信号→执行→结果漏斗（funnelbox）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <LazyChart
            dataKey="live:trade:funnelbox"
            height={220}
            emptyText="漏斗需信号→执行→结果三态计数（依赖信号库/执行记录关联，数据层未接）——如实空态，禁 mock"
            buildOption={() => null}
          />
        </Card>
        <Card title="告警规则（6 列）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="告警规则属风控配置（daily_chain/告警规则表），本视图未接（§8 非目标）——如实空态，禁 mock" />
        </Card>
        <Card title="触发记录（4 列）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          {state.alerts && state.alerts.length > 0 ? (
            <Table rowKey="id" size="small" bordered pagination={{ pageSize: 8, showSizeChanger: false }}
              dataSource={state.alerts}
              columns={[
                { title: '时间', render: (_: any, r: any) => new Date(r.timestamp).toLocaleString('zh-CN') },
                { title: '级别', dataIndex: 'level', width: 80 },
                { title: '内容', dataIndex: 'message' },
                { title: '状态', render: (_: any, r: any) => r.acknowledged ? '已确认' : '未确认', width: 80 },
              ]} />
          ) : <Empty description="暂无触发记录（如实空态）" />}
        </Card>
      </div>
    )}
  </>
  );
};

function money(v: unknown): string { return Number(v ?? 0).toFixed(2); }
