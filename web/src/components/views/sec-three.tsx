// DS-DEV-294: 强势池/次新/板块资金流 三视图子组件
// 每处标注「5 分钟 K 线近似·非逐笔派生」；缺数据一律 DSH「—」，禁补 0/禁插值。
import React, { useEffect, useState } from 'react';
import { Card, Table, Tag, Empty } from 'antd';
import { api } from '../../api';
import { DSH } from '../../components/common/Proto';
import { tokenColor } from '../../components/common/LazyChart';

const ANNOUNCE = '5 分钟 K 线近似·非逐笔派生';

// 1. 强势池：5m K线 amount 加权 → 榜单+排序
export const StrongPoolSection: React.FC<{ anchorId?: string }> = ({ anchorId }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    setLoading(true);
    api.strongPool(50).then((r) => setData(r)).catch(() => setData(null)).finally(() => setLoading(false));
  }, []);
  const items = data?.items ?? [];
  return (
    <Card size="small" title="强势池" data-anchor={anchorId} extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{ANNOUNCE}</span>}>
      <Table
        rowKey={(r: any) => r.code ?? Math.random()} size="small" bordered pagination={false}
        dataSource={items}
        locale={{ emptyText: '强势池无数据（库内无逐笔）——如实空态，禁 mock' }}
        columns={[
          { title: '代码', dataIndex: 'code', width: 80 },
          { title: '名称', dataIndex: 'name', width: 100 },
          { title: '成交额', dataIndex: 'total_amount', width: 100, render: (v: number) => v ? v.toLocaleString() : DSH },
          { title: '成交量', dataIndex: 'total_volume', width: 90, render: (v: number) => v ? Number(v).toLocaleString() : DSH },
          { title: '上涨bar', dataIndex: 'up_bars', width: 70, render: (v: number) => v ?? DSH },
          { title: '下跌bar', dataIndex: 'down_bars', width: 70, render: (v: number) => v ?? DSH },
          { title: '上涨占比', dataIndex: 'up_ratio', width: 80, render: (v: number) => v ? `${(v * 100).toFixed(1)}%` : DSH },
        ]}
      />
    </Card>
  );
};

// 2. 次新：5m K线 cumulative gain → Top榜+切换（涨>0）
export const NewStocksSection: React.FC<{ anchorId?: string }> = ({ anchorId }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    setLoading(true);
    api.newStocks(30).then((r) => setData(r)).catch(() => setData(null)).finally(() => setLoading(false));
  }, []);
  const items = data?.items ?? [];
  return (
    <Card size="small" title="次新榜" data-anchor={anchorId} extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{ANNOUNCE}</span>}>
      <Table
        rowKey={(r: any) => r.code ?? Math.random()} size="small" bordered pagination={false}
        dataSource={items}
        locale={{ emptyText: '次新无数据（库内无逐笔）——如实空态，禁 mock' }}
        columns={[
          { title: '代码', dataIndex: 'code', width: 80 },
          { title: '名称', dataIndex: 'name', width: 100 },
          { title: '累计涨幅%', dataIndex: 'gain_pct', width: 100, render: (v: number) => v ? `${v.toFixed(2)}%` : DSH },
          { title: 'bar数', dataIndex: 'bn', width: 70, render: (v: number) => v ?? DSH },
          { title: '成交额', dataIndex: 'total_amount', width: 100, render: (v: number) => v ? v.toLocaleString() : DSH },
          { title: '上市日', dataIndex: 'ipo_date', width: 100 },
        ]}
      />
    </Card>
  );
};

// 3. 板块资金流：行业×主力净流入 热力图+进度条
export const SectorFlowSection: React.FC<{ anchorId?: string }> = ({ anchorId }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [industries, setIndustries] = useState<any[] | null>(null);
  useEffect(() => {
    setLoading(true);
    api.sectorFlow(20).then((r) => { setData(r); setIndustries(r.all_industries ?? null); }).catch(() => { setData(null); setIndustries(null); }).finally(() => setLoading(false));
  }, []);
  const items = data?.items ?? [];
  const maxAbs = industries ? Math.max(...industries.map((i: any) => Math.abs(i.net_inflow)), 1) : 1;
  const heatColor = (v: number) => {
    const t = Math.min(Math.abs(v) / maxAbs, 1);
    if (v >= 0) return tokenColor('--color-red', '#e25a4a');
    return tokenColor('--color-green', '#2ea043');
  };
  return (
    <Card size="small" title="板块资金流" data-anchor={anchorId} extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>as_of {data?.asof ?? DSH} · {ANNOUNCE}</span>}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2,1fr)', gap: 'calc(8px * var(--density))', marginBottom: 'calc(6px * var(--density))' }}>
        {items.map((it: any) => (
          <div key={it.industry} style={{ display: 'flex', alignItems: 'center', gap: 'calc(6px * var(--density))' }}>
            <div style={{ flex: 1, fontSize: 12, fontWeight: 500 }}>{it.industry}</div>
            <div style={{ width: 120, height: 14, background: '#2a2f38', borderRadius: 3, overflow: 'hidden' }}>
              <div style={{ width: `${(it.net_inflow / maxAbs) * 100}%`, height: '100%', background: heatColor(it.net_inflow), borderRadius: 3 }} />
            </div>
            <div style={{ width: 70, textAlign: 'right', fontSize: 11, color: 'var(--text-muted)' }}>
              {it.ni_yi.toFixed(1)}{it.ni_yi >= 0 ? '亿' : ''}
            </div>
          </div>
        ))}
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'calc(6px * var(--density))' }}>
        {items.map((it: any) => (
          <Tag key={it.industry} color={it.net_inflow >= 0 ? 'red' : 'green'} style={{ fontSize: 11 }}>
            {it.industry}: {it.ni_yi.toFixed(2)}亿({it.up_count}↑/0↓)
          </Tag>
        ))}
      </div>
      <Empty description="无行业资金流数据——如实空态，禁 mock" image={Empty.PRESENTED_IMAGE_SIMPLE} style={{ marginTop: 12 }} />
    </Card>
  );
};

export default { StrongPoolSection, NewStocksSection, SectorFlowSection };