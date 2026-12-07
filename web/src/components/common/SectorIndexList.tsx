/** SectorIndexList - 板块指数速览（DS-DEV-070）
 *
 * zs_index 880xxx 系列板块指数列表（分页 + as_of 如实标注）。
 *
 * ⚠️ 数据口径（R1 禁造数）：zs_index 实测仅 4 列
 *   block_code / block_name / source_tag / snapshot_date（604 行，全 880xxx，
 *   snapshot_date 统一 2026-12-02）——**库内无「点位/close」字段**。
 *   派单 §一.2 提到的「快照点位」无数据源，本组件如实只呈现板块名/代码/source/as_of，
 *   不编造点位数值。后续点位字段入库后另行单接。
 *
 * 命名如实标「板块指数」（禁与大盘指数混淆，派单 §二）；
 * 事实数值呈现，禁板块轮动/资金流向类推断（事实台账版口径）。
 */
import React, { useEffect, useState } from 'react';
import { Card, Table, Tag, Space, Empty, Typography } from 'antd';
import { api } from '../../api';

const { Text } = Typography;

export const SectorIndexList: React.FC = () => {
  const [list, setList] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [asOf, setAsOf] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);

  const PAGE_SIZE = 20;

  useEffect(() => {
    setLoading(true);
    api.sector('', 'index', (page - 1) * PAGE_SIZE, PAGE_SIZE)
      .then((r: any) => {
        setList(r.list ?? []);
        setTotal(r.total ?? 0);
        setAsOf(r.as_of ?? null);
      })
      .catch(() => { setList([]); setTotal(0); setAsOf(null); })
      .finally(() => setLoading(false));
  }, [page]);

  return (
    <Card
      title={
        <Space>
          板块指数速览
          {asOf ? <Tag>{asOf}（快照）</Tag> : null}
        </Space>
      }
      size="small"
      style={{ marginBottom: 'calc(8px * var(--density))' }}
    >
      <Text type="secondary" style={{ fontSize: 11, display: 'block', marginBottom: 'calc(8px * var(--density))' }}>
        板块指数（tdx 880xxx 系列，禁与大盘指数混淆）· 快照日 {asOf || '—'}，非实时点位。
        <span style={{ color: 'var(--text-muted)' }}>（库内无点位列，如实不展示点位数值）</span>
      </Text>
      {list.length > 0 ? (
        <Table
          rowKey="block_code"
          size="small"
          bordered
          loading={loading}
          pagination={{
            current: page,
            pageSize: PAGE_SIZE,
            total,
            onChange: setPage,
            showSizeChanger: false,
          }}
          dataSource={list}
          columns={[
            { title: '板块代码', dataIndex: 'block_code', width: 110 },
            { title: '板块名称', dataIndex: 'block_name' },
            { title: '来源', render: (_: any, r: any) => r.source_tag || '—', width: 110 },
            { title: '快照日', dataIndex: 'snapshot_date', width: 110 },
          ]}
        />
      ) : (
        <Empty description="暂无板块指数数据（如实空态）" />
      )}
      <Text type="secondary" style={{ fontSize: 11, display: 'block', marginTop: 'calc(8px * var(--density))' }}>
        共 {total} 条 · 事实归属呈现，不含轮动预测或资金流向解读（事实台账版口径）
      </Text>
    </Card>
  );
};

export default SectorIndexList;
