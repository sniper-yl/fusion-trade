/** StockDetailDrawer - 股票详情抽屉（全局单例，6 标签页）
 *
 * 点击任意股票名打开：走势/报价/消息/财务/建议/交易
 * 消费 /api/watch /api/panorama /api/sim/trades /api/review + POST /api/trades
 * 消息源为空态（禁 mock，裁定 §五2 前台禁令）
 */
import React, { useEffect, useRef, useState } from 'react';
import { Drawer, Tabs, Card, Tag, Button, Space, Empty, Spin, Typography, Descriptions, InputNumber, Table, Divider, Select } from 'antd';
import * as echarts from 'echarts';
import { useApp } from '../../context/AppContext';
import { api } from '../../api';
import { UNVERIFIED } from '../../copy';
import { TradingChart } from '../TradingChart';
import { SectorIndexList } from './SectorIndexList';

const { Text } = Typography;

export const StockDetailDrawer: React.FC = () => {
  const { state, dispatch } = useApp();
  const [panorama, setPanorama] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  // DS-DEV-066：事件族数据（解禁/停复牌/披露/预告/增减持/户数 + 一致预期）
  const [eventsData, setEventsData] = useState<any>(null);
  // DS-DEV-068：龙虎榜数据（事实记录与计数，禁结论推断）
  const [lhbData, setLhbData] = useState<any>(null);
  // DS-DEV-069：资金流四档结构（近 20 日，只读，缺档 NULL 如实）
  const [ffData, setFfData] = useState<any>(null);
  const [ffWindow, setFfWindow] = useState<number>(20);
  const ffChartRef = useRef<HTMLDivElement>(null);
  // DS-DEV-070：板块族（个股行业/概念标签，事实归属禁轮动推断）
  const [sectorData, setSectorData] = useState<any>(null);
  // DS-DEV-071：财务 tab（一致预期 EPS 摘要，只读；量薄空态如实）
  const [financeData, setFinanceData] = useState<any>(null);

  const code = state.selectedCode;

  useEffect(() => {
    if (!code || !state.drawerOpen) return;
    setLoading(true); setError('');
    api.panorama(code).then(setPanorama).catch(e => setError(String(e))).finally(() => setLoading(false));
    // DS-DEV-066：事件族并行拉取（只读端点，与 panorama 解耦不阻塞）
    api.marketEvents(code).then(setEventsData).catch(() => setEventsData(null));
    // DS-DEV-068：龙虎榜并行拉取（近 1 年窗口，只读）
    api.lhb(code, 'stock').then(setLhbData).catch(() => setLhbData(null));
    // DS-DEV-069：资金流并行拉取（默认近 20 日，窗口可切）
    api.fundflow(code, ffWindow).then(setFfData).catch(() => setFfData(null));
    // DS-DEV-070：板块族并行拉取（行业/概念标签，只读）
    api.sector(code, 'stock').then(setSectorData).catch(() => setSectorData(null));
    // DS-DEV-071：财务并行拉取（一致预期 EPS，只读）
    api.finance(code).then(setFinanceData).catch(() => setFinanceData(null));
  }, [code, state.drawerOpen]);

  // DS-DEV-069：时间窗口切换（近 10/20/60 日）
  const switchFfWindow = async (d: number) => {
    setFfWindow(d);
    if (!code) return;
    try { setFfData(await api.fundflow(code, d)); }
    catch { setFfData(null); }
  };

  // DS-DEV-069：资金流四档柱状 + 主力净流入折线渲染（ECharts canvas，token 走 getComputedStyle 注入）
  useEffect(() => {
    if (!ffChartRef.current || !ffData?.series?.length) return;
    const chart = echarts.init(ffChartRef.current);
    const g = (t: string) => getComputedStyle(document.documentElement).getPropertyValue(t).trim();
    const c = {
      text: g('--echarts-text') || '#d6dde6',
      grid: g('--echarts-grid-line') || 'rgba(37,45,56,0.6)',
      axis: g('--echarts-axis-line') || '#252d38',
      muted: g('--text-muted') || '#7f8a9a',
      up: g('--color-red') || '#e5484d',
      down: g('--color-green') || '#18a058',
      main: g('--color-blue') || '#2f6fed',
    };
    const dates = ffData.series.map((s: any) => s.trade_date.slice(5));
    const toWan = (v: number | null) => v === null ? null : Number((v / 10000).toFixed(2)); // 万，数值规范
    const tier = (k: string) => ffData.series.map((s: any) => toWan(s[k]));
    chart.setOption({
      backgroundColor: 'transparent',
      textStyle: { color: c.text },
      tooltip: { trigger: 'axis', textStyle: { color: c.text } },
      legend: { data: ['超大单', '大单', '中单', '小单', '主力净流入'], textStyle: { color: c.muted, fontSize: 10 } },
      grid: { left: 70, right: 48, top: 36, bottom: 44 },
      xAxis: { type: 'category', data: dates, axisLabel: { color: c.muted, fontSize: 10 }, axisLine: { lineStyle: { color: c.axis } } },
      yAxis: [
        { type: 'value', name: '万元', axisLabel: { color: c.muted, fontSize: 10, formatter: (v: number) => `${v}万` }, splitLine: { lineStyle: { color: c.grid } } },
        { type: 'value', name: '主力', axisLabel: { color: c.muted, fontSize: 10 }, splitLine: { show: false } },
      ],
      series: [
        { name: '超大单', type: 'bar', data: tier('super_large'), itemStyle: { color: c.up }, barMaxWidth: 12 },
        { name: '大单', type: 'bar', data: tier('large'), itemStyle: { color: g('--echarts-ma20') || '#a030a0' }, barMaxWidth: 12 },
        { name: '中单', type: 'bar', data: tier('medium'), itemStyle: { color: g('--echarts-ma5') || '#2f6fed' }, barMaxWidth: 12 },
        { name: '小单', type: 'bar', data: tier('small'), itemStyle: { color: c.down }, barMaxWidth: 12 },
        { name: '主力净流入', type: 'line', yAxisIndex: 1, data: tier('main'), lineStyle: { color: c.main, width: 1.5 }, showSymbol: false },
      ],
    });
    const onResize = () => chart.resize();
    window.addEventListener('resize', onResize);
    return () => { window.removeEventListener('resize', onResize); chart.dispose(); };
  }, [ffData, ffWindow]);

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
                events={eventsData?.events ?? []}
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
            {/* DS-DEV-066：事件族日历（解禁/停复牌/披露/业绩预告/增减持/户数——近90日+未来60日） */}
            {eventsData && eventsData.events.length > 0 ? (
              <div style={{ marginTop: 12 }}>
                <Caption text={`事件日历（${eventsData.window.start} ~ ${eventsData.window.end}）`} />
                {eventsData.events.map((e: any, i: number) => (
                  <Card key={i} size="small" style={{ marginBottom: 6 }}>
                    <Space>
                      <Tag>{e.type}</Tag>
                      <Text type="secondary" style={{ fontSize: 11 }}>{e.date}</Text>
                      {e.source_tag || e.source ? <Text type="secondary" style={{ fontSize: 10 }}>· {e.source_tag || e.source}</Text> : null}
                    </Space>
                    <Text style={{ fontSize: 12 }}>{e.desc}</Text>
                  </Card>
                ))}
              </div>
            ) : eventsData ? (
              <Empty description="该窗口内无事件记录" style={{ marginTop: 12 }} />
            ) : null}
            {/* DS-DEV-066：一致预期 EPS（口径不足则空态） */}
            {eventsData && eventsData.consensus && eventsData.consensus.length > 0 ? (
              <div style={{ marginTop: 12 }}>
                <Caption text="一致预期 EPS（机构覆盖数 + 区间）" />
                {eventsData.consensus.map((c: any, i: number) => (
                  <Card key={i} size="small" style={{ marginBottom: 6 }}>
                    <Space>
                      <Text strong>{c.year}年</Text>
                      <Text type="secondary" style={{ fontSize: 11 }}>{c.institution_cnt} 家机构</Text>
                      <Text>{c.eps_mean != null ? `均值 ${c.eps_mean}` : '均值 —'}</Text>
                      <Text type="secondary" style={{ fontSize: 11 }}>
                        区间 {c.eps_min ?? '—'} ~ {c.eps_max ?? '—'}
                      </Text>
                    </Space>
                  </Card>
                ))}
              </div>
            ) : null}
            </div>
          )},
          // DS-DEV-068：龙虎榜 tab（事实记录与计数，禁结论推断；近 1 年窗口）
          { key: 'lhb', label: '龙虎榜', children: (
            lhbData && (lhbData.details?.length > 0 || lhbData.seats?.length > 0) ? (
              <div>
                <Caption text={`龙虎榜记录（${lhbData.window_start} 起，事实记录与计数，不构成解读）`} />
                {/* 上榜明细 */}
                <Table
                  rowKey={(r: any) => `${r.trade_date}-${r.reason}`}
                  size="small" bordered pagination={{ pageSize: 8, showSizeChanger: false }}
                  dataSource={lhbData.details}
                  columns={[
                    { title: '日期', dataIndex: 'trade_date', width: 96 },
                    { title: '上榜原因', dataIndex: 'reason' },
                    { title: '涨跌幅%', render: (_: any, r: any) => `${Number(r.pct_chg ?? 0).toFixed(2)}` },
                    { title: '净买(万)', render: (_: any, r: any) => r.net_buy_amt != null ? (Number(r.net_buy_amt) / 10000).toFixed(0) : '—' },
                  ]}
                />
                <Divider />
                {/* 买卖席位（席位别名归一展示，原名 tooltip） */}
                <Table
                  rowKey={(r: any) => `${r.trade_date}-${r.direction}-${r.rank}-${r.seat_name}`}
                  size="small" bordered pagination={{ pageSize: 8, showSizeChanger: false }}
                  dataSource={lhbData.seats}
                  columns={[
                    { title: '日期', dataIndex: 'trade_date', width: 96 },
                    { title: '方向', dataIndex: 'direction', width: 56 },
                    { title: '席位', render: (_: any, r: any) => {
                      const canonical = lhbData.alias_map?.[r.seat_uid];
                      return canonical ? (
                        <span title={`原始名：${r.seat_name}`}>{canonical} <Tag style={{ fontSize: 10 }}>原名</Tag></span>
                      ) : r.seat_name;
                    } },
                    { title: '净额(万)', render: (_: any, r: any) => r.net_amt != null ? (Number(r.net_amt) / 10000).toFixed(0) : '—' },
                  ]}
                />
                {/* 席位联动事实计数（近 1 年上榜次数，禁"游资实力/胜率"推断） */}
                {lhbData.seat_counters && lhbData.seat_counters.length > 0 && (
                  <>
                    <Divider />
                    <Caption text="席位近 1 年上榜次数（事实计数，不含任何评价）" />
                    <Table
                      rowKey="seat_name" size="small" bordered pagination={false}
                      dataSource={lhbData.seat_counters}
                      columns={[
                        { title: '席位', dataIndex: 'seat_name' },
                        { title: '上榜次数', dataIndex: 'count' },
                        { title: '涉及天数', dataIndex: 'days' },
                      ]}
                    />
                  </>
                )}
                {/* 机构席位画像（字段充分则表格化） */}
                {lhbData.portrait && lhbData.portrait.length > 0 && (
                  <>
                    <Divider />
                    <Caption text="机构席位画像（日度事实）" />
                    <Table
                      rowKey="trade_date" size="small" bordered pagination={{ pageSize: 5, showSizeChanger: false }}
                      dataSource={lhbData.portrait}
                      columns={[
                        { title: '日期', dataIndex: 'trade_date' },
                        { title: '机构买行', dataIndex: 'inst_buy_rows' },
                        { title: '机构卖行', dataIndex: 'inst_sell_rows' },
                        { title: '机构净额', render: (_: any, r: any) => r.inst_net_amt != null ? (Number(r.inst_net_amt) / 10000).toFixed(0) : '—' },
                      ]}
                    />
                  </>
                )}
              </div>
            ) : lhbData ? (
              <Empty description="该股近 1 年无龙虎榜记录" />
            ) : <Empty description="龙虎榜数据加载中…" />
          )},
          // DS-DEV-069：资金流四档结构（近 N 日，事实数值，禁"主力流入=看涨"类解读）
          { key: 'fundflow', label: '资金流', children: (
            ffData && ffData.series?.length > 0 ? (
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                  <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                    四档净流入（万元）· 主力净流入（右轴）
                  </span>
                  <Space size={8}>
                    <Select
                      size="small" value={ffWindow} onChange={switchFfWindow}
                      style={{ width: 100 }}
                      options={[10, 20, 60].map(d => ({ value: d, label: `近 ${d} 日` }))}
                    />
                  </Space>
                </div>
                <div ref={ffChartRef} style={{ height: 260, width: '100%' }} />
                <div style={{ marginTop: 8, fontSize: 11, color: 'var(--text-muted)', fontVariantNumeric: 'tabular-nums' }}>
                  source: {ffData.sources?.join(' / ') || '—'} · as_of: {ffData.as_of || '—'} ·
                  窗口 {ffData.window_days} 日 · {ffData.series.length} 条
                </div>
                <div style={{ marginTop: 4, fontSize: 11, color: 'var(--text-muted)' }}>
                  事实数值呈现，不含任何动向解读（事实台账版口径）
                </div>
              </div>
            ) : ffData ? (
              <Empty description="该股窗口内无资金流数据（如实空态）" />
            ) : <Empty description="资金流数据加载中…" />
          )},
          // DS-DEV-070：板块标签（事实归属，禁板块轮动/资金流向类推断）
          { key: 'sector', label: '板块', children: (
            sectorData && (sectorData.industry || sectorData.concepts?.length > 0) ? (
              <div>
                {/* 所属行业（stock_industry tdx/sw 路径，source_tag 如实） */}
                {sectorData.industry ? (
                  <Card size="small" style={{ marginBottom: 8 }}>
                    <Caption text={`所属行业（source: ${sectorData.industry.source_tag || '—'} · 快照 ${sectorData.industry.snapshot_date || '—'}）`} />
                    <Space size={4} wrap>
                      {sectorData.industry.tdx_l1 ? <Tag>通达信：{[sectorData.industry.tdx_l1, sectorData.industry.tdx_l2, sectorData.industry.tdx_l3].filter(Boolean).join(' / ')}</Tag> : null}
                      {sectorData.industry.sw_l1 ? <Tag>申万：{[sectorData.industry.sw_l1, sectorData.industry.sw_l2, sectorData.industry.sw_l3].filter(Boolean).join(' / ')}</Tag> : null}
                    </Space>
                  </Card>
                ) : null}
                {/* 概念标签（membership ⋈ concept_block 全列不禁截断，vendor/source 如实） */}
                <Caption text={`所属概念板块（${sectorData.concept_cnt ?? 0} 个，全列展示）`} />
                {sectorData.concepts?.length > 0 ? (
                  <Space size={4} wrap>
                    {sectorData.concepts.map((c: any) => (
                      <Tag key={c.block_code} title={`code: ${c.block_code} · vendor: ${c.vendor ?? '—'} · source: ${c.source_tag ?? '—'} · 快照: ${c.snapshot_date ?? '—'}`}>
                        {c.block_name}
                      </Tag>
                    ))}
                  </Space>
                ) : (
                  <Empty description="该股无概念映射（如实空态）" />
                )}
                <div style={{ marginTop: 8, fontSize: 11, color: 'var(--text-muted)' }}>
                  事实归属呈现（hover 标签可见 code/vendor/source），不含轮动预测或资金流向解读
                </div>
                {/* DS-DEV-070：板块指数速览（zs_index 880xxx，as_of 如实，个股页挂载——派单 §一.2 允许） */}
                <div style={{ marginTop: 12 }}>
                  <SectorIndexList />
                </div>
              </div>
            ) : sectorData ? (
              <Empty description="该股无行业/概念归属记录（如实空态）" />
            ) : <Empty description="板块数据加载中…" />
          )},
          // DS-DEV-071：财务 tab（一致预期 EPS 摘要，事实数值禁编造口径；量薄空态如实）
          { key: 'finance', label: '财务', children: (
            financeData && financeData.consensus?.length > 0 ? (
              <div>
                <Caption text="一致预期 EPS（机构汇总口径 · source 如实标注）" />
                <Table
                  rowKey="year"
                  size="small" bordered pagination={false}
                  dataSource={financeData.consensus}
                  columns={[
                    { title: '年份', dataIndex: 'year', width: 64 },
                    { title: '机构数', dataIndex: 'institution_cnt', width: 70,
                      render: (v: number) => <span style={{ fontVariantNumeric: 'tabular-nums' }}>{v}</span> },
                    { title: '一致预期(元)', dataIndex: 'eps_mean', width: 100,
                      render: (v: number | null) => v === null ? '—' : <span style={{ fontVariantNumeric: 'tabular-nums' }}>{v.toFixed(2)}</span> },
                    { title: '区间', width: 130,
                      render: (_: any, r: any) => (r.eps_min === null || r.eps_max === null)
                        ? '—' : <span style={{ fontVariantNumeric: 'tabular-nums' }}>{r.eps_min.toFixed(2)} ~ {r.eps_max.toFixed(2)}</span> },
                    { title: '行业均值', dataIndex: 'eps_industry_avg', width: 90,
                      render: (v: number | null) => v === null ? '—' : <span style={{ fontVariantNumeric: 'tabular-nums' }}>{v.toFixed(2)}</span> },
                    { title: '口径', dataIndex: 'source', render: (v: string | null) => v || '—' },
                  ]}
                />
                <div style={{ marginTop: 8, fontSize: 11, color: 'var(--text-muted)', fontVariantNumeric: 'tabular-nums' }}>
                  source: {financeData.consensus.map((c: any) => c.source).filter((v: string | null, i: number, a: any[]) => a.findIndex(x => x === v) === i).join(' / ') || '—'} ·
                  as_of: {financeData.consensus[0]?.as_of || '—'} · fetch_date: {financeData.consensus[0]?.fetch_date || '—'}
                </div>
                <div style={{ marginTop: 4, fontSize: 11, color: 'var(--text-muted)' }}>
                  一致预期为机构汇总事实值（口径 source 如实），不构成盈利预测建议
                </div>
              </div>
            ) : financeData ? (
              <Empty description="暂无一致预期数据（如实空态，禁 mock）" />
            ) : <Empty description="财务数据加载中…" />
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