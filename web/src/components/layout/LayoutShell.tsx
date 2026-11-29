// 布局外壳 - 组装 Shell、处理响应式断点
// 整合 TopBar、Sidebar、MainView、BottomBar、StockDetailDrawer

import React, { useEffect } from 'react';
import { useApp } from '../../context/AppContext';
import { TopBar } from './TopBar';
import { Sidebar } from './Sidebar';
import { BottomBar } from './BottomBar';
import { StockDetailDrawer } from '../common/StockDetailDrawer';
import { MainView } from '../MainView';
import './LayoutShell.css';

export const LayoutShell: React.FC = () => {
  const { state } = useApp();
  
  return (
    <div className={`layout-shell ${state.layoutMode} ${state.sidebarCollapsed ? 'sidebar-collapsed' : ''} ${state.theme}`}>
      <TopBar />
      <div className="layout-body">
        <Sidebar />
        <main className="main-view">
          <MainView />
        </main>
        <BottomBar />
      </div>
      <StockDetailDrawer />
    </div>
  );
};

export default LayoutShell;