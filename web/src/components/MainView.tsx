/** MainView - 路由出口，承载各页签
 *
 * 依 state.activeTab 渲染 DashboardView/WatchView/BacktestView/DataView
 */
import React from 'react';
import { useApp } from '../context/AppContext';
import { DashboardView } from './DashboardView';
import { WatchView } from './WatchView';
import { BacktestView } from './BacktestView';
import { DataView } from './DataView';

export const MainView: React.FC = () => {
  const { state } = useApp();

  const renderContent = () => {
    switch (state.activeTab) {
      case 'watch': return <WatchView />;
      case 'backtest': return <BacktestView />;
      case 'data': return <DataView />;
      case 'dashboard':
      default: return <DashboardView />;
    }
  };

  return <div className="main-view-content">{renderContent()}</div>;
};

export default MainView;