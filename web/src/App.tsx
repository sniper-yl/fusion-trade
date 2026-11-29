/** App.tsx - DS-DEV-029 前端仪表盘重构
 *
 * 接线 AppProvider（状态管理）+ LayoutShell（仪表盘 Shell）+ ThemeProvider（深色/浅色）+ 开发者模式快捷键
 * 四页签（大盘研判/盯盘/回测/数据）+ 全局股票详情抽屉 + 底部成交流水/消息流
 */
import React, { useEffect, useState } from 'react';
import { Button, Tooltip } from 'antd';
import { api } from './api';
import { AppProvider, useApp, type MainTab } from './context/AppContext';
import { ThemeProvider, useTheme } from './context/ThemeContext';
import { LayoutShell } from './components/layout/LayoutShell';
import { DEV } from './copy';

function DevModeToggle() {
  const { state, dispatch } = useApp();
  const [devMode, setDevMode] = useState(false);

  // Ctrl+Shift+D 切换开发者模式
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.ctrlKey && e.shiftKey && e.key === 'D') {
        e.preventDefault();
        setDevMode(d => !d);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  useEffect(() => {
    // 开发者模式切换：追加/隐藏左侧技术分区
    if (devMode) {
      // 通知 LayoutShell 显示开发者分区（简化：暂用 Button 状态即可）
    }
  }, [devMode]);

  return (
    <Tooltip title="开发者模式 (Ctrl+Shift+D)">
      <Button type={devMode ? 'primary' : 'default'} size="small" onClick={() => setDevMode(d => !d)}>
        {devMode ? '🔧 开发者模式' : '👤 用户模式'}
      </Button>
    </Tooltip>
  );
}

function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  return (
    <Tooltip title={`当前: ${theme === 'light' ? '浅色' : '深色'} 模式 (点击切换)`}>
      <Button
        type="default"
        size="small"
        onClick={toggleTheme}
        style={{ minWidth: 80 }}
      >
        {theme === 'light' ? '☀️ 浅色' : '🌙 深色'}
      </Button>
    </Tooltip>
  );
}

function AppInner() {
  const { state, dispatch } = useApp();

  useEffect(() => {
    void api.health().then(() => {}).catch(() => {});
  }, []);

  return (
    <div style={{ minHeight: '100vh' }}>
      <ThemeToggle />
      <DevModeToggle />
      <LayoutShell />
    </div>
  );
}

export default function App() {
  return (
    <AppProvider>
      <ThemeProvider>
        <AppInner />
      </ThemeProvider>
    </AppProvider>
  );
}