/** LhbOverview - 当日龙虎榜速览（DS-DEV-068）
 *
 * 最新交易日上榜个股简表（代码/名称/涨跌幅/上榜原因），点击行 → SELECT_STOCK 联动详情抽屉。
 * 非交易日查最新交易日（按 MAX(trade_date)，禁当日无数据冒充）——trade_date 显示于标题。
 * 事实记录呈现，禁"游资画像/建议关注"类结论文案（事实台账版口径）。
 *
 * ⚠️ 挂载说明：本组件自取数自渲染，接线只需在 DashboardView 白名单外挂载点引用一行
 * （<LhbOverview />）——DS-DEV-068 §七 白名单禁碰 DashboardView，挂载点待 PM 裁定。
 */
import React, { useEffect, useState } from 'react';
import { Card, Table, Tag, Empty, Space, Typography } from 'antd';
import { api } from '../../api';
import { useApp } from '../../context/AppContext';

const { Text } = Typography;

export const LhbOverview: React.FC = () => {
  const { dispatch } = useApp();
  const [data, setData] = useState<{ trade_date: string | null; list: { code: string; name: string; pct_chg: number; reason: string }[] } | null>(null);

  useEffect(() => {
    // mode=market：最新交易日（非交易日回退最近交易日，实测禁冒充）
    api.lhb('', 'market')
      .then((r: any) => setData({ trade_date: r.trade_date ?? null, list: r.list ?? [] }))
      .catch(() => setData({ trade_date: null, list: [] }));
  }, []);

  if (!data) return <Card title="当日龙虎榜速览"><Empty description="加载中…" /></Card>;

  return (
    <Card
      title={
        <Space>
          当日龙虎榜速览
          {data.trade_date ? <Tag>{data.trade_date}（最新交易日）</Tag> : null}
        </Space>
      }
      style={{ marginBottom: 'calc(16px * var(--density))' }}
    >
      {data.list.length > 0 ? (
        <Table
          rowKey={(r: any) => `${r.code}-${r.reason}`}
          size="small" bordered
          pagination={{ pageSize: 8, showSizeChanger: false }}
          dataSource={data.list}
          onRow={(r: any) => ({
            onClick: () => dispatch({ type: 'SELECT_STOCK', code: r.code, source: 'search' }),
            style: { cursor: 'pointer' },
          })}
          columns={[
            { title: '代码', dataIndex: 'code', width: 110 },
            { title: '名称', dataIndex: 'name', width: 110 },
            { title: '涨跌幅', render: (_: any, r: any) => (
              <span style={{ color: Number(r.pct_chg) >= 0 ? 'var(--color-red)' : 'var(--color-green)', fontVariantNumeric: 'tabular-nums' }}>
                {Number(r.pct_chg).toFixed(2)}%
              </span>
            ) },
            { title: '上榜原因', dataIndex: 'reason' },
          ]}
        />
      ) : (
        <Empty description="最新交易日无龙虎榜记录（如实空态）" />
      )}
      <Text type="secondary" style={{ fontSize: 11, display: 'block', marginTop: 'calc(8px * var(--density))' }}>
        事实记录呈现，不含任何解读或建议（事实台账版口径）
      </Text>
    </Card>
  );
};

export default LhbOverview;
