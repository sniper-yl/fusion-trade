/** 回测页（D-2）：消费 /api/backtest/* 事实台账版；参数优化替换为空态卡 */
import React, { useEffect, useRef, useState } from 'react';
import { Card, Row, Col, Statistic, Table, Tabs, Empty, Tag, Space, Divider, Spin, Typography, Select } from 'antd';
import * as echarts from 'echarts';
import { api, type BacktestConfigResp, type BacktestEquityResp, type BacktestTradesResp, type BacktestUnfilledResp, type BacktestReplayResp } from '../api';
import { BACKTEST, UNVERIFIED, OOS_SEAL_DATE } from '../copy';
import { useApp } from '../context/AppContext';
import { LazyChart, tokenColor } from './common/LazyChart';

const { Text } = Typography;

export const BacktestView: React.FC = () => {
  const { state } = useApp();  // DS-DEV-074：按 activeSub 分支
  const [config, setConfig] = useState<BacktestConfigResp | null>(null);
  const [equity, setEquity] = useState<BacktestEquityResp | null>(null);
  const [trades, setTrades] = useState<BacktestTradesResp | null>(null);
  const [unfilled, setUnfilled] = useState<BacktestUnfilledResp | null>(null);
  const [replay, setReplay] = useState<BacktestReplayResp | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const chartRef = useRef<HTMLDivElement>(null);
  // DS-DEV-067：基准叠加（默认沪深300 sh000300，可切换）+ 月度热力图 ref
  const [benchmarkCode, setBenchmarkCode] = useState<string>('sh000300');
  const [benchmarkKline, setBenchmarkKline] = useState<{ trade_date: string; close: number }[]>([]);
  // DS-DEV-075：信号台账（siglib 子页接线；只读，R-C1 禁展示 confidence/trigger_factor/position_suggestion）
  const [signalsData, setSignalsData] = useState<any>(null);
  const heatmapRef = useRef<HTMLDivElement>(null);
  // DS-DEV-067：月度收益热力图数据（年×月，纯计算自 equity_curve）
  const [heatmap, setHeatmap] = useState<{ year: string; months: { month: number; ret: number | null }[] }[]>([]);

  useEffect(() => {
    const load = async () => {
      setLoading(true); setError('');
      try {
        const c = await api.backtestConfig();
        setConfig(c);
        const runId = 's3_threshold';
        const [e, t, u, r] = await Promise.all([
          api.backtestEquity(runId).catch(() => null),
          api.backtestTrades(runId).catch(() => null),
          api.backtestUnfilled(runId).catch(() => null),
          api.backtestReplay(runId).catch(() => null),
        ]);
        setEquity(e); setTrades(t); setUnfilled(u); setReplay(r);
        // DS-DEV-067：基准序列（只读；无数据如实空态，禁 mock）
        try {
          const b = await api.indexBenchmark('sh000300');
          setBenchmarkKline(b.kline ?? []);
        } catch {
          setBenchmarkKline([]);
        }
        // DS-DEV-075：信号台账并行拉取（siglib 子页；无数据如实空态，禁 mock）
        api.signals().then(setSignalsData).catch(() => setSignalsData(null));
      } catch (e) { setError(String(e)); }
      finally { setLoading(false); }
    };
    void load();
  }, []);

  // DS-DEV-067：基准切换（≥2 指数实测）
  const switchBenchmark = async (code: string) => {
    setBenchmarkCode(code);
    try {
      const b = await api.indexBenchmark(code);
      setBenchmarkKline(b.kline ?? []);
    } catch {
      setBenchmarkKline([]);
    }
  };

  // 净值图（ECharts 双轴 + OOS 封存区间视觉分隔）
  useEffect(() => {
    if (!chartRef.current || !equity || equity.equity_curve.length === 0) return;
    const chart = echarts.init(chartRef.current);
    const dates = equity.equity_curve.map(p => p.d);
    const values = equity.equity_curve.map(p => p.equity);
    // DS-DEV-057 病灶②：轴标签灰字 #6b7280 硬编码 → 读 --text-muted token
    // （ECharts canvas 不消费 CSS var()，须 JS 读 token 值；U-1 强制 dark，主题不切）
    const mutedColor = getComputedStyle(document.documentElement).getPropertyValue('--text-muted').trim() || '#7f8a9a';
    // DS-DEV-058 批B：ECharts 13 token getComputedStyle 输入（主题切换自适应，与 TradingChart 同口径）
    const echartsColors = {
      bg: getComputedStyle(document.documentElement).getPropertyValue('--echarts-bg').trim() || '#ffffff',
      text: getComputedStyle(document.documentElement).getPropertyValue('--echarts-text').trim() || '#1f2328',
      gridLine: getComputedStyle(document.documentElement).getPropertyValue('--echarts-grid-line').trim() || 'rgba(37,45,56,0.6)',
      axisLine: getComputedStyle(document.documentElement).getPropertyValue('--echarts-axis-line').trim() || '#252d38',
      kUp: getComputedStyle(document.documentElement).getPropertyValue('--echarts-k-up').trim() || '#e5484d',
      kDown: getComputedStyle(document.documentElement).getPropertyValue('--echarts-k-down').trim() || '#18a058',
      ma5: getComputedStyle(document.documentElement).getPropertyValue('--echarts-ma5').trim() || '#2f6fed',
      ma10: getComputedStyle(document.documentElement).getPropertyValue('--echarts-ma10').trim() || '#f0a020',
      ma20: getComputedStyle(document.documentElement).getPropertyValue('--echarts-ma20').trim() || '#a030a0',
      ma60: getComputedStyle(document.documentElement).getPropertyValue('--echarts-ma60').trim() || '#606060',
      volUp: getComputedStyle(document.documentElement).getPropertyValue('--echarts-volume-up').trim() || 'rgba(229,72,77,0.6)',
      volDown: getComputedStyle(document.documentElement).getPropertyValue('--echarts-volume-down').trim() || 'rgba(24,160,88,0.6)',
      crosshair: getComputedStyle(document.documentElement).getPropertyValue('--echarts-crosshair').trim() || '#6b7686',
    };
    // X-11：OOS 边界取 copy.ts OOS_SEAL_DATE 唯一源常量（不散落日期字面量）
    const oosStart = dates.findIndex(d => d > OOS_SEAL_DATE);

    // DS-DEV-067：基准叠加（同起点归一化）+ 超额收益线（绝对 − 基准）
    // 窗口对齐：基准缺失日断点如实（禁插值补齐，R1 红线）
    let benchNorm: (number | null)[] = [];
    let excess: (number | null)[] = [];
    if (benchmarkKline.length > 0) {
      const benchMap = new Map(benchmarkKline.map(b => [b.trade_date, b.close]));
      const firstBench = benchmarkKline[0].close;
      benchNorm = dates.map(d => {
        const bc = benchMap.get(d);
        return bc !== undefined ? bc / firstBench : null;
      });
      excess = values.map((v, i) => {
        const bn = benchNorm[i];
        return bn !== null ? v - bn : null;
      });
    }

    const series: any[] = [{
      name: '净值', type: 'line', data: values, smooth: false, showSymbol: false,
      // DS-DEV-064：硬编码 #c0392b → echartsColors.kUp（canvas 不消费 CSS var()，沿 057/058 口径）
      lineStyle: { color: echartsColors.kUp, width: 2 }, itemStyle: { color: echartsColors.kUp },
    }];
    // DS-DEV-067：基准归一化线（蓝虚线）+ 超额收益线（绿面积）
    if (benchmarkKline.length > 0) {
      series.push({
        name: '基准', type: 'line', data: benchNorm.map(v => v !== null ? Number(v.toFixed(6)) : null),
        smooth: false, showSymbol: false,
        lineStyle: { color: echartsColors.ma20, width: 1.5, type: 'dashed' },
      });
      series.push({
        name: '超额', type: 'line', data: excess.map(v => v !== null ? Number(v.toFixed(6)) : null),
        smooth: false, showSymbol: false,
        areaStyle: { color: echartsColors.kDown, opacity: 0.12 },
        lineStyle: { color: echartsColors.kDown, width: 1 },
      });
    }
    const markArea = oosStart >= 0 ? {
      silent: true,
      itemStyle: { color: 'rgba(150,150,150,0.12)' },
      data: [[{ xAxis: dates[oosStart] }, { xAxis: dates[dates.length - 1] }]],
    } : undefined;

    chart.setOption({
      // DS-DEV-058 批B：净值图 echarts token 消费（getComputedStyle 注入，主题切换自适应）
      backgroundColor: echartsColors.bg,
      textStyle: { color: echartsColors.text },
      grid: { left: 64, right: 24, top: 32, bottom: 44 },
      tooltip: { trigger: 'axis', textStyle: { color: echartsColors.text } },
      // DS-DEV-067：legend 随基准叠加动态扩展（有基准才显基准/超额线）
      legend: { data: benchmarkKline.length > 0 ? ['净值', '基准', '超额'] : ['净值'], textStyle: { color: mutedColor } },
      xAxis: {
        type: 'category', data: dates, boundaryGap: false,
        // ECharts fontSize 仅收数值（禁 var() 字符串，同 antd zIndexPopupBase 豁免口径）
        axisLabel: { color: mutedColor, fontSize: 10, rotate: 40 },
        axisLine: { lineStyle: { color: echartsColors.axisLine } },
      },
      yAxis: {
        type: 'value', scale: true,
        axisLabel: { color: mutedColor, fontSize: 10 },
        splitLine: { lineStyle: { color: echartsColors.gridLine } },
      },
      series: series.map(s => ({ ...s, markArea })),
    });
    const onResize = () => chart.resize();
    window.addEventListener('resize', onResize);
    return () => { window.removeEventListener('resize', onResize); chart.dispose(); };
  }, [equity]);

  // DS-DEV-067：月度收益热力图——equity_curve 按月聚合纯计算（月末净值 → 月度收益率）
  useEffect(() => {
    if (!equity || equity.equity_curve.length === 0) { setHeatmap([]); return; }
    const curve = equity.equity_curve;
    // 按年月分组：每月取最后一个净值（月末值；曲线升序，后写覆盖先写）
    const byYM = new Map<string, { d: string; eq: number }>();
    for (const p of curve) {
      byYM.set(p.d.slice(0, 7), { d: p.d, eq: p.equity }); // YYYY-MM
    }
    const sorted = [...byYM.entries()].sort((a, b) => a[0].localeCompare(b[0]));
    // 月度收益 = 当月末净值 / 上月末净值 − 1；首月无上月基准 → null（如实，禁假）
    const rows = sorted.map(([ym, { eq }], i) => {
      const prev = i > 0 ? sorted[i - 1][1].eq : null;
      return { year: ym.slice(0, 4), month: Number(ym.slice(5, 7)), ret: prev !== null ? (eq / prev - 1) : null };
    });
    // 年×月矩阵（缺月不补格——如实断点）
    const years = [...new Set(rows.map(r => r.year))].sort();
    setHeatmap(years.map(y => ({
      year: y,
      months: rows.filter(r => r.year === y).map(r => ({ month: r.month, ret: r.ret })),
    })));
  }, [equity]);

  const pct = (v: number | undefined) => v === undefined ? '—' : `${(v * 100).toFixed(2)}%`;

  // DS-DEV-074：子页内容区分——perf/siglib/paper 互异
  const sub = state.activeSub;

  return (
    <>
    {sub === 'perf' && (
    <Card title={BACKTEST.title} extra={<Tag color="warning">{UNVERIFIED}</Tag>} style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ padding: 'calc(8px * var(--density)) calc(12px * var(--density))', borderBottom: '1px solid var(--border-light)', background: 'var(--bg-tertiary)' }}>
        <Caption text={BACKTEST.desc} />
      </div>
      <div style={{ flex: 1, overflow: 'auto', padding: 'calc(12px * var(--density))' }}>
        {loading && <Spin tip="加载中..." style={{ textAlign: 'center', marginTop: 'calc(40px * var(--density))' }} />}
        {error && <Text type="danger">{error}</Text>}

        {/* 配置条 + 指标卡 */}
        {config && (
          <>
            <Card title={BACKTEST.configTitle} style={{ marginBottom: 'calc(16px * var(--density))' }}>
              <Row gutter={16}>
                <Col span={6}><Statistic title={BACKTEST.configStrategy} value={config.strategy || '—'} /></Col>
                <Col span={6}><Statistic title={BACKTEST.configPeriod} value={`${config.start_date || '—'} ~ ${config.end_date || '—'}`} /></Col>
                <Col span={6}><Statistic title={BACKTEST.configCapital} value={config.initial_capital ?? '—'} /></Col>
                <Col span={6}><Statistic title={BACKTEST.configSlippage} value={config.slippage ?? '—'} /></Col>
              </Row>
              {config.oos_seal && (
                <div style={{ marginTop: 'calc(8px * var(--density))' }}>
                  <Tag color="orange">{BACKTEST.oosSeal}</Tag>
                </div>
              )}
            </Card>

            <Row gutter={16} style={{ marginBottom: 'calc(16px * var(--density))' }}>
              <Col span={4}><Statistic title={BACKTEST.kpiTotalReturn} value={pct(config.total_return)} /></Col>
              <Col span={4}><Statistic title={BACKTEST.kpiAnnualReturn} value={pct(config.annual_return)} /></Col>
              <Col span={4}><Statistic title={BACKTEST.kpiMaxDD} value={pct(config.max_drawdown)} /></Col>
              <Col span={4}><Statistic title={BACKTEST.kpiSharpe} value={(config.sharpe ?? 0).toFixed(3)} /></Col>
              <Col span={4}><Statistic title={BACKTEST.kpiWinRate} value={pct(config.win_rate)} /></Col>
              <Col span={4}><Statistic title={BACKTEST.kpiTrades} value={config.n_trades ?? 0} suffix={`(+${config.n_unfilled ?? 0}未成交)`} /></Col>
            </Row>

            {/* 净值图（DS-DEV-067：基准叠加双线 + 超额收益线） */}
            <Card
              title={
                <Space>
                  {BACKTEST.equityTitle}
                  {/* DS-DEV-067：基准切换（沪深300/上证/中证500/中证1000，index_benchmark 只读） */}
                  <Select
                    size="small"
                    value={benchmarkCode}
                    onChange={switchBenchmark}
                    style={{ width: 130 }}
                    options={[
                      { value: 'sh000300', label: '沪深300' },
                      { value: 'sh000001', label: '上证指数' },
                      { value: 'sh000905', label: '中证500' },
                      { value: 'sh000852', label: '中证1000' },
                    ]}
                  />
                </Space>
              }
              style={{ marginBottom: 'calc(16px * var(--density))' }}
            >
              <Caption text={BACKTEST.equityOOSCaption} />
              {equity && equity.equity_curve.length > 0 ? (
                <div ref={chartRef} style={{ height: 300, width: '100%' }} />
              ) : <Empty description="净值曲线暂无数据" />}
            </Card>

            {/* DS-DEV-067：月度收益热力图（年×月，红涨绿跌同项目口径；纯计算自 equity_curve） */}
            {heatmap.length > 0 && (
              <Card title="月度收益热力图（年×月，红涨绿跌）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
                <Table
                  size="small"
                  pagination={false}
                  rowKey="year"
                  dataSource={heatmap}
                  columns={[
                    { title: '年份', dataIndex: 'year', width: 64 },
                    {
                      title: '月度收益',
                      dataIndex: 'months',
                      render: (months: { month: number; ret: number | null }[]) => (
                        <Space size={4} wrap>
                          {months.map(m => (
                            <Tag key={m.month} color={m.ret === null ? 'default' : (m.ret >= 0 ? 'red' : 'green')}>
                              {m.month}月 {m.ret === null ? '—' : `${(m.ret * 100).toFixed(2)}%`}
                            </Tag>
                          ))}
                        </Space>
                      ),
                    },
                  ]}
                />
              </Card>
            )}

            {/* DS-DEV-076：月度收益热力图 ECharts 实例（mheat，spec §3.1 决策3 懒初始化） */}
            <Card title="月度收益热力图（mheat）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
              <LazyChart
                dataKey="bt:perf:mheat"
                height={220}
                emptyText="月度热力需 equity_curve 数据（当前无回测权益数据）——如实空态，禁 mock"
                buildOption={() => {
                  if (!heatmap || heatmap.length === 0) return null;
                  const years = heatmap.map((h) => h.year);
                  const data: [number, number, number][] = [];
                  heatmap.forEach((h, yi) => h.months.forEach((m) => { if (m.ret !== null) data.push([m.month - 1, yi, Number((m.ret * 100).toFixed(2))]); }));
                  return {
                    backgroundColor: 'transparent',
                    tooltip: { position: 'top' },
                    grid: { left: 56, right: 24, top: 24, bottom: 40 },
                    xAxis: { type: 'category', data: Array.from({ length: 12 }, (_, i) => `${i + 1}月`), axisLabel: { color: tokenColor('--text-muted', '#7f8a9a'), fontSize: 10 } },
                    yAxis: { type: 'category', data: years, axisLabel: { color: tokenColor('--text-muted', '#7f8a9a'), fontSize: 10 } },
                    visualMap: { min: -20, max: 20, calculable: false, orient: 'horizontal', left: 'center', bottom: 0, inRange: { color: [tokenColor('--color-green', '#18a058'), tokenColor('--bg-hover', '#1c232c'), tokenColor('--color-red', '#e5484d')] }, textStyle: { color: tokenColor('--text-secondary', '#95a1b0') } },
                    series: [{ name: '月度收益%', type: 'heatmap', data, label: { show: false } }],
                  };
                }}
              />
            </Card>

            {/* DS-DEV-076：参数敏感性热力（pheat）——参数扫描数据属数据层（§8 非目标），无端点如实空态 */}
            <Card title="参数敏感性（pheat）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
              <LazyChart
                dataKey="bt:perf:pheat"
                height={200}
                emptyText="参数敏感性需参数扫描回测数据（§8 非目标：不新增数据层/后端）——如实空态，禁照抄原型示意值"
                buildOption={() => null}
              />
            </Card>

            {/* DS-DEV-076：分年度与基准卡 */}
            <Card title="分年度与基准" style={{ marginBottom: 'calc(16px * var(--density))' }}>
              {heatmap.length > 0 ? (
                <Table
                  size="small" bordered pagination={false} rowKey="year"
                  dataSource={heatmap.map((h) => ({
                    year: h.year,
                    ytd: h.months.reduce((a, m) => a + (m.ret ?? 0), 0),
                    months: h.months.filter((m) => m.ret !== null).length,
                  }))}
                  columns={[
                    { title: '年份', dataIndex: 'year', width: 70 },
                    { title: '年度累计%', render: (_: any, r: any) => `${(r.ytd * 100).toFixed(2)}%` },
                    { title: '有效月数', dataIndex: 'months', width: 90 },
                    { title: '基准对照', render: () => <Text type="secondary">基准曲线见净值曲线叠加（067）</Text> },
                    { title: '超额', render: () => '—' },
                    { title: '备注', render: () => <Text type="secondary">分年度基准逐列需 index_benchmark 对齐（067 已接）</Text> },
                  ]}
                />
              ) : <Empty description="无权益数据（如实空态）" />}
            </Card>

            {/* DS-DEV-076：最近成交卡（7 列，接 backtest_trades 真实数据） */}
            <Card title="最近成交" style={{ marginBottom: 'calc(16px * var(--density))' }}>
              {trades && trades.trades && trades.trades.length > 0 ? (
                <Table
                  rowKey={(r: any) => `${r.code}-${r.entry_date}-${r.exit_date}`} size="small" bordered
                  pagination={{ pageSize: 8, showSizeChanger: false }}
                  dataSource={trades.trades.slice(0, 20)}
                  columns={[
                    { title: '代码', dataIndex: 'code', width: 110 },
                    { title: '方向', dataIndex: 'direction', width: 70 },
                    { title: '开仓日', dataIndex: 'entry_date', width: 110 },
                    { title: '平仓日', dataIndex: 'exit_date', width: 110 },
                    { title: '收益率', render: (_: any, r: any) => r.return == null ? '—' : `${(Number(r.return) * 100).toFixed(2)}%`, width: 90 },
                    { title: '持有天', dataIndex: 'holding_days', width: 80, render: (v: number | null) => v ?? '—' },
                    { title: '离场原因', dataIndex: 'exit_reason' },
                  ]}
                />
              ) : <Empty description="无成交数据（如实空态，禁 mock）" />}
            </Card>

            {/* 子页 */}
            <Card>
              <Tabs items={[
                { key: 'trades', label: BACKTEST.tabTrades, children: (
                  <Table
                    rowKey="id" size="small" bordered
                    dataSource={trades?.trades ?? []}
                    pagination={{ pageSize: 8, showSizeChanger: false }}
                    columns={[
                      { title: '代码', dataIndex: 'code' },
                      { title: '方向', dataIndex: 'direction' },
                      { title: '开仓日', dataIndex: 'entry_date' },
                      { title: '平仓日', dataIndex: 'exit_date' },
                      { title: '开仓价', dataIndex: 'entry_price' },
                      { title: '平仓价', dataIndex: 'exit_price' },
                      { title: '股数', dataIndex: 'shares' },
                      { title: '盈亏', dataIndex: 'pnl' },
                      { title: '收益率', dataIndex: 'return' },
                      { title: '持仓天数', dataIndex: 'holding_days' },
                      { title: '离场', dataIndex: 'exit_reason' },
                    ]}
                  />
                )},
                { key: 'unfilled', label: BACKTEST.tabUnfilled, children: (
                  <>
                    <Table
                      rowKey="signal_date" size="small" bordered
                      dataSource={unfilled?.unfilled ?? []}
                      pagination={false}
                      columns={[
                        { title: '信号日', dataIndex: 'signal_date' },
                        { title: '信号类型', dataIndex: 'signal_type' },
                        { title: '未成交原因', dataIndex: 'reason' },
                      ]}
                    />
                    <Divider />
                    <Table
                      rowKey="reason_abandoned" size="small" bordered
                      dataSource={unfilled?.abandoned ?? []}
                      pagination={false}
                      columns={[
                        { title: '放弃原因', dataIndex: 'reason_abandoned' },
                        { title: '后续 5d 收益', dataIndex: 'subsequent_return_5d' },
                        { title: '后续 10d 收益', dataIndex: 'subsequent_return_10d' },
                        { title: '机会成本', dataIndex: 'opportunity_cost' },
                      ]}
                    />
                  </>
                )},
                { key: 'paramOpt', label: BACKTEST.tabParamOpt, children: (
                  <Empty description={BACKTEST.paramOptEmpty} style={{ padding: 'calc(40px * var(--density))' }} />
                )},
                { key: 'replay', label: BACKTEST.tabReplay, children: replay ? (
                  <Row gutter={16}>
                    <Col span={6}><Statistic title="回测胜率" value={pct(replay.bt_win_rate)} /></Col>
                    <Col span={6}><Statistic title="实盘胜率" value={pct(replay.rl_win_rate)} /></Col>
                    <Col span={6}><Statistic title="回测均值" value={replay.bt_avg_return.toFixed(2)} /></Col>
                    <Col span={6}><Statistic title="实盘均值" value={replay.rl_avg_return.toFixed(2)} /></Col>
                  </Row>
                ) : <Empty description="暂无对照数据" />},
              ]} />
            </Card>
          </>
        )}
      </div>
    </Card>
    )}

    {sub === 'siglib' && (
      <Card title="信号库（siglib）" extra={<Tag color="warning">{UNVERIFIED}</Tag>} style={{ height: '100%' }}>
        <div style={{ flex: 1, overflow: 'auto', padding: 'calc(12px * var(--density))' }}>
          <Card size="small" title="信号统计" style={{ marginBottom: 'calc(16px * var(--density))' }}>
            {signalsData && signalsData.count > 0 ? (
              <Row gutter={16}>
                <Col span={6}><Statistic title="信号条数" value={signalsData.count} /></Col>
                <Col span={6}><Statistic title="数据日期" value={signalsData.data_date ?? '—'} /></Col>
                <Col span={6}><Statistic title="距今(交易日)" value={signalsData.data_date_lag ?? '—'} /></Col>
                <Col span={6}><Text type="secondary" style={{ fontSize: 11 }}>命中率需信号结果回填字段（signals 表无 outcome 列）——如实不可计算，禁编造</Text></Col>
              </Row>
            ) : signalsData ? (
              <Empty description="该数据日无信号记录（如实空态）" />
            ) : <Empty description="信号数据加载中…" />}
          </Card>
          <Card size="small" title="信号台账（8 列；信号价/现价/5日收益/结果待 DS-DE-287 回填，当前如实「—」不填 0）">
            {signalsData && signalsData.items && signalsData.items.length > 0 ? (
              <>
                {/* DS-DEV-076：pill 条（信号类型分布，事实计数） */}
                <div style={{ display: 'flex', gap: 'calc(6px * var(--density))', flexWrap: 'wrap', marginBottom: 'calc(8px * var(--density))' }}>
                  {Object.entries((signalsData.items as any[]).reduce((acc: Record<string, number>, it: any) => { acc[it.signal_type] = (acc[it.signal_type] || 0) + 1; return acc; }, {} as Record<string, number>)).map(([tp, n]) => (
                    <Tag key={tp}>{tp} · {n}</Tag>
                  ))}
                </div>
                <Table
                  rowKey="id" size="small" bordered
                  pagination={{ pageSize: 10, showSizeChanger: false }}
                  scroll={{ x: 'max-content' }}
                  dataSource={signalsData.items}
                  columns={[
                    { title: '日期', dataIndex: 'data_date', width: 100 },
                    { title: '代码名称', render: (_: any, r: any) => r.code, width: 120 },
                    { title: '方向', dataIndex: 'signal_type', width: 70 },
                    { title: '依据批次', dataIndex: 'source', width: 120 },
                    { title: '信号价', render: () => '—', width: 80 },
                    { title: '现价', render: () => '—', width: 80 },
                    { title: '5日收益', render: () => '—', width: 90 },
                    { title: '结果', render: () => '—', width: 80 },
                  ]}
                />
              </>
            ) : signalsData ? (
              <Empty description="无信号台账（如实空态，禁 mock）" />
            ) : <Empty description="加载中…" />}
          </Card>
          {/* DS-DEV-076：前向收益分布（fwdhist）——依赖 287 信号结果回填，当前如实空态 */}
          <Card size="small" title="前向收益分布（fwdhist）" style={{ marginTop: 'calc(16px * var(--density))' }}>
            <LazyChart
              dataKey="bt:siglib:fwdhist"
              height={200}
              emptyText="前向收益分布需信号结果回填（DS-DE-287 供数据层）——UI 结构先行，如实空态，禁 mock"
              buildOption={() => null}
            />
          </Card>
        </div>
      </Card>
    )}

    {sub === 'paper' && (
      <Card title="模拟盘（paper）" extra={<Tag color="warning">{UNVERIFIED}</Tag>} style={{ height: '100%' }}>
        <Card size="small" title="Preflight 自检" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="Preflight 自检项属模拟盘链路数据，本视图未接（§8 非目标）——如实空态，禁 mock" />
        </Card>
        <Card size="small" title="模拟账户 / 链路时延" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Empty description="模拟账户与链路时延本视图未接——如实空态" />
        </Card>
      </Card>
    )}
    </>
  );
};

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 'calc(12px * var(--density))' }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}
