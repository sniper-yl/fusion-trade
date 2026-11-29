/** BottomBar - 成交流水 + 消息流 + 策略状态 + 数据时点 */
import React, { useEffect, useState } from 'react';
import { Tabs, Table, Tag, Space, Typography, Empty, Button } from 'antd';
import { useApp } from '../../context/AppContext';

const { Text } = Typography;

export const BottomBar: React.FC = () => {
  const { state, dispatch } = useApp();

  return (
    <div style={{ height: 280, borderTop: '1px solid var(--border-light)', background: 'var(--bg-secondary)' }}>
      <Tabs defaultActiveKey="trades" size="small" items={[
        {
          key: 'trades', label: '成交流水', children: (
            <Table
              rowKey="id" size="small" bordered
              dataSource={state.trades}
              pagination={{ pageSize: 8, showSizeChanger: false }}
              onRow={(r: any) => ({
                style: { cursor: 'pointer' },
                onClick: () => dispatch({ type: 'SELECT_STOCK', code: r.code, source: 'trade' }),
              })}
              columns={[
                { title: '编号', dataIndex: 'id', width: 60 },
                { title: '日期', dataIndex: 'exit_date', width: 100, render: (v: unknown) => v || '—' },
                { title: '代码', dataIndex: 'code', width: 90,
                  render: (v: string) => (
                    <Button size="small" type="link" onClick={() => dispatch({ type: 'SELECT_STOCK', code: v, source: 'trade' })}>
                      {v}
                    </Button>
                  )},
                { title: '方向', dataIndex: 'direction', width: 60, render: (v: string) => v === 'long' ? <Tag color="red">多</Tag> : <Tag color="green">空</Tag> },
                { title: '开仓', dataIndex: 'entry_price', width: 70, render: (v: any) => Number(v || 0).toFixed(2) },
                { title: '平仓', dataIndex: 'exit_price', width: 70, render: (v: any) => Number(v || 0).toFixed(2) },
                { title: '盈亏', dataIndex: 'id', render: (_: any, r: any) => {
                  const pnl = (Number(r.exit_price || 0) - Number(r.entry_price || 0)) * Number(r.quantity || 0) - Number(r.cost || 0);
                  return <span style={{ color: pnl >= 0 ? '#c62828' : '#1b8b3a' }}>{pnl.toFixed(2)}</span>;
                }},
              ]}
            />
          ),
        },
        { key: 'messages', label: '消息流', children: <MessageStreamInline /> },
        { key: 'status', label: '策略状态', children: <Empty description="暂无策略状态" /> },
      ]} />
    </div>
  );
};

function MessageStreamInline() {
  const { state, dispatch } = useApp();
  return (
    <div style={{ padding: 8 }}>
      {state.messages.length === 0 ? (
        <Empty description="暂无消息源" />
      ) : (
        state.messages.map((m) => (
          <div key={m.id} style={{ padding: '4px 8px', marginBottom: 4, borderLeft: `3px solid ${m.level === 'red' ? '#c62828' : m.level === 'orange' ? '#e67e22' : m.level === 'yellow' ? '#f39c12' : '#3498db'}` }}>
            <Text type="secondary" style={{ fontSize: 11 }}>{m.title}</Text>
            <Text style={{ fontSize: 12 }}>{m.content}</Text>
          </div>
        ))
      )}
    </div>
  );
}

export default BottomBar;