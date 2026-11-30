// 顶栏 - Logo、导航、搜索、通知、主题、用户菜单
// R-4 (DS-DEV-030 续令①)：清除 mock 假通知（R1 红线）；全部按钮真实接线

import React, { useState, useEffect } from 'react';
import { useApp } from '../../context/AppContext';
import { useTheme } from '../../context/ThemeContext';
import { SearchOutlined, BellOutlined, UserOutlined, MenuUnfoldOutlined, MenuFoldOutlined, SunOutlined, MoonOutlined } from '@ant-design/icons';
import { Menu, Dropdown, Empty } from 'antd';
import { StockSearch } from '../common/StockSearch';
import './TopBar.css';

const NAV_TABS = [
  { key: 'dashboard', label: '仪表盘' },
  { key: 'watch', label: '盯盘' },
  { key: 'backtest', label: '回测' },
  { key: 'data', label: '数据' },
] as const;

export const TopBar: React.FC = () => {
  const { state, dispatch } = useApp();
  const { theme, toggleTheme } = useTheme();
  // 搜索弹窗（接 StockSearch；无 mock 数据，消费 /api/universe 真实检索）
  const [searchOpen, setSearchOpen] = useState(false);

  // 消息未读数：消费全局 Context 真实消息流（无源=0，不渲染角标——R1 红线，禁 mock）
  const unreadCount = state.messages.filter((m) => !m.read).length;

  // 键盘快捷键：⌘K/Ctrl+K 搜索、Esc 关闭、⌘B/Ctrl+B 折叠侧栏、Ctrl+Shift+D 开发者模式
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setSearchOpen(true);
      }
      if (e.key === 'Escape') {
        setSearchOpen(false);
      }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'b') {
        e.preventDefault();
        dispatch({ type: 'SET_SIDEBAR_COLLAPSED', collapsed: !state.sidebarCollapsed });
      }
      if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === 'd') {
        e.preventDefault();
        dispatch({ type: 'SET_DEV_MODE', devMode: !state.devMode });
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [dispatch, state.sidebarCollapsed, state.devMode, setSearchOpen]);

  // 通知下拉：无源态如实空展示（待 /api/messages 真实源就绪后接线，禁 mock）
  const notificationMenu = (
    <Menu
      items={[
        {
          key: 'empty',
          label: <Empty description="暂无消息源" image={Empty.PRESENTED_IMAGE_SIMPLE} style={{ margin: '12px 0' }} />,
          disabled: true,
        },
      ]}
    />
  );

  const userMenu = (
    <Menu
      items={[
        { label: '切换主题', key: 'theme', icon: theme === 'light' ? <MoonOutlined /> : <SunOutlined />, onClick: toggleTheme },
      ]}
    />
  );

  return (
    <header className="top-bar" role="banner">
      <div className="top-bar-left">
        <button
          className="sidebar-toggle"
          onClick={() => dispatch({ type: 'SET_SIDEBAR_COLLAPSED', collapsed: !state.sidebarCollapsed })}
          aria-label={state.sidebarCollapsed ? '展开侧边栏' : '折叠侧边栏'}
          aria-expanded={!state.sidebarCollapsed}
        >
          {state.sidebarCollapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
        </button>
        <div className="logo" onClick={() => { window.location.hash = ''; dispatch({ type: 'SET_ACTIVE_TAB', tab: 'dashboard' }); }}>
          <span>Fusion<span>Trader</span></span>
        </div>
      </div>

      <div className="top-bar-center">
        <div className="nav-tabs" role="tablist">
          {NAV_TABS.map((tab) => (
            <button
              key={tab.key}
              role="tab"
              aria-selected={state.activeTab === tab.key}
              className={`nav-tab ${state.activeTab === tab.key ? 'active' : ''}`}
              onClick={() => dispatch({ type: 'SET_ACTIVE_TAB', tab: tab.key })}
            >
              <span>{tab.label}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="top-bar-right">
        {/* 搜索（接 StockSearch，消费 /api/universe 真实检索） */}
        <div className="search-wrapper">
          <button
            className="search-trigger"
            onClick={() => setSearchOpen(true)}
            aria-label="搜索股票 (⌘K)"
            aria-expanded={searchOpen}
          >
            <SearchOutlined />
            <span className="search-placeholder">搜索股票代码/名称 (⌘K)</span>
            <kbd className="search-kbd">⌘K</kbd>
          </button>
        </div>

        {/* 通知：unread=0 不渲染角标（R1 红线，禁假角标） */}
        <div className="notification-wrapper">
          <Dropdown dropdownRender={() => notificationMenu} trigger={['click']}>
            <button
              className="notification-trigger"
              aria-label={unreadCount > 0 ? `通知（${unreadCount} 未读）` : '通知'}
              aria-haspopup="true"
            >
              <BellOutlined />
              {unreadCount > 0 && <span className="notification-badge">{unreadCount > 99 ? '99+' : unreadCount}</span>}
            </button>
          </Dropdown>
        </div>

        {/* 主题切换：接 ThemeContext 真实 toggle（R-4/R-5b） */}
        <button
          className="theme-toggle"
          onClick={toggleTheme}
          aria-label="切换主题"
          aria-pressed={theme === 'dark'}
          title={theme === 'light' ? '切换到深色' : '切换到浅色'}
        >
          {theme === 'light' ? <MoonOutlined /> : <SunOutlined />}
        </button>

        {/* 用户菜单 */}
        <div className="user-menu-wrapper">
          <Dropdown dropdownRender={() => userMenu} trigger={['click']}>
            <button className="user-trigger" aria-haspopup="true">
              <UserOutlined />
              <span className="username">超级管理员</span>
            </button>
          </Dropdown>
        </div>
      </div>

      {/* 全局股票搜索弹窗 */}
      <StockSearch open={searchOpen} onClose={() => setSearchOpen(false)} />
    </header>
  );
};

export default TopBar;