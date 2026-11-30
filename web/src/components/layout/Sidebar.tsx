/** Sidebar - 一级导航 + 自选股速览
 *
 * 一级导航（大盘研判/盯盘/回测/数据）+ 自选股速览（点击触发 SELECT_STOCK 联动）
 */
import React from 'react';
import { Layout, Menu, Typography, Empty, Divider } from 'antd';
import {
  DashboardOutlined, LineChartOutlined, FundOutlined, DatabaseOutlined,
} from '@ant-design/icons';
import { useApp } from '../../context/AppContext';
import { TABS } from '../../copy';

const { Title, Text } = Typography;

export const Sidebar: React.FC = () => {
  const { state, dispatch } = useApp();

  // 一级导航（大盘研判/盯盘/回测/数据）
  const baseItems = [
    { key: 'dashboard', icon: <DashboardOutlined />, label: '大盘研判' },
    { key: 'watch', icon: <LineChartOutlined />, label: '盯盘' },
    { key: 'backtest', icon: <FundOutlined />, label: '回测' },
    { key: 'data', icon: <DatabaseOutlined />, label: '数据' },
  ];

  // 开发者模式分区（devOnly 项仅在 devMode 为 true 时显示）
  const devItems = TABS.filter(t => t.devOnly).map(t => ({
    key: t.key,
    label: t.label,
    icon: null,
  }));

  const items = state.devMode ? [...baseItems, ...devItems] : baseItems;

  return (
    <Layout.Sider
      trigger={null}
      collapsible
      collapsed={state.sidebarCollapsed}
      width={220}
      theme="light"
      style={{ background: 'var(--bg-secondary)', borderRight: '1px solid var(--border-light)', overflow: 'auto' }}
    >
      <div style={{ padding: '12px 12px 4px', borderBottom: '1px solid var(--border-light)' }}>
        <Title level={5} style={{ margin: 0 }}>功能导航</Title>
      </div>
      <Menu
        mode="inline"
        selectedKeys={[state.activeTab]}
        items={items}
        onClick={(e) => dispatch({ type: 'SET_ACTIVE_TAB', tab: e.key as any })}
        style={{ border: 'none', marginTop: 8 }}
      />
      <Divider />
      <div style={{ padding: '4px 12px' }}>
        <Text strong>自选股速览</Text>
      </div>
      <div style={{ padding: '8px 12px', flex: 1 }}>
        {/* R-1 (DS-DEV-030)：消费 state.watchlist（修"只写不读"断链）；空态如实展示，禁 mock */}
        {state.watchlist.length > 0 ? (
          state.watchlist.map((w) => (
            <div
              key={w.code}
              onClick={() => dispatch({ type: 'SELECT_STOCK', code: w.code, source: 'sidebar' })}
              style={{ display: 'flex', justifyContent: 'space-between', padding: '4px 0', cursor: 'pointer' }}
            >
              <Text style={{ fontSize: 12 }}>{w.code}</Text>
              <Text type="secondary" style={{ fontSize: 12, color: w.changePct >= 0 ? '#c62828' : '#1b8b3a' }}>
                {w.changePct >= 0 ? '+' : ''}{w.changePct.toFixed(2)}%
              </Text>
            </div>
          ))
        ) : (
          <Empty description="暂无自选股" />
        )}
      </div>
    </Layout.Sider>
  );
};

export default Sidebar;