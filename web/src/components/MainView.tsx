/** MainView - 路由出口，承载各页签
 *
 * 依 state.activeTab 渲染 DashboardView/WatchView/BacktestView/DataView
 * 开发者模式下额外渲染 dev_quant/strategy 等技术页面
 * DS-DEV-072 ⑧：子页首次进入渲染 3 行骨架屏 shimmer（附件 §4.2 flashSkeleton），数据到达后替换
 */
import React, { useEffect, useState } from 'react';
import { useApp } from '../context/AppContext';
import { DashboardView } from './DashboardView';
import { WatchView } from './WatchView';
import { BacktestView } from './BacktestView';
import { DataView } from './DataView';
import { SettingsView } from './SettingsView';
import { Skeleton } from 'antd';
import { QUANT } from '../copy';

function DevPage({ key }: { key: string }) {
  const labels: Record<string, string> = {
    dev_quant: '策略验证（后台）',
    dev_monitor: '候选与持仓监控',
    dev_trade: '交易记录',
    dev_s14: 'S14 自动模拟',
    dev_postclose: '盘后选股 / 盯盘',
  };
  return (
    <div style={{ padding: 'calc(24px * var(--density))', color: 'var(--text-muted)' }}>
      <h2 style={{ fontSize: 18, marginBottom: 'calc(12px * var(--density))' }}>{labels[key] ?? key}</h2>
      <div style={{ border: '1px dashed var(--border-light)', borderRadius: 6, padding: 'calc(16px * var(--density))', background: 'var(--bg-tertiary)' }}>
        {key === 'dev_quant' && (
          <>
            <div style={{ marginBottom: 'calc(8px * var(--density))', fontSize: 13 }}>{QUANT.desc}</div>
            <div style={{ marginTop: 'calc(8px * var(--density))', fontSize: 12, color: 'var(--color-red)' }}>{QUANT.hint}</div>
          </>
        )}
        <div style={{ marginTop: 'calc(12px * var(--density))', fontSize: 'var(--fs-11)', color: 'var(--text-muted)' }}>开发者模式页签 · 仅供技术参考</div>
      </div>
    </div>
  );
}

export const MainView: React.FC = () => {
  const { state } = useApp();
  // DS-DEV-072 ⑧：子页切换骨架屏（首进 shimmer 3 行，~350ms 后替换为真实页；同一 key 不重复）
  const [skeletonKey, setSkeletonKey] = useState<string | null>(state.activeTab);
  useEffect(() => {
    setSkeletonKey(state.activeTab);
    const t = setTimeout(() => setSkeletonKey(null), 350);
    return () => clearTimeout(t);
  }, [state.activeTab]);

  const renderContent = () => {
    switch (state.activeTab) {
      case 'watch': return <WatchView />;
      case 'backtest': return <BacktestView />;
      case 'data': return <DataView />;
      case 'settings': return <SettingsView />;
      case 'dashboard':
      default:
        // 开发者模式下的技术页签
        if (state.activeTab.startsWith('dev_')) {
          return <DevPage key={state.activeTab} />;
        }
        return <DashboardView />;
    }
  };

  if (skeletonKey === state.activeTab) {
    return (
      <div className="main-view-content" data-testid="page-skeleton" aria-busy="true">
        <Skeleton active paragraph={{ rows: 3, width: ['90%', '75%', '60%'] }} title={false} style={{ padding: 'calc(16px * var(--density))' }} />
      </div>
    );
  }
  return <div className="main-view-content">{renderContent()}</div>;
};

export default MainView;