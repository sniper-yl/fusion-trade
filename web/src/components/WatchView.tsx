/** 盯盘页（D-1）：消费 /api/watch /api/panorama /api/sim/trades /api/review + POST /api/trades 六步写 */
import React, { useEffect, useState } from 'react';
import {
  Card, Table, Button, Space, Spin, Empty, Tag, Input, Select, InputNumber,
  Form, Modal, Row, Col, Statistic, Tooltip, Popconfirm, Checkbox, Typography,
} from 'antd';
import { api, type WatchResp, type PanoramaResp, type TradeConfirmPayload, type TradeConfirmResp } from '../api';
import { useApp } from '../context/AppContext';
import { TradingChart } from './TradingChart';
import { WATCH, UNVERIFIED } from '../copy';

const { Text } = Typography;

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 12 }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}

export const WatchView: React.FC = () => {
  const { dispatch } = useApp();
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

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: 700 }}>
      <div style={{ display: 'flex', flex: 1, minHeight: 400 }}>
        {/* 左栏：今日选股 */}
        <div style={{ width: 380, minWidth: 380, borderRight: '1px solid var(--border-light)', background: 'var(--bg-secondary)' }}>
          <Card title={WATCH.todayTitle} extra={<Tag color="default">{UNVERIFIED}</Tag>} style={{ height: '100%' }}>
            <div style={{ padding: '8px 12px', borderBottom: '1px solid var(--border-light)', background: 'var(--bg-tertiary)' }}>
              <Caption text={WATCH.todayCaption} />
            </div>
            <div style={{ flex: 1, overflow: 'auto', padding: 8 }}>
              {loading && <Spin style={{ textAlign: 'center', marginTop: 40 }} />}
              {!loading && !panorama && !error && <Empty description={WATCH.todayEmpty} style={{ marginTop: 40 }} />}
              {panorama && (
                <div style={{ padding: 8 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                    <Text strong>{panorama.code}</Text>
                    <Tag color="default">{UNVERIFIED}</Tag>
                  </div>
                  {panorama.kline.slice(-20).map((k) => (
                    <div key={k.trade_date} style={{ display: 'flex', justifyContent: 'space-between', padding: '4px 0' }}>
                      <span style={{ color: '#6b7280' }}>{k.trade_date}</span>
                      <span style={{ color: k.close >= k.open ? '#c62828' : '#1b8b3a' }}>{k.close.toFixed(2)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </Card>
        </div>

        {/* 中栏：K线 + 研判 */}
        <div style={{ flex: 1, minWidth: 0, padding: '16px 24px' }}>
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
              <Card title={WATCH.analysisTitle} style={{ marginTop: 16, flex: 1 }}>
                <Caption text={WATCH.analysisCaption} />
                {panorama && (
                  <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
                    {panorama.basis.map((b, i) => (
                      <Card key={i} size="small" style={{ minWidth: 200, flex: 1 }}>
                        <Text style={{ fontSize: 12, color: '#4b5563' }}>{b}</Text>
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
      <div style={{ height: 300, marginTop: 16 }}>
        <Card title="持仓与成交" style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
          <div style={{ padding: '8px 12px', borderBottom: '1px solid var(--border-light)', background: 'var(--bg-tertiary)' }}>
            <Space>
              <Text type="secondary" style={{ fontSize: 12 }}>{WATCH.pnlTitle}</Text>
              {review && (
                <>
                  <Statistic title={WATCH.pnlWinRate} value={((review.per_trade.filter((t: any) => t.net_pnl > 0).length / Math.max(1, review.n_trades)) * 100).toFixed(1) + '%'} />
                  <Statistic title={WATCH.pnlAvgR} value={review.per_trade.reduce((a: number, t: any) => a + (t.net_pnl > 0 ? 1 : -1), 0) / Math.max(1, review.n_trades)} />
                  <Statistic title={WATCH.pnlMaxDD} value={Math.min(0, Math.min(...review.per_trade.map((t: any) => t.cumulative_net_pnl)))} />
                </>
              )}
              <Button type="primary" onClick={loadTrades}>刷新</Button>
            </Space>
          </div>
          <div style={{ flex: 1, overflow: 'auto', padding: 8 }}>
            <Table
              rowKey="id" size="small" bordered
              dataSource={trades}
              pagination={{ pageSize: 8, showSizeChanger: false }}
              columns={[
                { title: WATCH.colCode, dataIndex: 'code' },
                { title: WATCH.colName, render: () => '—' },
                { title: WATCH.colQty, dataIndex: 'quantity', width: 70 },
                { title: WATCH.colCost, dataIndex: 'entry_price', width: 80, render: (v: any) => Number(v).toFixed(2) },
                { title: WATCH.colPrice, dataIndex: 'exit_price', width: 80, render: (v: any) => Number(v).toFixed(2) },
                { title: WATCH.colPnl, dataIndex: 'id', width: 90, render: (_: any, r: any) =>
                  money((Number(r.exit_price) - Number(r.entry_price)) * Number(r.quantity) - Number(r.cost)) },
                { title: WATCH.colPnlPct, width: 80, render: (_: any, r: any) => {
                  const ep = Number(r.entry_price), pp = Number(r.exit_price);
                  return ep > 0 ? `${(((pp - ep) / ep) * 100).toFixed(2)}%` : '—';
                }},
                { title: WATCH.colStop, render: () => '—', width: 80 },
                { title: WATCH.colAction, width: 100, render: (_: any, r: any) => (
                  <Space>
                    <Button size="small" type="link" onClick={() => openModal(r)}>编辑</Button>
                    <Popconfirm title="确定删除？" onConfirm={() => { /* TODO */ }}>
                      <Button size="small" type="link" danger>删</Button>
                    </Popconfirm>
                  </Space>
                )},
              ]}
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
          <Space style={{ marginTop: 12 }}>
            <Button type="primary" htmlType="submit" loading={busy}>{editingTrade ? '保存' : '提交'}</Button>
            <Button onClick={closeModal}>取消</Button>
          </Space>
        </Form>
      </Modal>
    </div>
  );
};

function money(v: unknown): string { return Number(v ?? 0).toFixed(2); }
