/** MainView - 路由出口，承载各页签
 *
 * 依 state.activeTab 渲染 DashboardView/WatchView/BacktestView/DataView
 * 开发者模式下额外渲染 dev_quant/strategy 等技术页面
 */
import React from 'react';
import { useApp } from '../context/AppContext';
import { DashboardView } from './DashboardView';
import { WatchView } from './WatchView';
import { BacktestView } from './BacktestView';
import { DataView } from './DataView';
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
    <div style={{ padding: 24, color: 'var(--text-muted)' }}>
      <h2 style={{ fontSize: 18, marginBottom: 12 }}>{labels[key] ?? key}</h2>
      <div style={{ border: '1px dashed var(--border-light)', borderRadius: 6, padding: 16, background: 'var(--bg-tertiary)' }}>
        {key === 'dev_quant' && (
          <>
            <div style={{ marginBottom: 8, fontSize: 13 }}>{QUANT.desc}</div>
            <div style={{ marginTop: 8, fontSize: 12, color: 'var(--color-red)' }}>{QUANT.hint}</div>
          </>
        )}
        <div style={{ marginTop: 12, fontSize: 'var(--fs-11)', color: 'var(--text-muted)' }}>开发者模式页签 · 仅供技术参考</div>
      </div>
    </div>
  );
}

export const MainView: React.FC = () => {
  const { state } = useApp();

  const renderContent = () => {
    switch (state.activeTab) {
      case 'watch': return <WatchView />;
      case 'backtest': return <BacktestView />;
      case 'data': return <DataView />;
      case 'dashboard':
      default:
        // 开发者模式下的技术页签
        if (state.activeTab.startsWith('dev_')) {
          return <DevPage key={state.activeTab} />;
        }
        return <DashboardView />;
    }
  };

  return <div className="main-view-content">{renderContent()}</div>;
};

export default MainView;