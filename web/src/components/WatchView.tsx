/** 选股 + 实盘（watch：top/cmp · live：pos/attr/trade）——DS-DEV-086 UI 全量返工：完全按 v8 原型结构实现
 *
 * - top：筛选 chips 卡 + 模型批次 ktbl 15 列（#/代码名称/信号/标签/现价/涨跌幅/模型分/20日K线/1/3/5/10/20日/量比/换手）
 * - cmp：批次对比 sg + 新进/跌出 Top 榜 4 列 + 排名迁移 slope + 因子表现 8 列 / 因子相关性
 * - pos：mhead pill + poscards(6) + 当前持仓 11 列
 * - attr：累计净值 livenav + 收益归因拆解 / 仓位结构 piebox + 风险敞口 sg
 * - trade：交易记录 6 列 + 信号→执行→结果漏斗 funnelbox + 告警规则 6 列 / 触发记录 4 列
 * 口径：缺数据一律「—」（DSH），禁 0/示意值；表格列数/列名/列序与原型一致，不减列不改名。
 */
import React, { useEffect, useMemo, useState } from 'react';
import {
  Card, Table, Button, Space, Empty, Tag, Modal, Drawer, Form, Input, InputNumber, Select, Row, Col, Checkbox, Typography,
} from 'antd';
import { api, type TradeConfirmPayload } from '../api';
import { UNVERIFIED } from '../copy';
import { useApp } from '../context/AppContext';
import { LazyChart, tokenColor } from './common/LazyChart';
import { DataTable, type DTCol } from './common/DataTable';
import { DSH, SgGrid, Note, SectionLabel, ProtoTag, ProtoPill, ProtoChip, chgColor, fmtPct, BlankReason } from './common/Proto';

const { Text } = Typography;

const SIG_LABEL: Record<string, string> = { buy: '买入', sell: '卖出', hold: '持有' };

export const WatchView: React.FC = () => {
  const { state, dispatch } = useApp();
  const sub = state.activeSub;

  const [selection, setSelection] = useState<any>(null);
  const [signals, setSignals] = useState<any>(null);
  const [compare, setCompare] = useState<any>(null);
  const [metrics, setMetrics] = useState<any>(null);
  const [equity, setEquity] = useState<any>(null);
  const [trades, setTrades] = useState<any[]>([]);
  const [review, setReview] = useState<any>(null);
  // DS-DEV-308：因子表现改接 /api/factors/performance（按因子聚合的最新截面 IC 记录；不再依赖选中标的）
  const [factorPerf, setFactorPerf] = useState<any>(null);
  const [namesMap, setNamesMap] = useState<Record<string, { name: string | null; industry: string | null }>>({});
  const [sigFilter, setSigFilter] = useState<string>('all');
  const [modalVisible, setModalVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  // DS-DEV-291：live 实盘（live 库只读）；SIM 仅留计数与跳转，不混入实盘
  const [lvTrades, setLvTrades] = useState<any[]>([]);
  const [lvTradesCount, setLvTradesCount] = useState<number | null>(null);
  const [lvPositions, setLvPositions] = useState<any[]>([]);
  const [lvEquity, setLvEquity] = useState<any>(null);
  const [lvEquityCount, setLvEquityCount] = useState<number | null>(null);
  const [lvCash, setLvCash] = useState<{ cashCount: number; transferCount: number; firstDate: string | null; lastDate: string | null } | null>(null);
  const [lvCaption, setLvCaption] = useState<string>('');
  const [simTrades, setSimTrades] = useState<any[]>([]);
  // DS-DEV-087：行点击/说明点击 → 明细弹窗；个股行统一走全局抽屉
  const [detail, setDetail] = useState<null | { kind: 'settle' | 'alert' | 'factor' | 'attribution' | 'exposure' | 'funnel' | 'unmatched'; title: string; row?: any }>(null);
  const openStock = (code?: string | null) => {
    if (code) dispatch({ type: 'SELECT_STOCK', code, source: 'table' });
  };
  const [form] = Form.useForm<TradeConfirmPayload>();

  const loadNames = (codes: string[]) => {
    const uniq = [...new Set(codes.filter(Boolean))];
    if (uniq.length === 0) return;
    api.names(uniq).then((r) => setNamesMap((prev) => ({ ...prev, ...r.items }))).catch(() => {});
  };

  useEffect(() => {
    api.selectionResults().then((r) => {
      setSelection(r);
      loadNames((r.items ?? []).map((x: any) => x.code));
      api.selectionMetrics(r?.data_date ?? '').then(setMetrics).catch(() => setMetrics(null));
    }).catch(() => {});
    api.signals().then((r) => {
      setSignals(r);
      loadNames((r.items ?? []).map((x: any) => x.code));
    }).catch(() => {});
    api.selectionCompare().then((r) => {
      setCompare(r);
      const codes = [...(r.entered ?? []).map((x: any) => x.code), ...(r.dropped ?? []).map((x: any) => x.code)];
      loadNames(codes);
    }).catch(() => setCompare(null));
    api.accountEquity().then(setEquity).catch(() => setEquity(null));
    api.trades().then((t) => {
      setTrades(t.items);
      setSimTrades(t.items);
      dispatch({ type: 'SET_TRADES', trades: t.items });
      loadNames(t.items.map((x: any) => x.code));
    }).catch(() => {});
    api.review().then(setReview).catch(() => {});
    void loadLive();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // DS-DEV-308：因子表现改接 /api/factors/performance（只读研究视图；全新加载即有数据，不依赖 selectedCode/watchlist）
  useEffect(() => {
    let cancelled = false;
    api.factorsPerformance()
      .then((r) => { if (!cancelled) setFactorPerf(r); })
      .catch(() => { if (!cancelled) setFactorPerf(null); });
    return () => { cancelled = true; };
  }, []);

  const loadLive = async () => {
    try {
      const [t, p, e, c] = await Promise.all([
        api.liveTrades(), api.livePositions(), api.liveEquity(), api.liveCashFlow(),
      ]);
      setLvTrades(t.items ?? []);
      setLvTradesCount(t.count ?? null);
      setLvCaption(t.caption ?? '');
      setLvPositions(p.items ?? []);
      setLvEquity(e.item ?? null);
      setLvEquityCount(e.count ?? null);
      const items = c.items ?? [];
      const dates = items.map((x: any) => x.date).filter(Boolean).sort();
      setLvCash({
        cashCount: items.filter((x: any) => x.kind === 'cash').length,
        transferCount: items.filter((x: any) => x.kind === 'transfer').length,
        firstDate: dates[0] ?? null,
        lastDate: dates[dates.length - 1] ?? null,
      });
    } catch {
      setLvTrades([]); setLvPositions([]); setLvEquity(null); setLvCash(null);
    }
  };
  const reloadLive = loadLive;

  const nm = (code: string) => namesMap[code]?.name ?? DSH;

  // 信号按 code 索引（top 表信号/前向收益列 join）
  const sigByCode = useMemo(() => {
    const m = new Map<string, any>();
    for (const it of signals?.items ?? []) if (!m.has(it.code)) m.set(it.code, it);
    return m;
  }, [signals]);

  // 持仓 = 无平仓日的成交（sim trades 实值）
  const openTrades = useMemo(() => trades.filter((t: any) => !t.exit_date), [trades]);

  const reloadTrades = async () => {
    try {
      const t = await api.trades();
      setTrades(t.items);
      dispatch({ type: 'SET_TRADES', trades: t.items });
    } catch (e) { setError(String(e)); }
  };

  const handleSubmit = async (p: TradeConfirmPayload) => {
    setBusy(true); setError('');
    try {
      await api.addTradeConfirm(p);
      setModalVisible(false);
      await reloadTrades();
    } catch (e: any) {
      setError(e.response?.data?.detail || e.message || String(e));
    } finally {
      setBusy(false);
    }
  };

  const openTradeModal = () => {
    form.setFieldsValue({
      code: '', signal_date: '', entry_date: '', exit_date: '',
      entry_price: 0, exit_price: 0, quantity: 100, cost: 5,
      planned_price: 0, actual_price: 0, execution_status: '按提示执行',
      decision_basis: '手动录入', direction: 'long',
    });
    setModalVisible(true);
  };

  // ============ top：模型批次（15 列 ktbl） ============
  const renderTop = () => {
    const items: any[] = (selection?.items ?? []).filter((it: any) => {
      if (sigFilter === 'all') return true;
      const s = sigByCode.get(it.code);
      return s?.signal_type === sigFilter;
    });
    return (
      <>
        {/* 筛选 chips 卡（原型 405-411：信号 chips + 批次 pill + 候选池 pill） */}
        <Card size="small" style={{ marginBottom: 'calc(8px * var(--density))' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 'calc(8px * var(--density))', flexWrap: 'wrap' }}>
            <ProtoChip active={sigFilter === 'all'} onClick={() => setSigFilter('all')}>全部</ProtoChip>
            {(['buy', 'sell', 'hold'] as const).map((t) => (
              <ProtoChip key={t} active={sigFilter === t} onClick={() => setSigFilter(sigFilter === t ? 'all' : t)}>{SIG_LABEL[t]}</ProtoChip>
            ))}
            <span style={{ width: 1, height: 18, background: 'var(--border-light)' }} />
            <ProtoChip active>批次 {selection?.data_date ?? DSH}</ProtoChip>
            <span style={{ flex: 1 }} />
            <ProtoPill>候选池 <b style={{ color: 'var(--text-primary)' }}>{selection?.count ?? DSH}</b> → Top {Math.min(20, selection?.count ?? 0)}</ProtoPill>
          </div>
        </Card>

        {/* ktbl 15 列（列名列序与原型一致；前向收益 join /api/signals DS-DE-287 实值，缺列如实 —） */}
        <Card size="small">
          <DataTable
            tableKey="watch.top"
            rowKey={(r: any) => r.id ?? `${r.code}-${r.rank}`}
            pageSize={20}
            scrollY={480}
            exportName="模型批次"
            dataSource={items}
            onRow={(r: any) => ({ onClick: () => openStock(r.code), style: { cursor: 'pointer' } })}
            emptyText="暂无批次结果（如实空态，禁 mock）"
            columns={[
              { key: 'rank', title: '#', dataIndex: 'rank', width: 44, fixed: 'left', numeric: true },
              { key: 'cn', title: '代码/名称', width: 150, render: (_: any, r: any) => <span>{nm(r.code)} <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{r.code}</span></span>, csvValue: (r: any) => `${nm(r.code)} ${r.code}` },
              { key: 'sig', title: '信号', width: 64, filterOptions: [{ text: SIG_LABEL.buy, value: 'buy' }, { text: SIG_LABEL.sell, value: 'sell' }, { text: SIG_LABEL.hold, value: 'hold' }], filterValue: (r: any) => sigByCode.get(r.code)?.signal_type ?? '', csvValue: (r: any) => SIG_LABEL[sigByCode.get(r.code)?.signal_type] ?? sigByCode.get(r.code)?.signal_type, render: (_: any, r: any) => { const sg = sigByCode.get(r.code); return sg ? <ProtoTag tone={sg.signal_type === 'buy' ? 'red' : sg.signal_type === 'sell' ? 'green' : 'gray'}>{SIG_LABEL[sg.signal_type] ?? sg.signal_type}</ProtoTag> : DSH; } },
              { key: 'tag', title: '标签', width: 64, render: () => DSH },
              { key: 'cur', title: '现价', width: 76, numeric: true, sortValue: (r: any) => sigByCode.get(r.code)?.cur_price ?? null, render: (_: any, r: any) => { const sg = sigByCode.get(r.code); return sg?.cur_price != null ? Number(sg.cur_price).toFixed(2) : DSH; } },
              { key: 'chg', title: '涨跌幅', width: 80, render: () => DSH },
              { key: 'score', title: '模型分', dataIndex: 'score', width: 76, numeric: true, render: (v: number | null) => v != null ? Number(v).toFixed(3) : DSH },
              { key: 'k20', title: '20日K线', width: 76, render: () => DSH },
              { key: 'd1', title: '1日', width: 64, render: () => DSH },
              { key: 'd3', title: '3日', width: 64, render: () => DSH },
              { key: 'd5', title: '5日', width: 72, numeric: true, sortValue: (r: any) => sigByCode.get(r.code)?.fwd_ret_5d ?? null, render: (_: any, r: any) => { const sg = sigByCode.get(r.code); return <span style={{ color: chgColor(sg?.fwd_ret_5d) }}>{fmtPct(sg?.fwd_ret_5d)}</span>; } },
              { key: 'd10', title: '10日', width: 72, numeric: true, sortValue: (r: any) => sigByCode.get(r.code)?.fwd_ret_10d ?? null, render: (_: any, r: any) => { const sg = sigByCode.get(r.code); return <span style={{ color: chgColor(sg?.fwd_ret_10d) }}>{fmtPct(sg?.fwd_ret_10d)}</span>; } },
              { key: 'd20', title: '20日', width: 64, render: () => DSH },
              { key: 'lb', title: '量比', width: 64, numeric: true, sortValue: (r: any) => (metrics?.items ?? []).find((x: any) => x.code === r.code)?.vol_ratio ?? null, render: (_: any, r: any) => { const m = (metrics?.items ?? []).find((x: any) => x.code === r.code); return m?.vol_ratio == null ? DSH : Number(m.vol_ratio).toFixed(2); } },
              { key: 'to', title: '换手', width: 64, numeric: true, sortValue: (r: any) => (metrics?.items ?? []).find((x: any) => x.code === r.code)?.turnover ?? null, render: (_: any, r: any) => { const m = (metrics?.items ?? []).find((x: any) => x.code === r.code); return m?.turnover == null ? DSH : `${Number(m.turnover).toFixed(2)}%`; } },
            ] as DTCol[]}
          />
          <Note text="前向收益 = 信号发出后真实区间收益（缺失显示 —，不填 0）。叠加列 = 已入库的新闻/资金流/龙虎榜数据标注候选。" />
        </Card>
      </>
    );
  };

  // ============ cmp：批次对比与因子 ============
  const renderCmp = () => {
    // DS-DEV-308：因子表现数据源改为 /api/factors/performance（按因子聚合的最新截面 IC 记录，只读研究视图）
    const factorPerfItems: any[] = Array.isArray(factorPerf?.items) ? factorPerf.items : [];
    const factorPerfAsOf: string | null = factorPerf?.as_of ?? null;
    const factorNum = (v: any, digits: number): React.ReactNode =>
      (v == null || !Number.isFinite(Number(v)) ? DSH : Number(v).toFixed(digits));
    const factorPct = (v: any): React.ReactNode =>
      (v == null || !Number.isFinite(Number(v)) ? DSH : `${(Number(v) * 100).toFixed(2)}%`);
    const factorName = (r: any): string => String(r?.factor ?? r?.name ?? r?.a ?? '').trim();
    const displayField = (r: any, keys: string[]): React.ReactNode => {
      for (const k of keys) {
        const v = r?.[k];
        if (v == null || v === '') continue;
        if (typeof v === 'number') { if (Number.isFinite(v)) return v; continue; }
        if (typeof v === 'string' && v.trim() !== '') return v;
        continue;
      }
      return DSH;
    };
    return (
    <>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
        {/* 批次对比（真实跨 batch 对比；无对照批次诚实 —） */}
        <Card size="small" title="批次对比" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{compare?.has_prev ? '当前 / 对照批次' : '无对照批次'}</span>}>
          <SgGrid cols={2} items={[
            { k: '当前批次', v: [compare?.current_date, compare?.current_batch].filter((x: any) => typeof x === 'string' && x.trim() !== '').join(' · ') || DSH },
            { k: '对照批次', v: compare?.has_prev ? ([compare?.prev_date, compare?.prev_batch].filter((x: any) => typeof x === 'string' && x.trim() !== '').join(' · ') || DSH) : DSH },
            { k: '候选池', v: compare?.current_count ?? DSH },
            { k: '新进 / 跌出', v: compare?.has_prev ? `${compare?.entered_count ?? DSH} / ${compare?.dropped_count ?? DSH}` : DSH },
          ]} />
        </Card>

        {/* 新进 Top 榜 4 列：本期有、上期无；催化/主因无源说明，显 — */}
        <Card size="small" title="新进 Top 榜" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击行看个股 · 催化/主因无源（—）</span>}>
          <Table
            rowKey={(r: any) => r.code} size="small" bordered pagination={false}
            dataSource={Array.isArray(compare?.entered) ? compare.entered : []}
            onRow={(r: any) => ({ onClick: () => openStock(r.code), style: { cursor: 'pointer' } })}
            locale={{ emptyText: compare?.has_prev ? '当前/对照批次无新进差异——如实空态' : '需两批次对照（仅一个批次在库）——如实空态' }}
            columns={[
              { title: '代码/名称', dataIndex: 'a', render: (_: any, r: any) => (typeof r?.name === 'string' && r.name.trim() !== '') ? r.name : ((typeof r?.code === 'string' && r.code.trim() !== '') ? r.code : DSH) },
              { title: '本期分', dataIndex: 'b', render: (_: any, r: any) => r?.current_score === null || r?.current_score === undefined ? DSH : r.current_score },
              { title: '上期排名', dataIndex: 'c', render: (_: any, r: any) => r?.prev_rank === null || r?.prev_rank === undefined ? DSH : r.prev_rank },
              { title: '催化', dataIndex: 'd', render: () => <BlankReason code="no_source:catalyst" text="催化：无数据源（选股结果表无催化字段）。">{DSH}</BlankReason> },
            ]}
          />
        </Card>

        {/* 跌出 Top 榜 4 列：上期有、本期无；催化/主因无源说明，显 — */}
        <Card size="small" title="跌出 Top 榜" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击行看个股 · 催化/主因无源（—）</span>}>
          <Table
            rowKey={(r: any) => r.code} size="small" bordered pagination={false}
            dataSource={Array.isArray(compare?.dropped) ? compare.dropped : []}
            onRow={(r: any) => ({ onClick: () => openStock(r.code), style: { cursor: 'pointer' } })}
            locale={{ emptyText: compare?.has_prev ? '当前/对照批次无跌出差异——如实空态' : '需两批次对照（仅一个批次在库）——如实空态' }}
            columns={[
              { title: '代码/名称', dataIndex: 'a', render: (_: any, r: any) => (typeof r?.name === 'string' && r.name.trim() !== '') ? r.name : ((typeof r?.code === 'string' && r.code.trim() !== '') ? r.code : DSH) },
              { title: '上期分', dataIndex: 'b', render: (_: any, r: any) => r?.prev_score === null || r?.prev_score === undefined ? DSH : r.prev_score },
              { title: '本期排名', dataIndex: 'c', render: (_: any, r: any) => r?.current_rank === null || r?.current_rank === undefined ? DSH : r.current_rank },
              { title: '主因', dataIndex: 'd', render: () => <BlankReason code="no_source:main_reason" text="主因：无数据源（选股结果表无主因字段）。">{DSH}</BlankReason> },
            ]}
          />
        </Card>
      </div>

      {/* 排名迁移 slope（上批 20 → 本批；无第二批次如实空态占位） */}
      <Card size="small" title="排名迁移（上批 20 → 本批）" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>蓝线=留榜 · 绿线=跌出</span>} style={{ margin: 'calc(8px * var(--density)) 0' }}>
        <div style={{ height: 230, display: 'flex', alignItems: 'center', justifyContent: 'center', border: '1px dashed var(--border-light)', borderRadius: 6 }}>
          <Text type="secondary" style={{ fontSize: 11 }}>排名迁移需两批次排名对照——如实空态（禁 mock）</Text>
        </div>
      </Card>

      <div style={{ display: 'grid', gridTemplateColumns: '1.5fr 1fr', gap: 'calc(8px * var(--density))' }}>
        {/* DS-DEV-308 因子表现 8 列：/api/factors/performance（按因子聚合的最新截面 IC 记录；研究视图，列名列序不变） */}
        <Card size="small" title="因子表现" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>最新记录 · 记录于 {factorPerfAsOf ?? DSH} · {UNVERIFIED}</span>}>
          <Table
            rowKey={(r: any, i?: number) => String(r?.id ?? r?.factor ?? r?.name ?? r?.a ?? r?.k ?? i ?? '')} size="small" bordered pagination={false} scroll={{ x: 'max-content', y: 200 }}
            dataSource={factorPerfItems}
            onRow={(r: any) => ({ onClick: () => setDetail({ kind: 'factor', title: `因子明细 · ${factorName(r) || DSH}`, row: r }), style: { cursor: 'pointer' } })}
            locale={{ emptyText: '暂无因子表现真实数据——如实空态（禁 mock）' }}
            columns={[
              { title: '因子', key: 'factor', render: (_: any, r: any) => factorName(r) || DSH },
              { title: '类别', key: 'category', render: (_: any, r: any) => displayField(r, ['category', 'factor_category', 'type', 'b']) },
              { title: 'IC均值', key: 'ic_mean', render: (_: any, r: any) => <span style={{ fontVariantNumeric: 'tabular-nums' }}>{factorNum(r?.ic, 4)}</span> },
              { title: 'ICIR', key: 'icir', render: (_: any, r: any) => <span style={{ fontVariantNumeric: 'tabular-nums' }}>{factorNum(r?.icir, 4)}</span> },
              { title: 'IC>0 占比', key: 'ic_positive', render: (_: any, r: any) => <span style={{ fontVariantNumeric: 'tabular-nums' }}>{factorPct(r?.ic_win_rate)}</span> },
              { title: '覆盖率', key: 'coverage', render: () => DSH },
              { title: '延迟', key: 'lag', render: () => DSH },
              { title: '数据源', key: 'source', render: (_: any, r: any) => displayField(r, ['source']) },
            ]}
          />
          <Note text="研究视图，仅供研究参考，不构成交易建议；IC均值/ICIR/IC>0 占比 为库内最新一条截面 IC 记录的原值（非滚动均值），样本数见行明细；覆盖率/延迟库内无对应字段，如实显 —，未用无关字段顶替。" />
        </Card>

        {/* 因子相关性 / 冗余 */}
        <Card size="small" title="因子相关性 / 冗余" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>|ρ|&gt;0.8 建议合并</span>}>
          <div style={{ minHeight: 120 }}>
            <Note text="因子相关性矩阵：无数据源（库内无因子相关性矩阵）。——如实 —，禁 mock" />
            {[0, 1, 2].map((i) => (
              <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: 'calc(7px * var(--density)) calc(4px * var(--density))', borderBottom: '1px solid var(--border-light)', fontSize: 12 }}>
                <BlankReason code="no_source:factor_corr" text="因子相关性矩阵：无数据源（库内无因子相关性矩阵）。"><span style={{ color: 'var(--text-secondary)' }}>{DSH}</span></BlankReason>
                <BlankReason code="no_source:factor_corr" text="因子相关性矩阵：无数据源（库内无因子相关性矩阵）。"><span style={{ color: 'var(--text-muted)' }}>{DSH}</span></BlankReason>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </>
    );
  };

  // ============ pos/attr/trade：DS-DEV-291 live 实盘（live 库只读；SIM 不混入） ============
  const yuan = (v: number | null | undefined) => v == null ? DSH : `¥${Number(v).toFixed(2)}`;
  const liveCaptionBar = (
    <div style={{ marginBottom: 'calc(8px * var(--density))', padding: 'calc(6px * var(--density)) calc(10px * var(--density))', border: '1px dashed var(--border-light)', borderRadius: 6, fontSize: 11, color: 'var(--text-muted)' }}>
      数据源：用户实盘记录（live 库只读）· 复权对齐见 align_status · SIM 模拟数据不混入 · 缺失一律 —（禁填 0）
    </div>
  );

  // ============ pos：持仓（mhead + poscards + live 未平仓） ============
  const renderPos = () => {
    const eq = lvEquity;
    const pos = lvPositions;
    const cards: { k: string; v: string; s?: string; c?: string }[] = [
      { k: '总资产', v: yuan(eq?.total_asset), s: eq?.snapshot_date ? `快照 ${eq.snapshot_date}` : '账户未同步' },
      { k: '现金', v: yuan(eq?.available_cash), s: eq?.withdrawable_cash != null ? `可取 ${yuan(eq.withdrawable_cash)}` : undefined },
      { k: '持仓市值', v: yuan(eq?.market_value), s: '账户级快照' },
      { k: '持仓数', v: pos.length ? String(pos.length) : DSH, s: '未平仓=买入累计−卖出累计>0' },
      { k: '浮动盈亏', v: yuan(eq?.unrealized_pnl), c: eq?.unrealized_pnl != null ? (eq.unrealized_pnl >= 0 ? 'var(--color-red)' : 'var(--color-green)') : undefined, s: '账户级（快照）' },
      { k: '初始资金', v: yuan(eq?.initial_capital) },
    ];
    const holdingDays = (d?: string | null) => d ? `${Math.max(0, Math.round((Date.now() - new Date(d).getTime()) / 86400000))}天` : DSH;
    return (
      <>
        {liveCaptionBar}
        <div style={{ display: 'flex', alignItems: 'center', gap: 'calc(8px * var(--density))', flexWrap: 'wrap', marginBottom: 'calc(8px * var(--density))' }}>
          <ProtoPill dot>账户同步 {eq?.snapshot_date ?? DSH} · live 只读</ProtoPill>
          <ProtoPill>口径：未平仓=买入累计−卖出累计&gt;0</ProtoPill>
          <span style={{ flex: 1 }} />
          <Button size="small" onClick={() => void reloadLive()}>⇅ 刷新 live</Button>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
          {cards.map((c) => (
            <div key={c.k} style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-light)', borderRadius: 6, padding: 'calc(8px * var(--density)) calc(10px * var(--density))' }}>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{c.k}</div>
              <div style={{ fontSize: 17, fontWeight: 700, fontVariantNumeric: 'tabular-nums', color: c.c ?? 'var(--text-primary)' }}>{c.v}</div>
              {c.s ? <div style={{ fontSize: 10, color: 'var(--text-muted)', marginTop: 2 }}>{c.s}</div> : null}
            </div>
          ))}
        </div>

        <Card size="small" title="当前持仓（live 未平仓）" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>行点击→个股抽屉（代码待核不可点）</span>}>
          <Table
            rowKey="pos_key" size="small" bordered pagination={{ pageSize: 10, showSizeChanger: false }}
            scroll={{ x: 'max-content', y: 260 }}
            dataSource={pos}
            onRow={(r: any) => ({ onClick: () => { if (r.stock_code) openStock(r.stock_code); else setDetail({ kind: 'unmatched', title: `代码待核 · ${r.stock_name ?? DSH}`, row: r }); }, style: { cursor: 'pointer' } })}
            locale={{ emptyText: lvCaption ? 'live 库无未平仓（如实空态）' : 'live 接口加载中…' }}
            columns={[
              { title: '代码/名称', key: 'cn', width: 170, render: (_: any, r: any) => (
                <span>{r.stock_name ?? DSH} <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{r.stock_code ?? ''}</span></span>
              ) },
              { title: '数量', dataIndex: 'quantity', width: 80, render: (v: number | null) => v ?? DSH },
              { title: '成本均价', dataIndex: 'avg_cost', width: 96, render: (v: number | null) => v != null ? Number(v).toFixed(2) : DSH },
              { title: '持仓市值', dataIndex: 'market_value', width: 100, render: (v: number | null) => yuan(v) },
              { title: '浮动盈亏', dataIndex: 'unrealized_pnl', width: 100, render: (v: number | null) => <span style={{ color: chgColor(v) }}>{yuan(v)}</span> },
              { title: '首次买入', dataIndex: 'first_buy_date', width: 100, render: (v: string | null) => v ?? DSH },
              { title: '最后成交', dataIndex: 'last_trade_date', width: 100, render: (v: string | null) => v ?? DSH },
              { title: '持有', key: 'hold', width: 70, render: (_: any, r: any) => holdingDays(r.first_buy_date) },
              { title: '状态', dataIndex: 'match_status', width: 90, render: (v: string | null) => v === 'matched' ? <ProtoTag tone="green">已匹配</ProtoTag> : v === 'unmatched' ? <ProtoTag tone="amber">代码待核</ProtoTag> : DSH },
            ]}
          />
          <Note text="未平仓=该 code（无 code 用名称）买入累计−卖出累计>0；成本均价=买入金额/买入数量。单票市值/浮盈亏无现价源——显 —，禁填 0；账户级权益见上方卡片（live_equity_snapshot）。代码待核=live_stock_map 未匹配的 10 只，不猜 code。" />
        </Card>
      </>
    );
  };

  // ============ attr：盈亏与风险（live 账户权益 + live 持仓结构） ============
  const renderAttr = () => {
    const eq = lvEquity;
    const pos = lvPositions;
    const costBasis = pos.reduce((a, t) => a + Number(t.avg_cost ?? 0) * Number(t.quantity ?? 0), 0);
    const maxSingle = pos.reduce((a, t) => Math.max(a, Number(t.avg_cost ?? 0) * Number(t.quantity ?? 0)), 0);
    const totalAsset = eq?.total_asset != null ? Number(eq.total_asset) : null;
    return (
      <>
        {liveCaptionBar}
        <div style={{ display: 'grid', gridTemplateColumns: '1.1fr 1fr', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
          <Card size="small" title="账户权益（live 快照）" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{eq?.snapshot_date ?? DSH} · 来源：{eq?.source_note ?? DSH}</span>}>
            <SgGrid cols={3} items={[
              { k: '总资产', v: yuan(eq?.total_asset) },
              { k: '持仓市值', v: yuan(eq?.market_value) },
              { k: '可用现金', v: yuan(eq?.available_cash) },
              { k: '浮动盈亏', v: yuan(eq?.unrealized_pnl), color: chgColor(eq?.unrealized_pnl) },
              { k: '初始资金', v: yuan(eq?.initial_capital) },
              { k: '快照期数', v: lvEquityCount != null ? String(lvEquityCount) : DSH },
            ]} />
            <Note text="live_equity_snapshot 仅 1 期快照，无法形成净值曲线；已实现盈亏/胜率 live 库无字段——如实显 —，不填 0、不套用 SIM。" />
          </Card>

          <Card size="small" title="持仓结构（成本口径）" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>按成本均价×数量</span>}>
            <LazyChart
              dataKey="live:attr:pospie"
              height={220}
              emptyText="live 无未平仓持仓（如实空态）"
              buildOption={() => {
                if (pos.length === 0) return null;
                const data = pos.map((r: any) => ({ name: `${r.stock_name}${r.stock_code ? '' : '（待核）'}`, value: Number(((Number(r.avg_cost ?? 0) * Number(r.quantity ?? 0))).toFixed(2)) }));
                return {
                  backgroundColor: 'transparent',
                  tooltip: { trigger: 'item', formatter: (p: any) => `${p.name}：¥${Number(p.value).toFixed(2)}（${p.percent}%）` },
                  series: [{ type: 'pie', radius: ['40%', '70%'], data, label: { color: tokenColor('--text-secondary', '#95a1b0'), fontSize: 10 } }],
                };
              }}
            />
            <Note text="饼图=live 未平仓按成本均价×数量；非市值口径（无现价源）。" />
          </Card>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 'calc(8px * var(--density))' }}>
          <Card size="small" title="风险敞口（live 未平仓）" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>成本口径</span>}>
            <SgGrid cols={3} items={[
              { k: '敞口总额', v: pos.length ? `¥${costBasis.toFixed(0)}` : DSH },
              { k: '单票最大', v: pos.length ? `¥${maxSingle.toFixed(0)}` : DSH },
              { k: '集中度', v: (pos.length && totalAsset) ? `${((maxSingle / totalAsset) * 100).toFixed(1)}%` : DSH },
            ]} />
            <Note text="敞口=未平仓成本均价×数量；集中度分母=账户总资产（live 快照）。止损告警属风控引擎（无源如实 —）。" />
          </Card>

          <Card size="small" title="收益归因" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>live 无已实现盈亏字段</span>}>
            <div style={{ minHeight: 120 }}>
              <Note text="live 库只有成交/资金流水与 1 期权益快照，没有逐笔已实现盈亏与持有期分桶——按口径缺数据显 —，禁以 SIM 数据填充（派单 §六）。" />
              {[0, 1, 2].map((i) => (
                <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: 'calc(7px * var(--density)) calc(4px * var(--density))', borderBottom: '1px solid var(--border-light)', fontSize: 12 }}>
                  <BlankReason code="no_source:realized_pnl" text="收益归因：实盘库无逐笔已实现盈亏与持有期分桶数据。"><span style={{ color: 'var(--text-secondary)' }}>{DSH}</span></BlankReason>
                  <BlankReason code="no_source:realized_pnl" text="收益归因：实盘库无逐笔已实现盈亏与持有期分桶数据。"><span style={{ color: 'var(--text-muted)' }}>{DSH}</span></BlankReason>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </>
    );
  };

  // ============ trade：交易与监控（live 成交 + 资金流；SIM 归模拟盘） ============
  const renderTrade = () => {
    const rowsLive = lvTrades;
    const cash = lvCash;
    return (
      <>
        {liveCaptionBar}
        <div style={{ display: 'grid', gridTemplateColumns: '1.5fr 1fr', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
          <Card size="small" title="交易记录（live 实盘）" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{lvTradesCount != null ? `${lvTradesCount} 笔 · 2015-05 起` : DSH} · 行点击看个股</span>}>
            <Table
              rowKey="id" size="small" bordered pagination={{ pageSize: 12, showSizeChanger: false }}
              scroll={{ x: 'max-content', y: 420 }}
              dataSource={rowsLive}
              onRow={(r: any) => ({ onClick: () => { if (r.stock_code) openStock(r.stock_code); else setDetail({ kind: 'unmatched', title: `代码待核 · ${r.stock_name ?? DSH}`, row: r }); }, style: { cursor: 'pointer' } })}
              locale={{ emptyText: lvCaption ? 'live 无成交记录（如实空态）' : 'live 接口加载中…' }}
              columns={[
                { title: '时间', key: 'ts', width: 150, render: (_: any, r: any) => `${r.trade_date ?? DSH} ${r.trade_time ?? ''}`.trim() },
                { title: '方向', dataIndex: 'direction', width: 64, render: (v: string | null) => v === '买入' ? <ProtoTag tone="red">买入</ProtoTag> : v === '卖出' ? <ProtoTag tone="green">卖出</ProtoTag> : (v ?? DSH) },
                { title: '代码/名称', key: 'cn', width: 180, render: (_: any, r: any) => (
                  <span>{r.stock_name ?? DSH} <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{r.stock_code ?? ''}</span>
                    {!r.stock_code ? <ProtoTag tone="amber">代码待核</ProtoTag> : null}</span>
                ) },
                { title: '价格', dataIndex: 'price', width: 80, render: (v: number | null) => v != null ? Number(v).toFixed(2) : DSH },
                { title: '数量', dataIndex: 'quantity', width: 80, render: (v: number | null) => v ?? DSH },
                { title: '金额', dataIndex: 'amount', width: 110, render: (v: number | null, r: any) => (
                  <span title={r.fee != null ? `费用 ${Number(r.fee).toFixed(2)}` : ''} style={{ fontVariantNumeric: 'tabular-nums' }}>{v != null ? `¥${Number(v).toFixed(2)}` : DSH}</span>
                ) },
                { title: '对齐', dataIndex: 'align_status', width: 104, render: (v: string | null) => v ? <ProtoTag tone={v === 'aligned' ? 'green' : v === 'code_unmapped' ? 'amber' : 'gray'}>{v === 'aligned' ? '已对齐' : v === 'code_unmapped' ? '代码待核' : v}</ProtoTag> : DSH },
              ]}
            />
            <Note text="金额=trade.amount 原值（买入为负、卖出为正）；费用在金额 hover；对齐状态=live_trade.align_status。代码待核=未匹配 10 只，不猜 code。" />
          </Card>

          <div>
            <Card size="small" title="资金流水（live）" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>现金事件 + 银证转账</span>} style={{ marginBottom: 'calc(8px * var(--density))' }}>
              <SgGrid cols={2} items={[
                { k: '现金事件', v: cash?.cashCount != null ? String(cash.cashCount) : DSH },
                { k: '银证转账', v: cash?.transferCount != null ? String(cash.transferCount) : DSH },
                { k: '最早', v: cash?.firstDate ?? DSH },
                { k: '最新', v: cash?.lastDate ?? DSH },
              ]} />
              <Note text="live_cash_event + live_transfer 只读合并；金额正负按源记录原值，不做净流入推算。" />
            </Card>

            <Card size="small" title="模拟回测（SIM）" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>旧模拟数据已移出实盘</span>}>
              <Note text={`SIM 模拟成交 ${simTrades.length} 笔与 live 实盘分开展示，不与真实成交混算；明细在「回测验证 · 模拟盘」页。`} />
              <Button size="small" onClick={() => dispatch({ type: 'SET_NAV', module: 'bt', sub: 'paper', view: 'backtest' })}>去模拟盘查看 SIM 明细</Button>
            </Card>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1.4fr 1fr', gap: 'calc(8px * var(--density))' }}>
          <Card size="small" title="告警规则" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>规则引擎未接入 · 如实空态</span>}>
            <Table
              rowKey={(r: any) => r.k} size="small" bordered pagination={false} dataSource={[]}
              locale={{ emptyText: '告警规则属风控配置（规则表未接入）——如实空态（禁 mock）' }}
              columns={[
                { title: <BlankReason code="not_built:alert_rules" text="告警规则：规则引擎未接入、规则表未设计，本表暂无数据可展示。">规则</BlankReason>, dataIndex: 'a', render: () => DSH },
                { title: <BlankReason code="not_built:alert_rules" text="告警规则：规则引擎未接入、规则表未设计，本表暂无数据可展示。">对象</BlankReason>, dataIndex: 'b', render: () => DSH },
                { title: <BlankReason code="not_built:alert_rules" text="告警规则：规则引擎未接入、规则表未设计，本表暂无数据可展示。">条件</BlankReason>, dataIndex: 'c', render: () => DSH },
                { title: <BlankReason code="not_built:alert_rules" text="告警规则：规则引擎未接入、规则表未设计，本表暂无数据可展示。">通道</BlankReason>, dataIndex: 'd', render: () => DSH },
                { title: <BlankReason code="not_built:alert_rules" text="告警规则：规则引擎未接入、规则表未设计，本表暂无数据可展示。">今日触发</BlankReason>, dataIndex: 'e', render: () => DSH },
                { title: <BlankReason code="not_built:alert_rules" text="告警规则：规则引擎未接入、规则表未设计，本表暂无数据可展示。">状态</BlankReason>, dataIndex: 'f', render: () => DSH },
              ]}
            />
          </Card>
          <Card size="small" title="触发记录（今日）" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击行看详情</span>}>
            <Table
              rowKey="id" size="small" bordered pagination={{ pageSize: 7, showSizeChanger: false }}
              scroll={{ y: 220 }}
              dataSource={state.alerts ?? []}
              onRow={(r: any) => ({ onClick: () => setDetail({ kind: 'alert', title: `触发记录 · ${r.title ?? r.id}`, row: r }), style: { cursor: 'pointer' } })}
              locale={{ emptyText: '暂无触发记录（如实空态）' }}
              columns={[
                { title: '时间', key: 'ts', width: 130, render: (_: any, r: any) => r.timestamp ? new Date(r.timestamp).toLocaleString('zh-CN') : DSH },
                { title: '事件', dataIndex: 'level', width: 60, render: (v: string | null) => v ? <ProtoTag tone={v === 'red' ? 'red' : v === 'orange' ? 'amber' : 'blue'}>{v}</ProtoTag> : DSH },
                { title: '对象', dataIndex: 'title', width: 110, render: (v: string | null) => v ?? DSH },
                { title: '详情', dataIndex: 'message', ellipsis: true, render: (v: string | null) => v ?? DSH },
              ]}
            />
          </Card>
        </div>
      </>
    );
  };

  const titleMap: Record<string, string> = { top: '模型批次', cmp: '批次对比与因子', pos: '持仓', attr: '盈亏与风险', trade: '交易与监控' };

  return (
    <Card
      title={titleMap[sub] ?? '选股'}
      extra={<Tag color="warning">{UNVERIFIED}</Tag>}
      style={{ height: '100%', display: 'flex', flexDirection: 'column' }}
    >
      <div style={{ flex: 1, overflow: 'auto', padding: 'calc(10px * var(--density))' }}>
        {sub === 'top' && renderTop()}
        {sub === 'cmp' && renderCmp()}
        {sub === 'pos' && renderPos()}
        {sub === 'attr' && renderAttr()}
        {sub === 'trade' && renderTrade()}
      </div>
      {/* DS-DEV-087：B/D 类行点击与说明点击明细 */}
      <Drawer open={!!detail} title={detail?.title} width={520} placement="right" onClose={() => setDetail(null)} destroyOnClose>
        {detail?.kind === 'unmatched' && (
          <div>
            <Note text="该笔来自 live 实盘记录，但 live_stock_map 未匹配到证券代码（10 只之一）——按红线不猜 code，故不打开个股抽屉；请数据侧补映射后再看详情。" />
            <SgGrid cols={2} items={[
              { k: '名称', v: detail.row?.stock_name ?? DSH },
              { k: '方向', v: detail.row?.direction ?? DSH },
              { k: '日期', v: detail.row?.trade_date ?? DSH },
              { k: '数量', v: detail.row?.quantity ?? DSH },
              { k: '价格', v: detail.row?.price != null ? Number(detail.row.price).toFixed(2) : DSH },
              { k: '金额', v: detail.row?.amount != null ? `¥${Number(detail.row.amount).toFixed(2)}` : DSH },
            ]} />
          </div>
        )}
        {detail?.kind === 'settle' && (
          <div>
            <SgGrid cols={2} items={[
              { k: '开仓日', v: detail.row?.entry_date ?? DSH },
              { k: '平仓日', v: detail.row?.exit_date ?? DSH },
              { k: '开仓价', v: detail.row?.entry_price != null ? Number(detail.row.entry_price).toFixed(2) : DSH },
              { k: '平仓价', v: detail.row?.exit_price != null ? Number(detail.row.exit_price).toFixed(2) : DSH },
              { k: '数量', v: detail.row?.quantity ?? DSH },
              { k: '净盈亏', v: detail.row?.net_pnl != null ? `${Number(detail.row.net_pnl) >= 0 ? '+' : ''}${Number(detail.row.net_pnl).toFixed(2)}` : DSH, color: chgColor(detail.row?.net_pnl) },
              { k: '执行状态', v: detail.row?.execution_status ?? DSH },
              { k: '决策依据', v: detail.row?.decision_basis ?? DSH },
            ]} />
            <Note text="结算字段=trades 表实值；未平仓成交平仓价/净盈亏如实 —。" />
          </div>
        )}
        {detail?.kind === 'alert' && (
          <div>
            <SgGrid cols={2} items={[
              { k: '时间', v: detail.row?.timestamp ? new Date(detail.row.timestamp).toLocaleString('zh-CN') : DSH },
              { k: '级别', v: detail.row?.level ?? DSH },
              { k: '对象', v: detail.row?.title ?? DSH },
              { k: '内容', v: detail.row?.message ?? DSH },
            ]} />
          </div>
        )}
        {detail?.kind === 'factor' && (
          <div>
            <Note text="研究视图，仅供研究参考，不构成交易建议；数值为库内该因子最新一条截面 IC 记录原值，空字段如实显 —。" />
            <SgGrid cols={2} items={[
              { k: '因子', v: detail.row?.factor ?? DSH },
              { k: '记录时间', v: detail.row?.ts ?? DSH },
              { k: 'IC', v: detail.row?.ic != null ? Number(detail.row.ic).toFixed(6) : DSH },
              { k: 'RankIC', v: detail.row?.rankic != null ? Number(detail.row.rankic).toFixed(6) : DSH },
              { k: 'ICIR', v: detail.row?.icir != null ? Number(detail.row.icir).toFixed(6) : DSH },
              { k: 't 值', v: detail.row?.t_value != null ? Number(detail.row.t_value).toFixed(4) : DSH },
              { k: 'IC>0 占比', v: detail.row?.ic_win_rate != null ? `${(Number(detail.row.ic_win_rate) * 100).toFixed(2)}%` : DSH },
              { k: '样本数', v: detail.row?.n_samples ?? DSH },
              { k: '窗口截止', v: detail.row?.window_end ?? DSH },
              { k: '决策日', v: detail.row?.decision_date ?? DSH },
              { k: '数据源', v: detail.row?.source ?? DSH },
              { k: '评估方法', v: detail.row?.evaluation_method ?? DSH },
              { k: '层级', v: detail.row?.level_tag ?? DSH },
              { k: '持有期', v: detail.row?.holding_period ?? DSH },
              { k: '是否通过', v: detail.row?.passed ?? DSH },
            ]} />
            {detail.row?.monotonicity != null && (
              <div style={{ marginTop: 'calc(8px * var(--density))' }}>
                <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 4 }}>monotonicity（库内原始文本）</div>
                <div style={{ fontFamily: 'monospace', fontSize: 11, maxHeight: 140, overflow: 'auto', padding: 'calc(6px * var(--density))', background: 'var(--bg-tertiary)', border: '1px solid var(--border-light)', borderRadius: 4, wordBreak: 'break-all' }}>{String(detail.row.monotonicity)}</div>
              </div>
            )}
          </div>
        )}
        {detail?.kind === 'attribution' && (
          <div>
            <Note text="按来源贡献=review.per_trade 按 source 汇总 net_pnl；按持有天数=exit_date−entry_date 分桶，收益笔数加权；盈亏 Top/Bottom=net_pnl 排序取前后 3 笔。全部为既有回测/复核结果的呈现层聚合，未另写指标实现。" />
          </div>
        )}
        {detail?.kind === 'funnel' && (
          <div>
            <Note text="五段=成交笔数 / 按提示执行 / 改价改量 / 未执行 / 执行后盈利；前三类按 trades.execution_status 实计，盈利=net_pnl>0 实计；占比分母为成交笔数。" />
          </div>
        )}
        {detail?.kind === 'exposure' && (
          <div>
            <Note text="逐票敞口=未平仓成交 entry_price×quantity；合计为下表求和，不含杠杆/期货。" />
            <Table
              rowKey="id" size="small" bordered pagination={false}
              dataSource={openTrades}
              locale={{ emptyText: '无未平仓持仓（如实空态）' }}
              columns={[
                { title: '代码/名称', key: 'cn', render: (_: any, r: any) => `${nm(r.code)} ${r.code}` },
                { title: '开仓价', dataIndex: 'entry_price', width: 86, render: (v: number | null) => v != null ? Number(v).toFixed(2) : DSH },
                { title: '数量', dataIndex: 'quantity', width: 76, render: (v: number | null) => v ?? DSH },
                { title: '敞口(元)', key: 'e', width: 110, render: (_: any, r: any) => Number(r.entry_price ?? 0) * Number(r.quantity ?? 0) },
              ]}
            />
          </div>
        )}
      </Drawer>
    </Card>
  );
};

export default WatchView;