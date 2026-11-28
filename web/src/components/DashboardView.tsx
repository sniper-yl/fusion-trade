/** 大盘研判页（D-3）：消费 /api/market/breadth /indices /judgement */
import React, { useEffect, useState } from 'react';
import { Card, Col, Row, Statistic, Tag, Empty, Typography } from 'antd';
import { api, type MarketBreadthResp, type MarketIndicesResp, type MarketJudgementResp } from '../api';
import { DASHBOARD } from '../copy';

const { Text } = Typography;

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 12 }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}

export const DashboardView: React.FC = () => {
  const [breadth, setBreadth] = useState<MarketBreadthResp | null>(null);
  const [indices, setIndices] = useState<MarketIndicesResp | null>(null);
  const [judgement, setJudgement] = useState<MarketJudgementResp | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true); setError('');
    try {
      const [b, i, j] = await Promise.all([
        api.marketBreadth(), api.marketIndices(), api.marketJudgement(),
      ]);
      setBreadth(b); setIndices(i); setJudgement(j);
    } catch (e) { setError(String(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { void load(); }, []);

  const indexCards: { code: string; name: string }[] = [
    { code: '000300.SH', name: '沪深300' },
    { code: '000905.SH', name: '中证500' },
    { code: '000852.SH', name: '中证1000' },
  ];
  const {
    trade_date, up, flat, down, limit_up, limit_down, lianban, zhaaban,
    volume, amount, bomb_rate, prev_limit_perf, max_board,
  } = breadth ?? {};

  return (
    <Card title={DASHBOARD.title} style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ padding: '8px 12px', borderBottom: '1px solid #eef0f3', background: '#fafbfc' }}>
        <Caption text={DASHBOARD.desc} />
      </div>
      <div style={{ flex: 1, overflow: 'auto', padding: 12 }}>

        {/* 指数卡片 */}
        <Card title={DASHBOARD.indexTitle} style={{ marginBottom: 16 }}>
          <Caption text={DASHBOARD.indexCaption} />
          <Row gutter={16}>
            {[indexCharts()]}
          </Row>
        </Card>

        {/* 市场宽度 */}
        <Card title={DASHBOARD.breadthTitle} style={{ marginBottom: 16 }}>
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
          <Row gutter={16} style={{ marginTop: 8 }}>
            <Col span={12}><Statistic title={DASHBOARD.breadthVolume} value={volume ? volume.toLocaleString() : '—'} /></Col>
            <Col span={12}><Statistic title={DASHBOARD.breadthAmtChg} value={amount ? amount.toLocaleString() : '—'} /></Col>
          </Row>
        </Card>

        {/* 量能 */}
        <Card title={DASHBOARD.volumeTitle} style={{ marginBottom: 16 }}>
          <Row gutter={16}>
            <Col span={8}><Statistic title={DASHBOARD.volumeTurnover} value={amount ? amount.toLocaleString() : '—'} /></Col>
            <Col span={8}><Statistic title={DASHBOARD.breadthLianbanRate} value={bomb_rate !== undefined ? (bomb_rate * 100).toFixed(2) + '%' : '—'} /></Col>
            <Col span={8}><Statistic title={DASHBOARD.volumeIntraday} value="—" /></Col>
          </Row>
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
                <div style={{ border: '1px solid #eef0f3', borderRadius: 8, padding: 12 }}>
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
      </div>
    </Card>
  );
};

function indexCharts() {
  return <Col span={8}><Statistic value="—" title="—" /></Col>; // 预留：若索引返回空则不展示 mock
}
