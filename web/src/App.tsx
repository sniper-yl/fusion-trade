/** App.tsx - DS-DEV-029/030 前端仪表盘
 *
 * AppProvider（状态管理）+ ThemeProvider（深/浅主题）+ AntD ConfigProvider darkAlgorithm（R-5b 双轨）
 * LayoutShell（仪表盘 Shell：TopBar/Sidebar/MainView/BottomBar/StockDetailDrawer）
 */
import React, { useEffect } from 'react';
import { ConfigProvider, theme as antdTheme } from 'antd';
import { AppProvider, useApp } from './context/AppContext';
import { ThemeProvider, useTheme } from './context/ThemeContext';
import { LayoutShell } from './components/layout/LayoutShell';

function ThemedApp() {
  const { theme } = useTheme();

  // 健康检查连通性探测（结果由各组件按需消费）
  useEffect(() => {
    void import('./api').then(({ api }) => {
      void api.health().catch(() => {});
    });
  }, []);

  return (
    <ConfigProvider
      theme={{
        algorithm: theme === 'dark' ? antdTheme.darkAlgorithm : antdTheme.defaultAlgorithm,
        token: {
          colorPrimary: '#3498db',
          borderRadius: 4,
        },
      }}
    >
      <LayoutShell />
    </ConfigProvider>
  );
}

export default function App() {
  return (
    <AppProvider>
      <ThemeProvider>
        <ThemedApp />
      </ThemeProvider>
    </AppProvider>
  );
}