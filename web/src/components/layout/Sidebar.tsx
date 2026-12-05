/** Sidebar - 标的池速览（DS-DEV-039 X-4：一级导航单套归 TopBar，Sidebar 不再放导航）
 *
 * 原型 v5 sidebar = 标的池（264px 宽、32px 行高、名称+代码+现价+涨跌幅单行网格）。
 * 点击触发 SELECT_STOCK 联动个股抽屉。
 */
import React from 'react';
import { Layout, Empty } from 'antd';
import { useApp } from '../../context/AppContext';

export const Sidebar: React.FC = () => {
  const { state, dispatch } = useApp();

  return (
    <Layout.Sider
      trigger={null}
      collapsed={state.sidebarCollapsed}
      theme="light"
      style={{ background: 'var(--bg-secondary)', borderRight: '1px solid var(--border-light)', overflow: 'auto', width: 'var(--sidebar-expanded)' }}
    >
      <div style={{ padding: 'var(--space-8) 12px', borderBottom: '1px solid var(--border-color)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 'var(--space-8)' }}>
        <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>标的池</span>
        <small style={{ fontSize: 11, color: 'var(--text-muted)' }}>{state.watchlist.length} 只</small>
      </div>
      {/* 表头一次、sticky：11px，列宽对齐原型 stock-list-head */}
      <div style={{ padding: 'var(--space-4) 12px', fontSize: 'var(--fs-11)', color: 'var(--text-muted)', borderBottom: '1px solid var(--border-color)', display: 'grid', gridTemplateColumns: 'minmax(0,1fr) 56px 56px', gap: 'var(--space-6)', position: 'sticky', top: 0, background: 'var(--bg-secondary)', zIndex: 1 }}>
        <span>名称 / 代码</span>
        <span style={{ textAlign: 'right' }}>现价</span>
        <span style={{ textAlign: 'right' }}>涨跌幅</span>
      </div>
      {/* R-1 (DS-DEV-030)：消费 state.watchlist（修"只写不读"断链）；空态如实展示，禁 mock */}
      {state.watchlist.length > 0 ? (
        state.watchlist.map((w) => (
          <div
            key={w.code}
            className="stock-item"
            onClick={() => dispatch({ type: 'SELECT_STOCK', code: w.code, source: 'sidebar' })}
            style={{
              height: 32,
              padding: '0 12px',
              cursor: 'pointer',
              display: 'grid',
              gridTemplateColumns: 'minmax(0,1fr) 56px 56px',
              gap: 6,
              alignItems: 'center',
              borderBottom: '1px solid var(--border-light)',
              borderLeft: state.selectedCode === w.code ? '2px solid var(--color-blue)' : '2px solid transparent',
              background: state.selectedCode === w.code ? 'var(--color-blue-soft)' : 'transparent',
              fontVariantNumeric: 'tabular-nums',
              letterSpacing: 0,
            }}
          >
            <span style={{ fontSize: 12, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {w.name || w.code}
              <i style={{ fontStyle: 'normal', color: 'var(--text-muted)', fontSize: 11, marginLeft: 6 }}>{w.code}</i>
            </span>
            <span style={{ textAlign: 'right', fontSize: 12, fontWeight: 500 }}>{Number(w.price ?? 0).toFixed(2)}</span>
            <span style={{ textAlign: 'right', fontSize: 12, color: w.changePct >= 0 ? 'var(--color-red)' : 'var(--color-green)' }}>
              {w.changePct >= 0 ? '+' : ''}{w.changePct.toFixed(2)}%
            </span>
          </div>
        ))
      ) : (
        <Empty
          description="暂无自选股"
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          className="empty-none"
          style={{ marginTop: 40 }}
        />
      )}
    </Layout.Sider>
  );
};

export default Sidebar;
