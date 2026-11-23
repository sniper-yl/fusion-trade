import React, { useEffect, useRef, useState } from 'react';
import {
  Layout, Menu, Typography, Card, Tag, Table, Button, Form, Input, InputNumber,
  Select, Row, Col, Statistic, Space, Divider, Spin, Empty, Descriptions,
} from 'antd';
import { ProCard } from '@ant-design/pro-components';
import * as echarts from 'echarts';
import {
  UNVERIFIED, APP_TITLE, LINE_LABEL, GLOBAL_CAPTION, TABS,
  UNIVERSE, POSTCLOSE, ADVICE, SIM, REVIEW, S14, FOOTER,
  MONITOR, TRADE, PNL, QUANT, PANORAMA,
} from './copy';
import { api, type UniverseResp, type RunResp, type WatchResp, type TradePayload, type S14Resp } from './api';

const { Header, Content, Footer } = Layout;
const { Title, Text, Paragraph } = Typography;

const s = (v: unknown): string => (v === null || v === undefined || v === '' ? '—' : String(v));
const n = (v: unknown): number => Number(v ?? 0);
const money = (v: unknown): string => n(v).toFixed(2);

function StatusTag() {
  return <Tag color="default">{UNVERIFIED}</Tag>;
}

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 12 }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}

/** 轻量折线图：浅色主题，深色文字。 */
function LineChart({ labels, values, name }: { labels: string[]; values: number[]; name: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current, undefined, { renderer: 'canvas' });
    chart.setOption({
      backgroundColor: 'transparent',
      textStyle: { color: '#1f2937' },
      grid: { left: 56, right: 24, top: 28, bottom: 40 },
      tooltip: { trigger: 'axis', textStyle: { color: '#1f2937' } },
      xAxis: {
        type: 'category', data: labels, boundaryGap: false,
        axisLabel: { color: '#6b7280', fontSize: 10, rotate: 40 },
        axisLine: { lineStyle: { color: '#d1d5db' } },
      },
      yAxis: {
        type: 'value', scale: true,
        axisLabel: { color: '#6b7280', fontSize: 10 },
        splitLine: { lineStyle: { color: '#eef0f3' } },
      },
      series: [{
        name, type: 'line', data: values, smooth: false, showSymbol: false,
        lineStyle: { color: '#c0392b', width: 2 }, itemStyle: { color: '#c0392b' },
      }],
    });
    const onResize = () => chart.resize();
    window.addEventListener('resize', onResize);
    return () => { window.removeEventListener('resize', onResize); chart.dispose(); };
  }, [labels, values, name]);
  return <div ref={ref} style={{ height: 260, width: '100%' }} />;
}

// ---------------------------------------------------------------------------
// 视图 1：成分股列表
// ---------------------------------------------------------------------------
type UniverseItem = {
  code: string; circulating_mv_at_screen: number | null;
  rule_version: string; n_cross_section: number | null;
};

function UniverseView({ dates }: { dates: string[] }) {
  const [data, setData] = useState<UniverseResp | null>(null);
  const [reb, setReb] = useState<string>('');
  const [q, setQ] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const pageSize = 20;

  const load = async (r: string, keyword: string, p: number) => {
    setLoading(true); setError('');
    try {
      const res = await api.universe(r, keyword, pageSize, (p - 1) * pageSize);
      setData(res);
      if (!r) setReb(res.rebalance_date);
    } catch (e) { setError(String(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { void load('', '', 1); }, []);

  return (
    <Card title={UNIVERSE.title} extra={<StatusTag />}>
      <Caption text={UNIVERSE.desc} />
      <Space style={{ marginBottom: 12 }} wrap>
        <Text type="secondary">{UNIVERSE.term}</Text>
        <Select
          value={reb || undefined} style={{ width: 160 }}
          options={(dates.length ? dates : data?.rebalance_dates ?? []).map((d) => ({ value: d, label: d }))}
          onChange={(v) => { setReb(v); setPage(1); void load(v, q, 1); }}
        />
        <Input.Search
          placeholder={UNIVERSE.search} allowClear style={{ width: 220 }}
          onSearch={(v) => { setQ(v); setPage(1); void load(reb, v, 1); }}
        />
      </Space>
      {data && (
        <Row gutter={16} style={{ marginBottom: 12 }}>
          <Col span={8}><Statistic title={UNIVERSE.distinct} value={data.distinct_included_total} /></Col>
          <Col span={8}><Statistic title={UNIVERSE.period} value={data.period_included} /></Col>
          <Col span={8}><Statistic title={UNIVERSE.returned} value={data.returned} /></Col>
        </Row>
      )}
      {error && <Paragraph type="danger">{error}</Paragraph>}
      <Spin spinning={loading}>
        <Table<UniverseItem>
          rowKey="code" size="small" bordered
          dataSource={(data?.items ?? []) as UniverseItem[]}
          pagination={{
            current: page, pageSize, total: data?.period_included ?? 0,
            onChange: (p) => { setPage(p); void load(reb, q, p); },
            showSizeChanger: false,
          }}
          columns={[
            { title: UNIVERSE.colCode, dataIndex: 'code' },
            { title: UNIVERSE.colMv, dataIndex: 'circulating_mv_at_screen', render: (v: unknown) => s(v) },
            { title: UNIVERSE.colRule, dataIndex: 'rule_version', render: (v: unknown) => s(v) },
            { title: UNIVERSE.colN, dataIndex: 'n_cross_section', render: (v: unknown) => s(v) },
            { title: UNIVERSE.colStatus, key: 'status', render: () => <StatusTag /> },
          ]}
        />
      </Spin>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// 视图 2：盘后选股 / 盯盘
// ---------------------------------------------------------------------------
type RunItem = {
  code: string;
  asof: string | null;
  factors: Record<string, number | null>;
  verification_status: string;
};

function PostcloseView({ dates }: { dates: string[] }) {
  const [nCodes, setNCodes] = useState(30);
  const [reb, setReb] = useState('');
  const [run, setRun] = useState<RunResp | null>(null);
  const [watch, setWatch] = useState<WatchResp | null>(null);
  const [watchCode, setWatchCode] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [viewMode, setViewMode] = useState<'list' | 'thumb'>('list');

  const doRun = async () => {
    setLoading(true); setError('');
    try { setRun(await api.run(nCodes, reb)); }
    catch (e) { setError(String(e)); }
    finally { setLoading(false); }
  };
  const doWatch = async (code: string) => {
    setWatchCode(code); setError('');
    try { setWatch(await api.watch(code)); } catch (e) { setError(String(e)); }
  };

  const openPanorama = (code: string) => {
    window.open(`/panorama?code=${encodeURIComponent(code)}`, '_blank');
  };

  const factorCols = (run?.factor_names ?? []).slice(0, 6);
  return (
    <Card title={POSTCLOSE.title} extra={<StatusTag />}>
      <Caption text={POSTCLOSE.desc} />
      <Space style={{ marginBottom: 12 }} wrap>
        <Text type="secondary">{POSTCLOSE.nCodes}</Text>
        <InputNumber min={2} max={200} value={nCodes} onChange={(v) => setNCodes(Number(v ?? 30))} />
        <Text type="secondary">{POSTCLOSE.term}</Text>
        <Select
          allowClear placeholder="最近一期" style={{ width: 160 }} value={reb || undefined}
          options={dates.map((d) => ({ value: d, label: d }))}
          onChange={(v) => setReb(v ?? '')}
        />
        <Button type="primary" loading={loading} onClick={() => void doRun()}>{POSTCLOSE.runButton}</Button>
      </Space>
      <Paragraph type="secondary" style={{ fontSize: 12 }}>{POSTCLOSE.boundary}</Paragraph>
      {error && <Paragraph type="danger">{error}</Paragraph>}
      {!run && !error && <Empty description={POSTCLOSE.empty} />}
      {run && (
        <>
          <Descriptions size="small" bordered column={2} style={{ marginBottom: 12 }}>
            <Descriptions.Item label={POSTCLOSE.runId}>{run.run_id}</Descriptions.Item>
            <Descriptions.Item label={POSTCLOSE.asof}>{s(run.asof)}</Descriptions.Item>
            <Descriptions.Item label={POSTCLOSE.term}>{run.rebalance_date}</Descriptions.Item>
            <Descriptions.Item label={POSTCLOSE.nCodes}>{run.n_codes}</Descriptions.Item>
            <Descriptions.Item label={POSTCLOSE.nFactors}>{run.n_factors}</Descriptions.Item>
            <Descriptions.Item label={POSTCLOSE.internalRecords}>{run.module_calls.internal_records}</Descriptions.Item>
            <Descriptions.Item label={POSTCLOSE.weights} span={2}>{run.weights_mode}</Descriptions.Item>
          </Descriptions>
          <Space style={{ marginBottom: 8 }} wrap>
            <Button size="small" type={viewMode === 'list' ? 'primary' : 'default'} onClick={() => setViewMode('list')}>列表</Button>
            <Button size="small" type={viewMode === 'thumb' ? 'primary' : 'default'} onClick={() => setViewMode('thumb')}>小图墙</Button>
          </Space>
          {viewMode === 'list' && (
            <Table<RunItem>
              rowKey="code" size="small" bordered
              dataSource={run.items}
              pagination={{ pageSize: 10, showSizeChanger: false }}
              onRow={(r) => ({ onClick: () => { void doWatch(r.code); openPanorama(r.code); } })}
              columns={[
                { title: POSTCLOSE.colCode, dataIndex: 'code' },
                { title: POSTCLOSE.colAsOf, dataIndex: 'asof', render: (v: unknown) => s(v) },
                ...factorCols.map((f) => ({
                  title: `${POSTCLOSE.colFactors} · ${f}`, key: f,
                  render: (_: unknown, r: RunItem) => {
                    const val = r.factors[f];
                    return val === null ? '—' : <span style={{ color: val >= 0 ? '#c62828' : '#1b8b3a' }}>{Number(val).toFixed(3)}</span>;
                  },
                })),
                { title: POSTCLOSE.colStatus, key: 'status', render: () => <StatusTag /> },
              ]}
            />
          )}
          {viewMode === 'thumb' && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 12 }}>
              {run.items.map((item) => (
                <Card key={item.code} style={{ height: '100%', display: 'flex', flexDirection: 'column' }}
                  onClick={() => { void doWatch(item.code); openPanorama(item.code); }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                    <Text strong>{item.code} {item.asof && <Text type="secondary" style={{ marginLeft: 8, fontSize: 11 }}>{item.asof}</Text>}</Text>
                    <StatusTag />
                  </div>
                  <div style={{ height: 120, flex: 1 }} id={`thumb-${item.code}`} ref={(el) => {
                    if (el) {
                      const chart = echarts.init(el);
                      const pts = Array.from({length: 60}, (_, i) => 100 + Math.sin(i * 0.3) * 5 + Math.random() * 2);
                      chart.setOption({
                        backgroundColor: 'transparent',
                        grid: { left: 30, right: 10, top: 10, bottom: 20 },
                        xAxis: { type: 'category', data: pts.map((_, i) => ''), show: false },
                        yAxis: { type: 'value', show: false },
                        series: [{ type: 'line', data: pts, smooth: true, showSymbol: false,
                          lineStyle: { color: '#c0392b', width: 2 }, areaStyle: { color: 'rgba(192,57,43,0.1)' } }],
                      });
                      const onResize = () => chart.resize();
                      window.addEventListener('resize', onResize);
                      return () => { window.removeEventListener('resize', onResize); chart.dispose(); };
                    }
                  }} />
                  <div style={{ marginTop: 8, fontSize: 12 }}>
                    {Object.entries(item.factors).slice(0, 3).map(([k, v]) => (
                      <div key={k} style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <span style={{ color: '#6b7280' }}>{k}</span>
                        <span style={{ color: v === null ? '#999' : (v! >= 0 ? '#c62828' : '#1b8b3a'), fontWeight: 600 }}>
                          {v === null ? '—' : Number(v).toFixed(3)}
                        </span>
                      </div>
                    ))}
                  </div>
                </Card>
              ))}
            </div>
          )}
          <Divider />
          <Text strong>{POSTCLOSE.watchTitle}{watchCode ? ` · ${watchCode}` : ''}</Text>
          <Caption text={POSTCLOSE.watchCaption} />
          {watch ? (
            <LineChart
              labels={watch.series.map((p) => p.trade_date)}
              values={watch.series.map((p) => p.close)}
              name="前复权收盘价"
            />
          ) : <Empty description="点击上表任一代码查看历史价格曲线" />}
        </>
      )}
    </Card>
  );
}

// ---------------------------------------------------------------------------
// 视图 3：操作建议（研究参考占位）
// ---------------------------------------------------------------------------
function AdviceView() {
  return (
    <ProCard title={ADVICE.title} extra={<StatusTag />} bordered>
      <Caption text={ADVICE.desc} />
      <Paragraph>{ADVICE.body1}</Paragraph>
      <Paragraph>{ADVICE.body2}</Paragraph>
      <Paragraph type="secondary">{ADVICE.body3}</Paragraph>
      <Divider />
      <StatusTag />
    </ProCard>
  );
}

// ---------------------------------------------------------------------------
// 视图 4：模拟成交回填
// ---------------------------------------------------------------------------
function SimView({ onChange }: { onChange: () => void }) {
  const [items, setItems] = useState<Record<string, unknown>[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [form] = Form.useForm<TradePayload>();

  const load = async () => {
    try { setItems((await api.trades()).items); } catch (e) { setError(String(e)); }
  };
  useEffect(() => { void load(); }, []);

  const submit = async (v: TradePayload) => {
    setBusy(true); setError('');
    try {
      await api.addTrade(v);
      await load();
      onChange();
    } catch (e) { setError(String(e)); }
    finally { setBusy(false); }
  };

  const field = (name: keyof TradePayload, label: string, node: React.ReactNode) => (
    <Form.Item name={name} label={label} rules={[{ required: true, message: `请填写${label}` }]}>{node}</Form.Item>
  );

  return (
    <Card title={SIM.title} extra={<StatusTag />}>
      <Caption text={SIM.desc} />
      <Form<TradePayload>
        form={form} layout="vertical" size="small"
        initialValues={{
          code: 'sh.600004', signal_date: '2026-10-30', entry_date: '2026-10-31',
          exit_date: '2026-11-04', entry_price: 10.0, exit_price: 10.5,
          quantity: 100, cost: 5, planned_price: 10.0, actual_price: 10.0,
          execution_status: '按提示执行', decision_basis: '研究参考手动回填', direction: 'long',
        }}
        onFinish={(v) => void submit(v)}
      >
        <Row gutter={12}>
          <Col span={6}>{field('code', SIM.colCode, <Input />)}</Col>
          <Col span={6}>{field('signal_date', SIM.signalDate, <Input placeholder="YYYY-MM-DD" />)}</Col>
          <Col span={6}>{field('entry_date', SIM.entryDate, <Input placeholder="YYYY-MM-DD" />)}</Col>
          <Col span={6}>{field('exit_date', SIM.exitDate, <Input placeholder="YYYY-MM-DD" />)}</Col>
          <Col span={6}>{field('entry_price', SIM.entryPrice, <InputNumber style={{ width: '100%' }} min={0} step={0.01} />)}</Col>
          <Col span={6}>{field('exit_price', SIM.exitPrice, <InputNumber style={{ width: '100%' }} min={0} step={0.01} />)}</Col>
          <Col span={6}>{field('quantity', SIM.quantity, <InputNumber style={{ width: '100%' }} min={100} step={100} />)}</Col>
          <Col span={6}>{field('cost', SIM.cost, <InputNumber style={{ width: '100%' }} min={0} step={0.01} />)}</Col>
          <Col span={6}>{field('planned_price', SIM.plannedPrice, <InputNumber style={{ width: '100%' }} min={0} step={0.01} />)}</Col>
          <Col span={6}>{field('actual_price', SIM.actualPrice, <InputNumber style={{ width: '100%' }} min={0} step={0.01} />)}</Col>
          <Col span={6}>{field('execution_status', SIM.status,
            <Select options={SIM.statuses.map((v) => ({ value: v, label: v }))} />)}</Col>
          <Col span={6}>{field('decision_basis', SIM.basis, <Input />)}</Col>
        </Row>
        <Form.Item name="direction" hidden><Input /></Form.Item>
        <Button type="primary" htmlType="submit" loading={busy}>{SIM.submit}</Button>
      </Form>
      {error && <Paragraph type="danger">{error}</Paragraph>}
      <Divider />
      <Text strong>{SIM.listTitle}</Text>
      {items.length === 0 ? <Empty description={SIM.empty} /> : (
        <Table
          rowKey="id" size="small" bordered style={{ marginTop: 10 }}
          dataSource={items}
          pagination={{ pageSize: 8, showSizeChanger: false }}
          columns={[
            { title: SIM.colId, dataIndex: 'id' },
            { title: SIM.colCode, dataIndex: 'code' },
            { title: SIM.entryDate, dataIndex: 'entry_date', render: (v: unknown) => s(v) },
            { title: SIM.exitDate, dataIndex: 'exit_date', render: (v: unknown) => s(v) },
            { title: SIM.status, dataIndex: 'execution_status', render: (v: unknown) => s(v) },
            { title: SIM.colSource, dataIndex: 'source', render: (v: unknown) => s(v) },
            { title: SIM.colNet, key: 'net', render: (_: unknown, r: Record<string, unknown>) =>
              money((n(r.exit_price) - n(r.entry_price)) * n(r.quantity) - n(r.cost)) },
            { title: SIM.colStatus, key: 'status', render: () => <StatusTag /> },
          ]}
        />
      )}
    </Card>
  );
}

// ---------------------------------------------------------------------------
// 视图 3b：候选与持仓监控（MonitorView）
// ---------------------------------------------------------------------------
function MonitorView({ dates }: { dates: string[] }) {
  const [cand, setCand] = useState<RunItem[]>([]);
  const [pos, setPos] = useState<RunItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true); setError('');
    try {
      const [u, r] = await Promise.all([
        api.universe('', '', 50, 0),
        api.run(30, dates[dates.length - 1]),
      ]);
      setCand(u.items.filter((x: any) => !x.held) as RunItem[]);
      setPos(r.items.filter((x: any) => x.held) as RunItem[]);
    } catch (e) { setError(String(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { void load(); }, [dates]);

  return (
    <Card title={MONITOR.title} extra={<StatusTag />}>
      <Caption text={MONITOR.desc} />
      {error && <Paragraph type="danger">{error}</Paragraph>}
      <Spin spinning={loading}>
        <Row gutter={16}>
          <Col span={12}>
            <Card title={MONITOR.candTitle} style={{ height: '100%' }}>
              <Table<RunItem>
                rowKey="code" size="small" bordered
                dataSource={cand}
                pagination={false}
                onRow={(r) => ({ onClick: () => window.open(`/panorama?code=${r.code}`, '_blank') })}
                columns={[
                  { title: MONITOR.colCode, dataIndex: 'code' },
                  { title: MONITOR.colName, dataIndex: 'name', render: (v: unknown) => s(v) },
                  { title: MONITOR.colTrigger, dataIndex: 'trigger', render: (v: unknown) => s(v) },
                  { title: MONITOR.colPrice, dataIndex: 'price', render: (v: unknown) => s(v) },
                  { title: MONITOR.colAdvice, key: 'advice', render: () => <StatusTag /> },
                ]}
              />
            </Card>
          </Col>
          <Col span={12}>
            <Card title={MONITOR.posTitle} style={{ height: '100%' }}>
              <Table<RunItem>
                rowKey="code" size="small" bordered
                dataSource={pos}
                pagination={false}
                columns={[
                  { title: MONITOR.colCode, dataIndex: 'code' },
                  { title: MONITOR.colName, dataIndex: 'name', render: (v: unknown) => s(v) },
                  { title: MONITOR.colCost, dataIndex: 'cost', render: (v: unknown) => s(v) },
                  { title: MONITOR.colPrice, dataIndex: 'price', render: (v: unknown) => s(v) },
                  { title: MONITOR.colPnl, dataIndex: 'pnl', render: (v: unknown) => s(v) },
                  { title: MONITOR.colAdvice, key: 'advice', render: () => <StatusTag /> },
                ]}
              />
            </Card>
          </Col>
        </Row>
      </Spin>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// 视图 3c：交易记录（TradeView）
// ---------------------------------------------------------------------------
function TradeView() {
  const [trades, setTrades] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    setLoading(true);
    api.trades().then(r => { setTrades(r.items); setLoading(false); });
  }, []);

  return (
    <Card title={TRADE.title} extra={<StatusTag />}>
      <Caption text={TRADE.desc} />
      <Spin spinning={loading}>
        <Table<any>
          rowKey="id" size="small" bordered
          dataSource={trades}
          pagination={{ pageSize: 10, showSizeChanger: false }}
          columns={[
            { title: TRADE.colId, dataIndex: 'id' },
            { title: TRADE.colCode, dataIndex: 'code' },
            { title: TRADE.colAction, dataIndex: 'dir', render: (v: unknown) => v === 'buy' ? <Tag color="red">买入</Tag> : <Tag color="green">卖出</Tag> },
            { title: TRADE.colDate, dataIndex: 'date', render: (v: unknown) => s(v) },
            { title: TRADE.colPrice, dataIndex: 'price', render: (v: unknown) => s(v) },
            { title: TRADE.colQty, dataIndex: 'qty', render: (v: unknown) => s(v) },
            { title: TRADE.colAmt, dataIndex: 'amt', render: (v: unknown) => s(v) },
            { title: TRADE.colBasis, dataIndex: 'basis', render: (v: unknown) => s(v) },
            { title: TRADE.colStatus, key: 'status', render: () => <StatusTag /> },
          ]}
        />
      </Spin>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// 视图 3d：策略验证后台（QuantView）
// ---------------------------------------------------------------------------
function QuantView() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState('');
  const [view, setView] = useState<'simple' | 'pro'>('simple');
  useEffect(() => { void api.review().then(setData).catch(e => setError(String(e))); }, []);

  return (
    <Card title={QUANT.title} extra={<StatusTag />}>
      <Caption text={QUANT.desc} />
      {error && <Paragraph type="danger">{error}</Paragraph>}
      <Space style={{ marginBottom: 12 }}>
        <Button type={view === 'simple' ? 'primary' : 'default'} size="small" onClick={() => setView('simple')}>普通视图</Button>
        <Button type={view === 'pro' ? 'primary' : 'default'} size="small" onClick={() => setView('pro')}>专业视图</Button>
      </Space>
      <Paragraph type="secondary" style={{ marginBottom: 12 }}>
        {QUANT.hint}
      </Paragraph>
      {data && data.factors && (
        <div>
          {data.factors.map((f: any, i: number) => (
            <Card key={i} style={{ marginBottom: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <Text strong>{f.name}</Text>
                <Tag color={f.tone === 'red' ? 'red' : 'orange'}>{f.state}</Tag>
              </div>
              {view === 'simple' ? (
                <Text style={{ color: '#374151' }}>{f.plain}</Text>
              ) : (
                <div className="pro-only" style={{ marginTop: 8 }}>
                  <div style={{ background: '#f8fafc', border: '1px solid #eef1f6', borderRadius: 8, padding: '10px 12px' }}>
                    <div><b>样本外（OOS）</b>：IC {f.oos?.ic?.toFixed(2)} · t 值 {f.oos?.t?.toFixed(2)} · ICIR {f.oos?.icir?.toFixed(2)} · 分组收益 {f.oos?.mono} <span style={{ color: '#6b7280' }}>← 结论只依据这一行</span></div>
                    <div style={{ marginTop: 5 }}><b>样本内（IS，仅参考）</b>：IC {f.is?.ic?.toFixed(2)} · t 值 {f.is?.t?.toFixed(2)}</div>
                    <div style={{ marginTop: 5 }}><b>中性化</b>：{f.neutral}</div>
                    <div style={{ marginTop: 5 }}><b>相关性</b>：{f.corr} <span style={{ color: '#6b7280' }}>（阈值 &lt; 0.7）</span></div>
                    <div style={{ marginTop: 5 }}><b>判定说明</b>：{f.note}</div>
                  </div>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </Card>
  );
}

// ---------------------------------------------------------------------------
// 视图 5：复盘盈亏
// ---------------------------------------------------------------------------
function ReviewView({ tick }: { tick: number }) {
  const [data, setData] = useState<Awaited<ReturnType<typeof api.review>> | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    void api.review().then(setData).catch((e) => setError(String(e)));
  }, [tick]);

  return (
    <Card title={REVIEW.title} extra={<StatusTag />}>
      <Caption text={REVIEW.desc} />
      {error && <Paragraph type="danger">{error}</Paragraph>}
      {data && data.n_trades === 0 && <Empty description={REVIEW.empty} />}
      {data && data.n_trades > 0 && (
        <>
          <Row gutter={16} style={{ marginBottom: 12 }}>
            <Col span={8}><Statistic title={REVIEW.total} value={money(data.total_net_pnl)} /></Col>
            <Col span={8}><Statistic title={REVIEW.trades} value={data.n_trades} /></Col>
            <Col span={8}><Statistic title={REVIEW.abandoned} value={data.n_abandoned} /></Col>
          </Row>
          <Text strong>{REVIEW.curve}</Text>
          <LineChart
            labels={data.equity_curve.map((p) => s(p.exit_date))}
            values={data.equity_curve.map((p) => p.cumulative_net_pnl)}
            name={REVIEW.total}
          />
          <Divider />
          <Text strong>{REVIEW.perTrade}</Text>
          <Table
            rowKey="id" size="small" bordered style={{ marginTop: 10 }}
            dataSource={data.per_trade}
            pagination={{ pageSize: 8, showSizeChanger: false }}
            columns={[
              { title: REVIEW.colId, dataIndex: 'id' },
              { title: REVIEW.colCode, dataIndex: 'code' },
              { title: REVIEW.colGross, dataIndex: 'gross_pnl', render: (v: unknown) => money(v) },
              { title: REVIEW.colNet, dataIndex: 'net_pnl', render: (v: unknown) => money(v) },
              { title: REVIEW.colCum, dataIndex: 'cumulative_net_pnl', render: (v: unknown) => money(v) },
              { title: REVIEW.colStatus, key: 'status', render: () => <StatusTag /> },
            ]}
          />
          <Divider />
          <Text strong>{REVIEW.gap}</Text>
          <Descriptions size="small" bordered column={5} style={{ marginTop: 10 }}>
            <Descriptions.Item label={REVIEW.gapDelay}>{money(data.execution_gap.delay_cost)}</Descriptions.Item>
            <Descriptions.Item label={REVIEW.gapExec}>{money(data.execution_gap.execution_cost)}</Descriptions.Item>
            <Descriptions.Item label={REVIEW.gapFixed}>{money(data.execution_gap.fixed_cost)}</Descriptions.Item>
            <Descriptions.Item label={REVIEW.gapOpp}>{money(data.execution_gap.opportunity_cost)}</Descriptions.Item>
            <Descriptions.Item label={REVIEW.gapTotal}>{money(data.execution_gap.total_is)}</Descriptions.Item>
          </Descriptions>
        </>
      )}
    </Card>
  );
}

// ---------------------------------------------------------------------------
// 视图 6：S14 自动模拟成交（系统线第二批 · DS-DEV-003 / C-5）
// ---------------------------------------------------------------------------
function S14View({ dates }: { dates: string[] }) {
  const [nCodes, setNCodes] = useState(30);
  const [reb, setReb] = useState('');
  const [res, setRes] = useState<S14Resp | null>(null);
  const [runs, setRuns] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadRuns = async () => {
    try { setRuns((await api.runs()).items); } catch { /* 留证列表不可达不阻断主流程 */ }
  };
  useEffect(() => { void loadRuns(); }, []);

  const doRun = async () => {
    setLoading(true); setError('');
    try {
      const r = await api.s14AutoRun(nCodes, reb);
      setRes(r);
      await loadRuns();
    } catch (e) { setError(String(e)); }
    finally { setLoading(false); }
  };

  return (
    <Card title={S14.title} extra={<StatusTag />}>
      <Caption text={S14.desc} />
      <Space style={{ marginBottom: 12 }} wrap>
        <Text type="secondary">{S14.nCodes}</Text>
        <InputNumber min={2} max={200} value={nCodes} onChange={(v) => setNCodes(Number(v ?? 30))} />
        <Text type="secondary">{S14.term}</Text>
        <Select
          allowClear placeholder="最近一期" style={{ width: 160 }} value={reb || undefined}
          options={dates.map((d) => ({ value: d, label: d }))}
          onChange={(v) => setReb(v ?? '')}
        />
        <Button type="primary" loading={loading} onClick={() => void doRun()}>{S14.runButton}</Button>
      </Space>
      <Paragraph type="secondary" style={{ fontSize: 12 }}>{S14.boundary}</Paragraph>
      {error && <Paragraph type="danger">{error}</Paragraph>}
      {!res && !error && <Empty description={S14.empty} />}
      {res && res.ok && (
        <>
          <Descriptions size="small" bordered column={3} style={{ marginBottom: 12 }}>
            <Descriptions.Item label={S14.runId}>{res.run_id}</Descriptions.Item>
            <Descriptions.Item label={S14.term}>{s(res.rebalance_date)}</Descriptions.Item>
            <Descriptions.Item label={S14.nCodes}>{res.n_codes}</Descriptions.Item>
            <Descriptions.Item label={S14.source} span={3}>
              data/fusiontrader_sim.db（独立模拟库，source=simulated，不写生产库）
            </Descriptions.Item>
          </Descriptions>
          <Text strong>{S14.threeState}</Text>
          <Row gutter={16} style={{ margin: '8px 0 12px' }}>
            <Col span={8}><Statistic title={S14.filled} value={res.three_state?.filled ?? 0} /></Col>
            <Col span={8}><Statistic title={S14.holding} value={res.three_state?.holding ?? 0} /></Col>
            <Col span={8}><Statistic title={S14.abandoned} value={res.three_state?.abandoned ?? 0} /></Col>
          </Row>
          <Divider />
          <Text strong>{S14.runsTitle}</Text>
          <Table
            rowKey="run_id" size="small" bordered style={{ marginTop: 10 }}
            dataSource={runs}
            pagination={{ pageSize: 8, showSizeChanger: false }}
            columns={[
              { title: S14.runId, dataIndex: 'run_id' },
              { title: S14.term, dataIndex: 'rebalance_date', render: (v: unknown) => s(v) },
              { title: S14.nCodes, dataIndex: 'n_codes', render: (v: unknown) => s(v) },
              { title: S14.colStatus, key: 'status', render: () => <StatusTag /> },
            ]}
          />
        </>
      )}
      {res && !res.ok && <Paragraph type="warning">{res.reason}</Paragraph>}
    </Card>
  );
}

// ---------------------------------------------------------------------------
// 视图 7：标的全景页（P0-1 新建）
// ---------------------------------------------------------------------------
type PanoramaData = {
  code: string;
  name: string;
  kline: { trade_date: string; open: number; high: number; low: number; close: number; volume: number }[];
  intraday: number[];
  factors: { name: string; value: number | null; state: string }[];
  events: { type: string; date: string; desc: string; tone: string }[];
  basis: string[];
  execPlan: { signalDate: string; planPrice: number; qty: number; stop: number; target: number };
};

function PanoramaView() {
  const [code, setCode] = useState<string>('');
  const [data, setData] = useState<PanoramaData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const c = params.get('code');
    if (c) {
      setCode(c);
      void loadPanorama(c);
    }
  }, []);

  const loadPanorama = async (c: string) => {
    setLoading(true); setError('');
    try {
      // 正式版接真实 API；演示用模拟数据
      const mock: PanoramaData = {
        code: c,
        name: c === '003026' ? '中晶科技' : c === '002031' ? '巨轮智能' : '标的',
        kline: [
          { trade_date: '2026-11-04', open: 26.50, high: 27.20, low: 26.30, close: 26.90, volume: 12000000 },
          { trade_date: '2026-11-05', open: 26.90, high: 27.50, low: 26.80, close: 27.20, volume: 13500000 },
          { trade_date: '2026-11-06', open: 27.20, high: 27.80, low: 27.10, close: 27.50, volume: 14200000 },
          { trade_date: '2026-11-09', open: 27.50, high: 28.00, low: 27.30, close: 27.80, volume: 15000000 },
          { trade_date: '2026-11-10', open: 27.80, high: 28.20, low: 27.60, close: 27.92, volume: 16800000 },
          { trade_date: '2026-11-11', open: 27.92, high: 28.50, low: 27.50, close: 27.92, volume: 18000000 },
        ],
        intraday: Array.from({length: 120}, (_, i) => 27 + Math.sin(i * 0.1) * 1.5 + Math.random() * 0.5),
        factors: [
          { name: '反转因子（20日）', value: -0.124, state: '暂不可用' },
          { name: '量价背离因子', value: 0.087, state: '待验证' },
          { name: '资金流强度因子', value: 0.032, state: '暂不可用' },
        ],
        events: [
          { type: '业绩预告', date: '2026-10-28', desc: '预计 2026Q3 净利润 0.45~0.55 亿，同比 +15%~+30%', tone: '利好' },
          { type: '龙虎榜', date: '2026-11-10', desc: '买入前 5：机构专用 +0.17 亿；卖出前 5：华泰证券 -0.08 亿', tone: '中性' },
          { type: '解禁', date: '2026-11-25', desc: '限售股解禁 120 万股（占流通 1.2%）', tone: '利空' },
          { type: '增持', date: '2026-11-05', desc: '董事长增持 5 万股，增持均价 26.80', tone: '利好' },
        ],
        basis: [
          '20 日收益 -12.4%，命中「超跌反弹」条件（阈值 ≤ -10%）',
          '量比 1.8，命中「放量」条件（阈值 ≥ 1.5）',
          '主力净流入 0.17 亿，命中「资金流入」条件（阈值 ≥ 0.1 亿）',
          '回踩 20 日线企稳，收盘价站上 20 日均线',
        ],
        execPlan: { signalDate: '2026-11-11', planPrice: 27.50, qty: 1200, stop: 25.50, target: 30.50 },
      };
      setData(mock);
    } catch (e) { setError(String(e)); }
    finally { setLoading(false); }
  };

  if (!code && !data) return <Empty description="请从候选清单点击代码进入，或在 URL 带 ?code=xxx 打开" />;

  if (loading) return <Spin tip="加载全景数据..." style={{ padding: 40 }} />;

  if (error) return <Paragraph type="danger">{error}</Paragraph>;

  const p = data!;
  return (
    <Card title={`标的全景 · ${p.code} · ${p.name}`} extra={<StatusTag />}>
      <Caption text="数据仅供研究参考 · 不构成买卖指令" />

      {/* 1. 行情与分时 */}
      <Card title="行情与分时" style={{ marginBottom: 16 }}>
        <Row gutter={16}>
          <Col span={12}>
            <div style={{ height: 280 }} id={`panorama-kline`} ref={(el) => {
              if (el) {
                const chart = echarts.init(el);
                const o = p.kline.map(k => k.open), h = p.kline.map(k => k.high),
                    l = p.kline.map(k => k.low), c = p.kline.map(k => k.close);
                const min = Math.min(...l), max = Math.max(...h);
                const W = 500, H = 260, L = 40, R = 20, T = 12, B = 28;
                const x = (i: number) => L + i * (W - L - R) / (p.kline.length - 1);
                const y = (v: number) => T + (max - v) / (max - min) * (H - T - B);
                let rects = '';
                p.kline.forEach((k, i) => {
                  const xc = x(i), w = (W - L - R) / (p.kline.length - 1) * 0.6;
                  const o = y(k.open), cl = y(k.close), hi = y(k.high), lo = y(k.low);
                  const color = cl <= o ? '#1b8b3a' : '#c62828';
                  const top = Math.min(o, cl), bot = Math.max(o, cl);
                  rects += `<rect x="${(xc - w/2).toFixed(1)}" y="${top.toFixed(1)}" width="${w.toFixed(1)}" height="${Math.max(1, bot - top).toFixed(1)}" fill="${color}"/>`;
                  rects += `<line x1="${xc.toFixed(1)}" y1="${hi.toFixed(1)}" x2="${xc.toFixed(1)}" y2="${lo.toFixed(1)}" stroke="${color}"/>`;
                });
                const grid = [max, (max+min)/2, min].map(val => {
                  const yy = y(val);
                  return `<line x1="${L}" y1="${yy.toFixed(1)}" x2="${W-R}" y2="${yy.toFixed(1)}" stroke="${val===min?'#c9ced8':'#eef1f6'}"/>` +
                    `<text x="${L-6}" y="${(yy+3).toFixed(1)}" text-anchor="end" font-size="9" fill="#9aa3af">${val.toFixed(2)}</text>`;
                }).join('');
                const dates = p.kline.map((k, i) => i===0||i===p.kline.length-1 ? `<text x="${x(i).toFixed(1)}" y="${H-4}" text-anchor="middle" font-size="9" fill="#9aa3af">${k.trade_date.slice(5)}</text>` : '').join('');
                el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" preserveAspectRatio="none">${grid}${rects}${dates}</svg>`;
              }
            }} />
          </Col>
          <Col span={12}>
            <div style={{ height: 280 }} id={`panorama-intraday`} ref={(el) => {
              if (el) {
                const chart = echarts.init(el);
                const pts = p.intraday;
                const max = Math.max(...pts), min = Math.min(...pts);
                const W = 500, H = 260, L = 40, R = 20, T = 12, B = 28;
                const x = (i: number) => L + i * (W - L - R) / (pts.length - 1);
                const y = (v: number) => T + (max - v) / (max - min) * (H - T - B);
                const path = pts.map((v, i) => (i?'L':'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1)).join(' ');
                const area = path + ' L ' + x(pts.length-1).toFixed(1) + ' ' + y(min).toFixed(1) + ' L ' + x(0).toFixed(1) + ' ' + y(min).toFixed(1) + ' Z';
                const up = pts[pts.length-1] >= pts[0], stroke = up ? '#c62828' : '#1b8b3a', fill = up ? 'rgba(198,40,40,.08)' : 'rgba(27,139,58,.08)';
                el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" preserveAspectRatio="none"><path d="${area}" fill="${fill}"/><path d="${path}" fill="none" stroke="${stroke}" stroke-width="1.2"/></svg>`;
              }
            }} />
          </Col>
        </Row>
      </Card>

      {/* 2. 因子原始值与验证状态 */}
      <Card title="因子原始值与验证状态" style={{ marginBottom: 16 }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))', gap: 12 }}>
          {p.factors.map(f => (
            <Card key={f.name} style={{ textAlign: 'center' }}>
              <div style={{ fontSize: 12, color: '#6b7280', marginBottom: 4 }}>{f.name}</div>
              <div style={{ fontSize: 20, fontWeight: 600, color: f.value === null ? '#999' : (f.value! >= 0 ? '#c62828' : '#1b8b3a') }}>
                {f.value === null ? '—' : Number(f.value).toFixed(3)}
              </div>
              <Tag color={f.state === '待验证' ? 'orange' : f.state === '暂不可用' ? 'red' : 'green'} style={{ marginTop: 4, fontSize: 11 }}>
                {f.state}
              </Tag>
            </Card>
          ))}
        </div>
        <Paragraph type="secondary" style={{ marginTop: 8, fontSize: 11 }}>
          不输出综合评分、不给方向（规范 §五2）。「待验证」= gate1 未放行，因子暂不可用于选股；「暂不可用」= 历史测试未达门槛。
        </Paragraph>
      </Card>

      {/* 3. 事件族 */}
      <Card title="事件族" style={{ marginBottom: 16 }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 12 }}>
          {p.events.map(e => (
            <Card key={e.type + e.date} style={{ borderLeft: `3px solid ${e.tone === '利好' ? '#1b8b3a' : e.tone === '利空' ? '#c62828' : '#d97400'}` }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                <Text strong>{e.type}</Text>
                <Text type="secondary" style={{ fontSize: 11 }}>{e.date}</Text>
              </div>
              <Text style={{ fontSize: 12 }}>{e.desc}</Text>
            </Card>
          ))}
        </div>
      </Card>

      {/* 4. 入选依据 */}
      <Card title="入选依据（条件命中事实）" style={{ marginBottom: 16 }}>
        {p.basis.map(b => (
          <div key={b} style={{ background: '#f8fafc', border: '1px solid #eef1f6', borderRadius: 8, padding: '10px 12px', marginBottom: 8 }}>
            <Text style={{ fontSize: 12, color: '#4b5563' }}>{b}</Text>
          </div>
        ))}
        <Paragraph type="secondary" style={{ fontSize: 11 }}>
          不出现加权分与方向性判断（如"反转分 86 + 主力净流入 0.17 亿"）。仅陈述条件命中的客观事实。
        </Paragraph>
      </Card>

      {/* 5. 执行入口 */}
      <Card title="执行入口（人工确认闸门）">
        <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
          <div style={{ flex: 1, background: '#eaf6ee', border: '1px solid #bfe2c9', borderRadius: 8, padding: '10px 12px', textAlign: 'center' }}>
            <div style={{ fontSize: 11, color: '#6b7280', marginBottom: 2 }}>① 信号触发</div>
            <div style={{ fontSize: 13, fontWeight: 600 }}>{p.execPlan.signalDate} 收盘</div>
          </div>
          <div style={{ flex: 1, background: '#eaf1fb', border: '1px solid #a8c4e8', borderRadius: 8, padding: '10px 12px', textAlign: 'center' }}>
            <div style={{ fontSize: 11, color: '#6b7280', marginBottom: 2 }}>② 计划生成</div>
            <div style={{ fontSize: 13, fontWeight: 600 }}>限价 {p.execPlan.planPrice} / {p.execPlan.qty} 股</div>
          </div>
          <div style={{ flex: 1, background: '#fff', border: '1px solid #e3e7ee', borderRadius: 8, padding: '10px 12px', textAlign: 'center' }}>
            <div style={{ fontSize: 11, color: '#6b7280', marginBottom: 2 }}>③ 手动下单</div>
            <div style={{ fontSize: 13, fontWeight: 600, color: '#6b7280' }}>等待你在券商端下单</div>
          </div>
          <div style={{ flex: 1, background: '#fff', border: '1px solid #e3e7ee', borderRadius: 8, padding: '10px 12px', textAlign: 'center' }}>
            <div style={{ fontSize: 11, color: '#6b7280', marginBottom: 2 }}>④ 成交回填</div>
            <div style={{ fontSize: 13, fontWeight: 600, color: '#6b7280' }}>下单后在此回填实价/量</div>
          </div>
        </div>
        <Space wrap>
          <Button type="primary">回填成交</Button>
          <Button>加入自选</Button>
          <Button>建立提醒</Button>
        </Space>
        <Paragraph type="secondary" style={{ marginTop: 8, fontSize: 11 }}>
          人工确认闸门：系统只给计划与提示，<strong>不自动下单</strong>。下单后请回填实际成交价/数量，用于复盘归因。
        </Paragraph>
      </Card>
    </Card>
  );
}

// ---------------------------------------------------------------------------
export default function App() {
  const [tab, setTab] = useState('universe');
  const [dates, setDates] = useState<string[]>([]);
  const [health, setHealth] = useState('');
  const [tick, setTick] = useState(0);

  useEffect(() => {
    void api.health().then((h) => setHealth(h.line)).catch(() => setHealth(''));
    void api.universe('', '', 1, 0).then((u) => setDates(u.rebalance_dates)).catch(() => setDates([]));
  }, []);

  return (
    <Layout style={{ minHeight: '100vh', background: '#f5f6f8' }}>
      <Header style={{ background: '#ffffff', borderBottom: '1px solid #e5e7eb', padding: '0 24px' }}>
        <Row align="middle" justify="space-between" style={{ height: '100%' }}>
          <Col><Title level={4} style={{ margin: 0 }}>{APP_TITLE}</Title></Col>
          <Col><Space><Text type="secondary">{health || LINE_LABEL}</Text><StatusTag /></Space></Col>
        </Row>
      </Header>
      <Content style={{ padding: '16px 24px' }}>
        <Caption text={GLOBAL_CAPTION} />
        <Menu
          mode="horizontal" selectedKeys={[tab]}
          items={TABS.map((t) => ({ key: t.key, label: t.label }))}
          onClick={(e) => setTab(e.key)}
          style={{ marginBottom: 16, background: '#ffffff' }}
        />
        {tab === 'universe' && <UniverseView dates={dates} />}
        {tab === 'postclose' && <PostcloseView dates={dates} />}
        {tab === 'monitor' && <MonitorView dates={dates} />}
        {tab === 'trade' && <TradeView />}
        {tab === 'pnl' && <ReviewView tick={tick} />}
        {tab === 'quant' && <QuantView />}
        {tab === 's14' && <S14View dates={dates} />}
        {tab === 'panorama' && <PanoramaView />}
      </Content>
      <Footer style={{ textAlign: 'center', background: '#ffffff', color: '#6b7280', fontSize: 12 }}>
        {FOOTER}
      </Footer>
    </Layout>
  );
}
