/** 回测（bt：perf/siglib/paper）——DS-DEV-086 UI 全量返工：完全按 v8 原型结构实现
 *
 * - perf：stats8(8格) + 净值曲线(curve 实例) + grid(月度收益热力图 mheat / 分年度与基准对比 6列) + grid(参数敏感性 pheat / 最近成交 7列)
 * - siglib：筛选 bar + grid(命中率统计 sg + fwdhist / 信号台账 8列)
 * - paper：mhead pill + grid(启动自检 Preflight / 模拟账户 sg + 链路时延与对账 3列)
 * 口径：缺数据一律「—」（DSH），禁 0/示意值；9 图表实例中本页承载 curve/mheat/pheat/fwdhist。
 */
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Card, Table, Empty, Tag, Space, Typography, Select, Drawer } from 'antd';
import { api, type BacktestConfigResp, type BacktestEquityResp, type BacktestTradesResp } from '../api';
import { UNVERIFIED, OOS_SEAL_DATE } from '../copy';
import { useApp } from '../context/AppContext';
import { LazyChart, tokenColor } from './common/LazyChart';
import { DSH, SgGrid, Note, SectionLabel, ProtoTag, ProtoPill, ProtoChip, chgColor, fmtPct } from './common/Proto';

const { Text } = Typography;

// DS-DEV-086：格式化助手（NULL → '—'，禁填 0）
const fmt2 = (v: number | null | undefined) => (v != null ? Number(v).toFixed(2) : DSH);

// DS-DEV-086R：热力图着色配置（原型 v8 visualMap 三档色：负/中性/正，token 注入，mheat 与 pheat 共用同一份）
const heatColorRange = () => [
  tokenColor('--chart-heat-neg', '#1d6b45'),
  tokenColor('--chart-heat-mid', '#39455c'),
  tokenColor('--chart-heat-pos', '#a03136'),
];

// DS-DEV-086R：热力图公共 option 构建器——data 为空即 null（LazyChart 显「—」空态），不造数
const buildHeatmapOption = (p: {
  data: [number, number, number][]; xLabels: string[]; yLabels: string[]; name: string; tooltipUnit: string;
}): Record<string, unknown> | null => {
  if (p.data.length === 0) return null;
  return {
    backgroundColor: 'transparent',
    tooltip: { position: 'top', formatter: (o: any) => `${p.yLabels[o.value[1]] ?? ''} ${p.xLabels[o.value[0]] ?? ''}：${o.value[2]}${p.tooltipUnit}` },
    grid: { left: 56, right: 24, top: 24, bottom: 40 },
    xAxis: { type: 'category', data: p.xLabels, axisLabel: { color: tokenColor('--text-muted', '#7f8a9a'), fontSize: 10 } },
    yAxis: { type: 'category', data: p.yLabels, axisLabel: { color: tokenColor('--text-muted', '#7f8a9a'), fontSize: 10 } },
    visualMap: {
      min: -20, max: 20, calculable: false, orient: 'horizontal', left: 'center', bottom: 0,
      inRange: { color: heatColorRange() },
      textStyle: { color: tokenColor('--text-secondary', '#95a1b0') },
    },
    series: [{ name: p.name, type: 'heatmap', data: p.data, label: { show: false } }],
  };
};

// 5 日前向收益分布直方图（实算 fwd_ret_5d；NULL 不参统计，空态如实，禁 mock）
const buildFwdHistOption = (items: any[]): Record<string, unknown> | null => {
  const vals = items.map((it) => it.fwd_ret_5d).filter((v: number | null): v is number => v != null);
  if (!vals.length) return null;
  const bins: string[] = [];
  const counts: number[] = [];
  for (let i = -10; i < 10; i += 2) {
    bins.push(`${i}%~${i + 2}%`);
    counts.push(vals.filter((v) => v >= i / 100 && v < (i + 2) / 100).length);
  }
  const under = vals.filter((v) => v < -0.1).length;
  const over = vals.filter((v) => v >= 0.1).length;
  const cats = under ? ['<-10%', ...bins, '>=10%'] : over ? [...bins, '>=10%'] : bins;
  const data = under ? [under, ...counts, over] : over ? [...counts, over] : counts;
  return {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' },
    grid: { left: 40, right: 10, top: 14, bottom: 24 },
    xAxis: { type: 'category', data: cats, axisLabel: { fontSize: 10, color: tokenColor('--text-muted', '#7f8a9a') } },
    yAxis: { type: 'value', name: '信号数', axisLabel: { fontSize: 10, color: tokenColor('--text-muted', '#7f8a9a') } },
    series: [{ type: 'bar', data, itemStyle: { color: tokenColor('--color-blue', '#5b8ff9') } }],
  };
};

const BENCH_OPTIONS = [
  { value: 'sh000852', label: '中证1000' },
  { value: 'sh000300', label: '沪深300' },
  { value: 'sh000001', label: '上证指数' },
  { value: 'sh000905', label: '中证500' },
];

export const BacktestView: React.FC = () => {
  const { state, dispatch } = useApp();
  const sub = state.activeSub;

  const [config, setConfig] = useState<BacktestConfigResp | null>(null);
  const [equity, setEquity] = useState<BacktestEquityResp | null>(null);
  const [trades, setTrades] = useState<BacktestTradesResp | null>(null);
  const [signalsData, setSignalsData] = useState<any>(null);
  // DS-DEV-306：参数敏感性网格（只读消费 /api/backtest/parameter-grid；单一来源，无 config.param_scan 死路径）
  const [paramGrid, setParamGrid] = useState<any>(null);
  const [simRuns, setSimRuns] = useState<any>(null);
  const [simTradeLog, setSimTradeLog] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [benchmarkCode, setBenchmarkCode] = useState<string>('sh000852');
  const [benchmarkKline, setBenchmarkKline] = useState<{ trade_date: string; close: number }[]>([]);
  const [sigFilter, setSigFilter] = useState<string>('all');
  // DS-DEV-087：行点击/图点击 → 明细弹窗；个股行复用全局抽屉
  const [detail, setDetail] = useState<null | { kind: 'year' | 'month' | 'latency' | 'param'; title: string; row?: any }>(null);
  const openStock = (code?: string | null) => {
    if (code) dispatch({ type: 'SELECT_STOCK', code, source: 'table' });
  };
  const chartWrapRef = useRef<HTMLDivElement>(null);

  const loadBench = async (code: string) => {
    setBenchmarkCode(code);
    try {
      const b = await api.indexBenchmark(code);
      setBenchmarkKline(b.kline ?? []);
    } catch {
      setBenchmarkKline([]);
    }
  };

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const c = await api.backtestConfig();
        setConfig(c);
        const runId = 's3_threshold';
        const [e, t] = await Promise.all([
          api.backtestEquity(runId).catch(() => null),
          api.backtestTrades(runId).catch(() => null),
        ]);
        setEquity(e); setTrades(t);
        void loadBench('sh000852');
        api.signals().then(setSignalsData).catch(() => setSignalsData(null));
        // DS-DEV-306：参数扫描网格并行拉取（available=false / 失败 → 空态，禁示意值）
        api.backtestParameterGrid().then(setParamGrid).catch(() => setParamGrid(null));
        api.runs().then(setSimRuns).catch(() => setSimRuns(null));
        api.trades().then((r) => setSimTradeLog(r.items ?? [])).catch(() => setSimTradeLog([]));
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const filteredSignals = (signalsData?.items ?? []).filter(
    (it: any) => sigFilter === 'all' || it.signal_type === sigFilter);

  const exportSigCsv = () => {
    if (!signalsData?.items?.length) return;
    const cols = ['data_date', 'code', 'signal_type', 'source', 'signal_price', 'cur_price', 'fwd_ret_5d', 'outcome'];
    const body = filteredSignals.map((it: any) => cols.map((c) => it[c] ?? '').join(',')).join('\n');
    const blob = new Blob(['\uFEFF' + cols.join(',') + '\n' + body], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `signals_${signalsData.requested_date ?? signalsData.data_date}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  // 月度收益（年×月，纯计算自 equity_curve：月末净值 → 月度收益率；首月无基准 → null 如实）
  const heatmap = useMemo(() => {
    const curve = equity?.equity_curve ?? [];
    if (curve.length === 0) return [] as { year: string; months: { month: number; ret: number | null }[] }[];
    const byYM = new Map<string, number>();
    for (const p of curve) byYM.set(p.d.slice(0, 7), p.equity);
    const sorted = [...byYM.entries()].sort((a, b) => a[0].localeCompare(b[0]));
    const rows = sorted.map(([ym, eq], i) => {
      const prev = i > 0 ? sorted[i - 1][1] : null;
      return { year: ym.slice(0, 4), month: Number(ym.slice(5, 7)), ret: prev !== null ? eq / prev - 1 : null };
    });
    const years = [...new Set(rows.map((r) => r.year))].sort();
    return years.map((y) => ({ year: y, months: rows.filter((r) => r.year === y).map((r) => ({ month: r.month, ret: r.ret })) }));
  }, [equity]);

  // 盈亏比（平均盈利/平均亏损，backtest_trades 实算）
  const profitFactor = useMemo(() => {
    const ts: any[] = trades?.trades ?? [];
    const wins = ts.filter((t) => Number(t.pnl) > 0);
    const losses = ts.filter((t) => Number(t.pnl) < 0);
    if (wins.length === 0 || losses.length === 0) return null;
    const avgW = wins.reduce((a, t) => a + Number(t.pnl), 0) / wins.length;
    const avgL = Math.abs(losses.reduce((a, t) => a + Number(t.pnl), 0) / losses.length);
    return avgL > 0 ? avgW / avgL : null;
  }, [trades]);

  // 超额收益（减法口径：策略区间总收益 − 基准同窗归一化收益；基准缺窗如实 null）
  const excessReturn = useMemo(() => {
    const curve = equity?.equity_curve ?? [];
    if (curve.length === 0 || benchmarkKline.length === 0 || config?.total_return == null) return null;
    const first = curve[0].d, last = curve[curve.length - 1].d;
    const inWin = benchmarkKline.filter((b) => b.trade_date >= first && b.trade_date <= last);
    if (inWin.length < 2) return null;
    const benchRet = inWin[inWin.length - 1].close / inWin[0].close - 1;
    return config.total_return - benchRet;
  }, [equity, benchmarkKline, config]);

  // ============ perf：回测绩效与参数 ============
  const renderPerf = () => {
    const benchName = BENCH_OPTIONS.find((b) => b.value === benchmarkCode)?.label ?? benchmarkCode;
    // DS-DEV-306：参数扫描网格（x=止损线 / y=topN / 值=年化%）——数值全部来自 /api/backtest/parameter-grid，单来源
    const grid = paramGrid?.available ? paramGrid : null;
    const stopLabels: string[] = grid?.x_axis_labels ?? [];
    const topNLabels: string[] = (grid?.y_axis ?? []).map((v: number) => String(v));
    const paramItems: any[] = grid?.items ?? [];
    const paramData: [number, number, number][] = paramItems
      .filter((it: any) => it.annual_return_pct != null)
      .map((it: any) => [stopLabels.indexOf(`${it.stop_loss_pct}%`), topNLabels.indexOf(String(it.top_n)), Number(it.annual_return_pct)]);
    // 色阶范围取真实极值（让 20 格深浅可辨；不改数值）
    const paramRange: [number, number] | undefined = paramData.length
      ? [Math.min(...paramData.map((d) => d[2])), Math.max(...paramData.map((d) => d[2]))]
      : undefined;
    // E4 点击切片：反查该格真实 item（top_n + 止损档）
    const onPheatReady = (chart: any) => {
      chart.off('click');
      chart.on('click', (ev: any) => {
        const yi = ev?.value?.[1]; const xi = ev?.value?.[0];
        const topN = Number(topNLabels[yi]); const stop = stopLabels[xi];
        const item = paramItems.find((it: any) => Number(it.top_n) === topN && `${it.stop_loss_pct}%` === stop);
        if (item) setDetail({ kind: 'param', title: `参数切片 · topN=${item.top_n} · 止损 ${item.stop_loss_pct}%`, row: item });
      });
    };
    // 分年度与基准对比（6 列）：策略年收益=heatmap 连乘；基准年收益=benchmarkKline 年首末；回撤=年内 equity 峰谷；笔数=entry_date 年计（普通计算——render 函数内禁用 hooks）
    const curve = equity?.equity_curve ?? [];
    const yearRows = heatmap.map((h) => {
      const stratRet = h.months.reduce((a, m2) => a * (1 + (m2.ret ?? 0)), 1) - 1;
      const benchYear = benchmarkKline.filter((b) => b.trade_date.startsWith(h.year));
      const benchRet = benchYear.length >= 2 ? benchYear[benchYear.length - 1].close / benchYear[0].close - 1 : null;
      const yearCurve = curve.filter((p) => p.d.startsWith(h.year)).map((p) => p.equity);
      let maxDD: number | null = null;
      if (yearCurve.length > 0) {
        let peak = yearCurve[0];
        maxDD = 0;
        for (const v of yearCurve) { peak = Math.max(peak, v); maxDD = Math.min(maxDD, v / peak - 1); }
      }
      const nTrades = (trades?.trades ?? []).filter((t: any) => (t.entry_date ?? '').startsWith(h.year)).length;
      return { year: h.year, stratRet, benchRet, excess: benchRet != null ? stratRet - benchRet : null, maxDD, nTrades };
    });

    const stats8: { k: string; v: string; c?: string }[] = [
      { k: '年化收益', v: config?.annual_return != null ? fmtPct(config.annual_return, 1) : DSH, c: chgColor(config?.annual_return) },
      { k: `超额(${benchName})`, v: excessReturn != null ? fmtPct(excessReturn, 1) : DSH, c: chgColor(excessReturn) },
      { k: '最大回撤', v: config?.max_drawdown != null ? fmtPct(config.max_drawdown, 1) : DSH, c: 'var(--color-green)' },
      { k: '夏普', v: config?.sharpe != null ? Number(config.sharpe).toFixed(2) : DSH },
      { k: '胜率', v: config?.win_rate != null ? fmtPct(config.win_rate, 1) : DSH },
      { k: '盈亏比', v: profitFactor != null ? profitFactor.toFixed(2) : DSH },
      { k: '成交笔数', v: config?.n_trades != null ? String(config.n_trades) : DSH },
      { k: '费后占比', v: DSH },
    ];

    return (
      <>
        {/* stats8（8 格指标条，实值+—） */}
        <Card size="small" style={{ marginBottom: 'calc(8px * var(--density))' }}>
          <SgGrid cols={4} items={stats8.map((s) => ({ k: s.k, v: s.v, color: s.c }))} />
          <Note text={`run ${config?.run_id ?? DSH} · ${config?.start_date ?? DSH} ~ ${config?.end_date ?? DSH} · 初始资金 ${config?.initial_capital ?? DSH} · 滑点 ${config?.slippage ?? DSH}；超额=减法口径（策略总收益−基准同窗），基准序列缺窗显 —`} />
        </Card>

        {/* 净值曲线（curve 实例——显式图表实例标识 dataKey bt:perf:curve；基准叠加+OOS 封存段） */}
        <Card
          size="small" title="净值曲线" style={{ marginBottom: 'calc(8px * var(--density))' }}
          extra={
            <Space size={6}>
              <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>基准：{benchName}（减法超额）· 下轴回撤</span>
              <Select size="small" value={benchmarkCode} onChange={loadBench} style={{ width: 120 }} options={BENCH_OPTIONS} />
            </Space>
          }
        >
          <div ref={chartWrapRef}>
            <LazyChart
              dataKey="bt:perf:curve"
              height={300}
              emptyText="净值曲线暂无数据（backtest_equity 空态）——如实空态，禁 mock"
              buildOption={() => {
                const curve = equity?.equity_curve ?? [];
                if (curve.length === 0) return null;
                const dates = curve.map((p) => p.d);
                const values = curve.map((p) => p.equity);
                const oosStart = dates.findIndex((d) => d > OOS_SEAL_DATE);
                let benchNorm: (number | null)[] = [];
                let excess: (number | null)[] = [];
                if (benchmarkKline.length > 0) {
                  const benchMap = new Map(benchmarkKline.map((b) => [b.trade_date, b.close]));
                  const firstBench = benchmarkKline[0].close;
                  benchNorm = dates.map((d) => { const bc = benchMap.get(d); return bc !== undefined ? bc / firstBench : null; });
                  excess = values.map((v, i) => (benchNorm[i] !== null ? v - benchNorm[i] : null));
                }
                const series: any[] = [{
                  name: '净值', type: 'line', data: values, showSymbol: false,
                  lineStyle: { color: tokenColor('--color-red', '#e5484d'), width: 2 }, itemStyle: { color: tokenColor('--color-red', '#e5484d') },
                }];
                if (benchmarkKline.length > 0) {
                  series.push({ name: benchName, type: 'line', data: benchNorm.map((v) => (v !== null ? Number(v.toFixed(6)) : null)), showSymbol: false, lineStyle: { color: tokenColor('--color-blue', '#2f6fed'), width: 1.5, type: 'dashed' } });
                  series.push({ name: '超额', type: 'line', data: excess.map((v) => (v !== null ? Number(v.toFixed(6)) : null)), showSymbol: false, areaStyle: { opacity: 0.12 }, lineStyle: { width: 1 } });
                }
                const markArea = oosStart >= 0 ? {
                  silent: true, itemStyle: { color: 'rgba(150,150,150,0.12)' },
                  data: [[{ xAxis: dates[oosStart] }, { xAxis: dates[dates.length - 1] }]],
                } : undefined;
                return {
                  backgroundColor: 'transparent',
                  textStyle: { color: tokenColor('--text-primary', '#E8EAED') },
                  grid: { left: 64, right: 24, top: 32, bottom: 44 },
                  tooltip: { trigger: 'axis' },
                  legend: { data: benchmarkKline.length > 0 ? ['净值', benchName, '超额'] : ['净值'], textStyle: { color: tokenColor('--text-muted', '#7f8a9a') } },
                  xAxis: { type: 'category', data: dates, boundaryGap: false, axisLabel: { color: tokenColor('--text-muted', '#7f8a9a'), fontSize: 10, rotate: 40 } },
                  yAxis: { type: 'value', scale: true, axisLabel: { color: tokenColor('--text-muted', '#7f8a9a'), fontSize: 10 }, splitLine: { lineStyle: { color: tokenColor('--echarts-grid-line', 'rgba(37,45,56,0.6)') } } },
                  series: series.map((s) => ({ ...s, markArea })),
                };
              }}
            />
          </div>
        </Card>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
          {/* 月度收益热力图（mheat 实例） */}
          <Card size="small" title="月度收益热力图（%）" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击格看当月</span>}>
            <LazyChart
              dataKey="bt:perf:mheat"
              height={220}
              emptyText="—（月度热力需 equity_curve 数据，当前无回测权益数据；禁 mock）"
              onChartReady={(chart) => {
                chart.off('click');
                chart.on('click', (p: any) => {
                  const [mi, yi, v] = p?.value ?? [];
                  const y = heatmap[yi]?.year;
                  if (y == null || mi == null) return;
                  setDetail({ kind: 'month', title: `月度收益 · ${y} 年 ${Number(mi) + 1} 月`, row: { year: y, month: Number(mi) + 1, ret: v } });
                });
              }}
              buildOption={() => {
                if (heatmap.length === 0) return null;
                const years = heatmap.map((h) => h.year);
                const data: [number, number, number][] = [];
                heatmap.forEach((h, yi) => h.months.forEach((m) => { if (m.ret !== null) data.push([m.month - 1, yi, Number((m.ret * 100).toFixed(2))]); }));
                return buildHeatmapOption({
                  data,
                  xLabels: Array.from({ length: 12 }, (_, i) => `${i + 1}月`),
                  yLabels: years,
                  name: '月度收益%',
                  tooltipUnit: '%',
                });
              }}
            />
          </Card>

          {/* 分年度与基准对比 6 列（列序：年度/策略/基准/超额/最大回撤/笔数） */}
          <Card size="small" title="分年度与基准对比" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击行看当年明细</span>}>
            <Table
              rowKey="year" size="small" bordered pagination={false} scroll={{ y: 200 }}
              dataSource={yearRows}
              onRow={(r: any) => ({ onClick: () => setDetail({ kind: 'year', title: `当年明细 · ${r.year}`, row: r }), style: { cursor: 'pointer' } })}
              locale={{ emptyText: '无权益数据（如实空态）' }}
              columns={[
                { title: '年度', dataIndex: 'year', width: 64 },
                { title: '策略', key: 's', width: 84, render: (_: any, r: any) => <span style={{ color: chgColor(r.stratRet) }}>{fmtPct(r.stratRet, 1)}</span> },
                { title: benchName, key: 'b', width: 84, render: (_: any, r: any) => <span style={{ color: chgColor(r.benchRet) }}>{fmtPct(r.benchRet, 1)}</span> },
                { title: '超额', key: 'e', width: 76, render: (_: any, r: any) => <span style={{ color: chgColor(r.excess) }}>{fmtPct(r.excess, 1)}</span> },
                { title: '最大回撤', key: 'dd', width: 84, render: (_: any, r: any) => <span style={{ color: 'var(--color-green)' }}>{r.maxDD != null ? fmtPct(r.maxDD, 1) : DSH}</span> },
                { title: '笔数', key: 'n', width: 56, render: (_: any, r: any) => r.nTrades || DSH },
              ]}
            />
          </Card>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 'calc(8px * var(--density))' }}>
          {/* 参数敏感性（pheat 实例：消费 /api/backtest/parameter-grid 真实扫描网格；x=止损线 y=topN 值=年化%） */}
          <Card
            size="small"
            title="参数敏感性"
            extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>止损线 × topN → 年化%（点格看切片）</span>}
          >
            <LazyChart
              dataKey="bt:perf:pheat"
              height={220}
              emptyText="参数扫描数据不可用（接口 available=false 或请求失败）——如实空态，禁 mock"
              onChartReady={onPheatReady}
              buildOption={() => {
                const base = buildHeatmapOption({
                  data: paramData,
                  xLabels: stopLabels,
                  yLabels: topNLabels,
                  name: '年化%',
                  tooltipUnit: '%',
                }) as any;
                if (!base || !paramRange) return base;
                // 色阶按真实极值（20 格深浅可辨），不改任何数值
                return { ...base, visualMap: { ...(base.visualMap ?? {}), min: paramRange[0], max: paramRange[1] } };
              }}
            />
            <Note
              text={grid
                ? `统计窗口 ${grid.start ?? DSH} ~ ${grid.end ?? DSH} · ${grid.count ?? DSH} 格 · ${grid.verification_status ?? ''}${grid.caveat ? ` · ${grid.caveat}` : ''}`
                : '统计窗口与口径：接口未返回（如实标注）'}
            />
          </Card>

          {/* 最近成交 7 列（列序：日期/代码名称/方向/价格/数量/盈亏/执行） */}
          <Card size="small" title="最近成交" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>行点击→个股抽屉</span>}>
            <Table
              rowKey={(r: any) => `${r.code}-${r.entry_date}-${r.exit_date}`} size="small" bordered
              pagination={{ pageSize: 6, showSizeChanger: false }}
              scroll={{ x: 'max-content', y: 220 }}
              dataSource={(trades?.trades ?? []).slice(0, 30)}
              onRow={(r: any) => ({ onClick: () => openStock(r.code), style: { cursor: 'pointer' } })}
              locale={{ emptyText: '无成交数据（如实空态，禁 mock）' }}
              columns={[
                { title: '日期', dataIndex: 'entry_date', width: 96, render: (v: string | null) => v ?? DSH },
                { title: '代码/名称', dataIndex: 'code', width: 110 },
                { title: '方向', dataIndex: 'direction', width: 56 },
                { title: '价格', dataIndex: 'entry_price', width: 70, render: (v: number | null) => fmt2(v) },
                { title: '数量', dataIndex: 'shares', width: 64, render: (v: number | null) => v ?? DSH },
                { title: '盈亏', dataIndex: 'pnl', width: 80, render: (v: number | null) => <span style={{ color: chgColor(v), fontVariantNumeric: 'tabular-nums' }}>{v != null ? `${Number(v) >= 0 ? '+' : ''}${Number(v).toFixed(2)}` : DSH}</span> },
                { title: '执行', key: 'ex', width: 60, render: () => DSH },
              ]}
            />
          </Card>
        </div>
      </>
    );
  };

  // ============ siglib：信号库 ============
  const renderSiglib = () => (
    <>
      {/* 筛选 bar（原型 562-570：累计信号 pill + 方向 chips + 导出 CSV） */}
      <Card size="small" style={{ marginBottom: 'calc(8px * var(--density))' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 'calc(8px * var(--density))', flexWrap: 'wrap' }}>
          <ProtoPill>累计信号 <b style={{ color: 'var(--text-primary)' }}>{signalsData?.count ?? DSH}</b> 条</ProtoPill>
          <ProtoChip active={sigFilter === 'all'} onClick={() => setSigFilter('all')}>全部方向</ProtoChip>
          {(['buy', 'sell', 'hold'] as const).map((t) => (
            <ProtoChip key={t} active={sigFilter === t} onClick={() => setSigFilter(sigFilter === t ? 'all' : t)}>
              {t === 'buy' ? '买入' : t === 'sell' ? '卖出' : '持有'}
            </ProtoChip>
          ))}
          <span style={{ flex: 1 }} />
          <a onClick={exportSigCsv} style={{ fontSize: 12 }}>⇩ 导出 CSV</a>
        </div>
      </Card>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.6fr', gap: 'calc(8px * var(--density))' }}>
        {/* 命中率统计（sg + fwdhist 实例同卡，原型 573-576 结构） */}
        <Card size="small" title="命中率统计" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>前向收益口径</span>}>
          <SgGrid cols={2} items={[
            { k: '5日命中率', v: signalsData?.summary?.hit_rate_5d != null ? `${(signalsData.summary.hit_rate_5d * 100).toFixed(1)}%` : DSH },
            { k: '平均5日收益', v: fmtPct(signalsData?.summary?.avg_fwd_ret_5d ?? null) },
            { k: '卖出正确率', v: signalsData?.summary?.sell_correct_rate != null ? `${(signalsData.summary.sell_correct_rate * 100).toFixed(1)}%` : DSH },
            { k: '卖飞率', v: signalsData?.summary?.sell_fly_rate != null ? `${(signalsData.summary.sell_fly_rate * 100).toFixed(1)}%` : DSH },
          ]} />
          <Note text={`口径：命中=前向+3% / 卖出正确=跌>3% / 卖飞=卖出后5日仍涨；已判定 ${signalsData?.summary?.n_judged ?? DSH} / 全表 ${signalsData?.summary?.n_total ?? DSH} 条 · 数据日期 ${signalsData?.data_date ?? DSH}`} />
          <SectionLabel text={`5日前向收益分布（${signalsData?.summary?.n_fwd5 != null ? `全表已回填 ${signalsData.summary.n_fwd5} 条` : '全表已回填'}）`} />
          <LazyChart
            dataKey="bt:siglib:fwdhist"
            height={200}
            emptyText="暂无已回填的前向收益（数据不足信号如实不参统计，禁 mock）"
            buildOption={() => buildFwdHistOption(signalsData?.fwd_items ?? signalsData?.items ?? [])}
          />
        </Card>

        {/* 信号台账 10 列（列序：日期/代码名称/方向/置信度/触发因子/依据批次/信号价/现价/5日收益/结果；DS-DEV-314 放开 confidence/trigger_factor，操作建议列仍不展示） */}
        <Card size="small" title="信号台账" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>按日期倒序 · 行点击→个股抽屉</span>}>
          <Table
            rowKey="id" size="small" bordered
            pagination={{ pageSize: 9, showSizeChanger: false }}
            scroll={{ x: 'max-content', y: 340 }}
            dataSource={filteredSignals}
            onRow={(r: any) => ({ onClick: () => openStock(r.code), style: { cursor: 'pointer' } })}
            locale={{ emptyText: signalsData ? '无信号台账（如实空态，禁 mock）' : '加载中…' }}
            columns={[
              { title: '日期', dataIndex: 'data_date', width: 100 },
              { title: '代码/名称', dataIndex: 'code', width: 120 },
              { title: '方向', dataIndex: 'signal_type', width: 64, render: (v: string | null) => v === 'buy' ? <ProtoTag tone="red">买入</ProtoTag> : v === 'sell' ? <ProtoTag tone="green">卖出</ProtoTag> : (v ?? DSH) },
              { title: '置信度', dataIndex: 'confidence', width: 76, render: (v: number | null) => (v != null ? `${(Number(v) * 100).toFixed(1)}%` : DSH) },
              { title: '触发因子', dataIndex: 'trigger_factor', width: 110, render: (v: string | null) => v ?? DSH },
              { title: '依据 / 批次', dataIndex: 'source', width: 120, render: (v: string | null) => v ?? DSH },
              { title: '信号价', key: 'sp', width: 76, render: (_: any, r: any) => fmt2(r.signal_price) },
              { title: '现价', key: 'cp', width: 76, render: (_: any, r: any) => fmt2(r.cur_price) },
              { title: '5日收益', key: 'f5', width: 84, render: (_: any, r: any) => <span style={{ color: chgColor(r.fwd_ret_5d) }}>{fmtPct(r.fwd_ret_5d)}</span> },
              { title: '结果', key: 'oc', width: 84, render: (_: any, r: any) => <Tag color={r.outcome === '命中' ? 'green' : r.outcome === '未命中' ? 'red' : 'default'}>{r.outcome ?? '数据不足'}</Tag> },
            ]}
          />
        </Card>
      </div>
    </>
  );

  // ============ paper：模拟盘 ============
  const renderPaper = () => {
    const runs: any[] = simRuns?.items ?? [];
    const latest = runs[0] ?? null;
    return (
      <>
        {/* mhead pill 行（原型 586-592） */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 'calc(8px * var(--density))', flexWrap: 'wrap', marginBottom: 'calc(8px * var(--density))' }}>
          <ProtoPill>● 未启动 · 模拟盘待 Preflight 全绿</ProtoPill>
          <ProtoPill>策略绑定：{latest ? String(latest.selection_module ?? '').split(' ').pop() || DSH : DSH}</ProtoPill>
          <ProtoPill>撮合规则：T+1</ProtoPill>
          <span style={{ flex: 1 }} />
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.3fr', gap: 'calc(8px * var(--density))' }}>
          {/* 启动自检 Preflight（9 项清单——自检引擎未接入，如实空态占位） */}
          <Card size="small" title="启动自检 Preflight" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>9 项 · 全绿才允许启动</span>}>
            <div style={{ minHeight: 160 }}>
              {Array.from({ length: 9 }).map((_, i) => (
                <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 'calc(8px * var(--density))', padding: 'calc(6px * var(--density)) 0', borderBottom: '1px solid var(--border-light)' }}>
                  <span style={{ width: 34, color: 'var(--text-muted)', fontSize: 11 }}>{i + 1}/9</span>
                  <span style={{ flex: 1, color: 'var(--text-secondary)', fontSize: 12 }}>{DSH}</span>
                  <ProtoTag tone="gray">{DSH}</ProtoTag>
                </div>
              ))}
              <Note text="Preflight 自检项属模拟盘链路数据（自检引擎无端点）——如实 —，禁 mock 绿灯" />
            </div>
          </Card>

          <div>
            {/* 模拟账户（sg：sim/runs 最新 run 实值） */}
            <Card size="small" title="模拟账户" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>正式运行后填充</span>} style={{ marginBottom: 'calc(8px * var(--density))' }}>
              <SgGrid cols={3} items={[
                { k: '最新 run', v: latest ? String(latest.run_id) : DSH },
                { k: '运行时间', v: latest ? String(latest.ts ?? DSH).replace('T', ' ') : DSH },
                { k: '候选/信号', v: latest ? `${latest.n_codes ?? DSH} / ${latest.n_internal_signals ?? DSH}` : DSH },
              ]} />
              <Note text="sim/runs 试运行留痕实值；模拟账户权益属模拟盘运行数据（未启动）——如实 —" />
            </Card>

            {/* DS-DEV-291：SIM 模拟成交（旧模拟数据归模拟盘，不与 live 实盘混） */}
            {/* 链路时延与对账 3 列（列序：环节/时延结果/说明） */}
            <Card size="small" title="链路时延与对账" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击行看口径</span>}>
              <Table
                rowKey={(r: any) => r.k} size="small" bordered pagination={false} dataSource={[]}
                onRow={(r: any) => ({ onClick: () => setDetail({ kind: 'latency', title: `链路环节 · ${r.name ?? r.a ?? ''}`, row: r }), style: { cursor: 'pointer' } })}
                locale={{ emptyText: '链路时延打点属模拟盘运行数据（未启动）——如实空态（禁 mock）' }}
                columns={[
                  { title: '环节', dataIndex: 'a', render: () => DSH },
                  { title: '时延 / 结果', dataIndex: 'b', render: () => DSH },
                  { title: '说明', dataIndex: 'c', render: () => DSH },
                ]}
              />
            </Card>
          </div>
        </div>

        <Card size="small" title="模拟成交（SIM · 旧模拟数据）" style={{ marginTop: 'calc(8px * var(--density))' }}
          extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{simTradeLog.length} 笔 · 仅供研究，不与 live 实盘混</span>}>
          <Table
            rowKey={(r: any) => r.id} size="small" bordered pagination={{ pageSize: 8, showSizeChanger: false }}
            scroll={{ x: 'max-content' }}
            dataSource={simTradeLog}
            locale={{ emptyText: 'SIM 无成交（如实空态）' }}
            columns={[
              { title: '开仓日', dataIndex: 'entry_date', width: 100, render: (v: string | null) => v ?? DSH },
              { title: '方向', dataIndex: 'direction', width: 60, render: (v: string | null) => v === 'long' ? '多' : v === 'short' ? '空' : (v ?? DSH) },
              { title: '代码', dataIndex: 'code', width: 110 },
              { title: '开仓价', dataIndex: 'entry_price', width: 80, render: (v: number | null) => v != null ? Number(v).toFixed(2) : DSH },
              { title: '净盈亏', dataIndex: 'net_pnl', width: 90, render: (v: number | null) => <span style={{ color: chgColor(Number(v)), fontVariantNumeric: 'tabular-nums' }}>{v != null ? `${Number(v) >= 0 ? '+' : ''}${Number(v).toFixed(2)}` : DSH}</span> },
              { title: '执行状态', dataIndex: 'execution_status', width: 96, render: (v: string | null) => v ?? DSH },
            ]}
          />
          <Note text="SIM 模拟数据（data/fusiontrader_sim.db trade_log）单独归此页；实盘页只引 live 库，二者不混。" />
        </Card>
      </>
    );
  };

  const titleMap: Record<string, string> = { perf: '回测绩效与参数', siglib: '信号库', paper: '模拟盘' };

  return (
    <Card
      title={titleMap[sub] ?? '验证'}
      extra={<Tag color="warning">{UNVERIFIED}</Tag>}
      style={{ height: '100%', display: 'flex', flexDirection: 'column' }}
      loading={loading && !config}
    >
      <div style={{ flex: 1, overflow: 'auto', padding: 'calc(10px * var(--density))' }}>
        {sub === 'perf' && renderPerf()}
        {sub === 'siglib' && renderSiglib()}
        {sub === 'paper' && renderPaper()}
      </div>
      {/* DS-DEV-087：B 类行/格点击明细（分年度→当年月度明细、热力图→当月、链路→口径） */}
      <Drawer open={!!detail} title={detail?.title} width={520} placement="right" onClose={() => setDetail(null)} destroyOnClose>
        {detail?.kind === 'year' && (
          <div>
            <SgGrid cols={3} items={[
              { k: '年度', v: detail.row?.year ?? DSH },
              { k: '策略', v: fmtPct(detail.row?.stratRet ?? null, 1) },
              { k: '基准', v: fmtPct(detail.row?.benchRet ?? null, 1) },
              { k: '超额', v: fmtPct(detail.row?.excess ?? null, 1) },
              { k: '最大回撤', v: fmtPct(detail.row?.maxDD ?? null, 1) },
              { k: '笔数', v: detail.row?.nTrades ?? DSH },
            ]} />
            <Table
              rowKey="month" size="small" bordered pagination={false}
              dataSource={heatmap.find((h) => h.year === detail.row?.year)?.months ?? []}
              locale={{ emptyText: '该年无月度权益数据（如实空态）' }}
              columns={[
                { title: '月份', dataIndex: 'month', width: 88, render: (v: number) => `${v} 月` },
                { title: '收益', dataIndex: 'ret', render: (v: number | null) => <span style={{ color: chgColor(v), fontVariantNumeric: 'tabular-nums' }}>{v != null ? `${v >= 0 ? '+' : ''}${(v * 100).toFixed(2)}%` : DSH}</span> },
              ]}
            />
            <Note text="月度收益=equity_curve 月末净值环比；年度策略收益=月度连乘，基准=同窗指数首末。" />
          </div>
        )}
        {detail?.kind === 'param' && (
          <div>
            <SgGrid cols={3} items={[
              { k: 'topN', v: detail.row?.top_n ?? DSH },
              { k: '止损线', v: detail.row?.stop_loss_pct != null ? `${detail.row.stop_loss_pct}%` : DSH },
              { k: '年化收益', v: detail.row?.annual_return_pct != null ? `${Number(detail.row.annual_return_pct).toFixed(2)}%` : DSH },
              { k: '最大回撤', v: detail.row?.max_drawdown != null ? fmtPct(detail.row.max_drawdown, 1) : DSH },
              { k: '夏普', v: detail.row?.sharpe != null ? Number(detail.row.sharpe).toFixed(3) : DSH },
              { k: '笔数', v: detail.row?.n_trades ?? DSH },
              { k: '触发止损笔数', v: detail.row?.n_stop_loss_trades ?? DSH },
              { k: '窗口', v: [paramGrid?.start, paramGrid?.end].filter(Boolean).join(' ~ ') || DSH },
              { k: '口径', v: paramGrid?.verification_status ?? DSH },
            ]} />
            {paramGrid?.caveat ? <Note text={`口径说明：${paramGrid.caveat}`} /> : null}
            <Note text="数值取自 /api/backtest/parameter-grid 同一条 item；止损按日收盘口径，网格真实但未做生产校准。" />
          </div>
        )}
        {detail?.kind === 'month' && (
          <div>
            <SgGrid cols={3} items={[
              { k: '年份', v: detail.row?.year ?? DSH },
              { k: '月份', v: detail.row?.month != null ? `${detail.row.month} 月` : DSH },
              { k: '收益', v: detail.row?.ret != null ? `${Number(detail.row.ret) >= 0 ? '+' : ''}${Number(detail.row.ret).toFixed(2)}%` : DSH },
            ]} />
            <Note text="当月收益=该月最后交易日权益 / 上月最后交易日权益 − 1（heatmap 实值）；首月无上月基准显示 —。" />
          </div>
        )}
        {detail?.kind === 'latency' && (
          <div>
            <Note text="链路时延=模拟盘各环节打点（信号→撮合→落库→对账），当前模拟盘未启动、无打点数据，如实空态；口径为各环节时间戳差值，不含网络抖动重试。" />
          </div>
        )}
      </Drawer>
    </Card>
  );
};

export default BacktestView;