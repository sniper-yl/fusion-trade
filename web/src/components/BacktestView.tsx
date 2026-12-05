/** 回测页（D-2）：消费 /api/backtest/* 事实台账版；参数优化替换为空态卡 */
import React, { useEffect, useRef, useState } from 'react';
import { Card, Row, Col, Statistic, Table, Tabs, Empty, Tag, Space, Divider, Spin, Typography } from 'antd';
import * as echarts from 'echarts';
import { api, type BacktestConfigResp, type BacktestEquityResp, type BacktestTradesResp, type BacktestUnfilledResp, type BacktestReplayResp } from '../api';
import { BACKTEST, UNVERIFIED, OOS_SEAL_DATE } from '../copy';

const { Text } = Typography;

export const BacktestView: React.FC = () => {
  const [config, setConfig] = useState<BacktestConfigResp | null>(null);
  const [equity, setEquity] = useState<BacktestEquityResp | null>(null);
  const [trades, setTrades] = useState<BacktestTradesResp | null>(null);
  const [unfilled, setUnfilled] = useState<BacktestUnfilledResp | null>(null);
  const [replay, setReplay] = useState<BacktestReplayResp | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const chartRef = useRef<HTMLDivElement>(null);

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
      } catch (e) { setError(String(e)); }
      finally { setLoading(false); }
    };
    void load();
  }, []);

  // 净值图（ECharts 双轴 + OOS 封存区间视觉分隔）
  useEffect(() => {
    if (!chartRef.current || !equity || equity.equity_curve.length === 0) return;
    const chart = echarts.init(chartRef.current);
    const dates = equity.equity_curve.map(p => p.d);
    const values = equity.equity_curve.map(p => p.equity);
    // DS-DEV-057 病灶②：轴标签灰字 #6b7280 硬编码 → 读 --text-muted token
    // （ECharts canvas 不消费 CSS var()，须 JS 读 token 值；U-1 强制 dark，主题不切）
    const mutedColor = getComputedStyle(document.documentElement).getPropertyValue('--text-muted').trim() || '#7f8a9a';
    // X-11：OOS 边界取 copy.ts OOS_SEAL_DATE 唯一源常量（不散落日期字面量）
    const oosStart = dates.findIndex(d => d > OOS_SEAL_DATE);

    const series: any[] = [{
      name: '净值', type: 'line', data: values, smooth: false, showSymbol: false,
      lineStyle: { color: '#c0392b', width: 2 }, itemStyle: { color: '#c0392b' },
    }];
    const markArea = oosStart >= 0 ? {
      silent: true,
      itemStyle: { color: 'rgba(150,150,150,0.12)' },
      data: [[{ xAxis: dates[oosStart] }, { xAxis: dates[dates.length - 1] }]],
    } : undefined;

    chart.setOption({
      backgroundColor: 'transparent',
      textStyle: { color: '#1f2937' },
      grid: { left: 64, right: 24, top: 32, bottom: 44 },
      tooltip: { trigger: 'axis', textStyle: { color: '#1f2937' } },
      legend: { data: ['净值'], textStyle: { color: mutedColor } },
      xAxis: {
        type: 'category', data: dates, boundaryGap: false,
        axisLabel: { color: mutedColor, fontSize: 10, rotate: 40 },
        axisLine: { lineStyle: { color: '#d1d5db' } },
      },
      yAxis: {
        type: 'value', scale: true,
        axisLabel: { color: mutedColor, fontSize: 10 },
        splitLine: { lineStyle: { color: '#eef0f3' } },
      },
      series: series.map(s => ({ ...s, markArea })),
    });
    const onResize = () => chart.resize();
    window.addEventListener('resize', onResize);
    return () => { window.removeEventListener('resize', onResize); chart.dispose(); };
  }, [equity]);

  const pct = (v: number | undefined) => v === undefined ? '—' : `${(v * 100).toFixed(2)}%`;

  return (
    <Card title={BACKTEST.title} extra={<Tag color="default">{UNVERIFIED}</Tag>} style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ padding: '8px 12px', borderBottom: '1px solid var(--border-light)', background: 'var(--bg-tertiary)' }}>
        <Caption text={BACKTEST.desc} />
      </div>
      <div style={{ flex: 1, overflow: 'auto', padding: 12 }}>
        {loading && <Spin tip="加载中..." style={{ textAlign: 'center', marginTop: 40 }} />}
        {error && <Text type="danger">{error}</Text>}

        {/* 配置条 + 指标卡 */}
        {config && (
          <>
            <Card title={BACKTEST.configTitle} style={{ marginBottom: 16 }}>
              <Row gutter={16}>
                <Col span={6}><Statistic title={BACKTEST.configStrategy} value={config.strategy || '—'} /></Col>
                <Col span={6}><Statistic title={BACKTEST.configPeriod} value={`${config.start_date || '—'} ~ ${config.end_date || '—'}`} /></Col>
                <Col span={6}><Statistic title={BACKTEST.configCapital} value={config.initial_capital ?? '—'} /></Col>
                <Col span={6}><Statistic title={BACKTEST.configSlippage} value={config.slippage ?? '—'} /></Col>
              </Row>
              {config.oos_seal && (
                <div style={{ marginTop: 8 }}>
                  <Tag color="orange">{BACKTEST.oosSeal}</Tag>
                </div>
              )}
            </Card>

            <Row gutter={16} style={{ marginBottom: 16 }}>
              <Col span={4}><Statistic title={BACKTEST.kpiTotalReturn} value={pct(config.total_return)} /></Col>
              <Col span={4}><Statistic title={BACKTEST.kpiAnnualReturn} value={pct(config.annual_return)} /></Col>
              <Col span={4}><Statistic title={BACKTEST.kpiMaxDD} value={pct(config.max_drawdown)} /></Col>
              <Col span={4}><Statistic title={BACKTEST.kpiSharpe} value={(config.sharpe ?? 0).toFixed(3)} /></Col>
              <Col span={4}><Statistic title={BACKTEST.kpiWinRate} value={pct(config.win_rate)} /></Col>
              <Col span={4}><Statistic title={BACKTEST.kpiTrades} value={config.n_trades ?? 0} suffix={`(+${config.n_unfilled ?? 0}未成交)`} /></Col>
            </Row>

            {/* 净值图 */}
            <Card title={BACKTEST.equityTitle} style={{ marginBottom: 16 }}>
              <Caption text={BACKTEST.equityOOSCaption} />
              {equity && equity.equity_curve.length > 0 ? (
                <div ref={chartRef} style={{ height: 300, width: '100%' }} />
              ) : <Empty description="净值曲线暂无数据" />}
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
                      { title: ' 수', dataIndex: 'holding_days' },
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
                  <Empty description={BACKTEST.paramOptEmpty} style={{ padding: 40 }} />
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
  );
};

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 12 }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}
