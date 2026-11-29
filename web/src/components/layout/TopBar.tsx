// 顶栏 - Logo、搜索、通知、用户菜单

import React, { useState, useRef, useEffect } from 'react';
import { useApp } from '../../context/AppContext';
import { SearchOutlined, BellOutlined, UserOutlined, SettingOutlined, MenuUnfoldOutlined, MenuFoldOutlined, SunOutlined, MoonOutlined } from '@ant-design/icons';
import { Menu, Dropdown } from 'antd';
import { StockSearch } from '../common/StockSearch';
import './TopBar.css';

export const TopBar: React.FC = () => {
  const { state, dispatch } = useApp();
  const [searchVisible, setSearchVisible] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);
  const [notifications, setNotifications] = useState<Array<{id: string; level: string; title: string; content: string; time: string; read: boolean}>>([]);

  // 切换主题
  const toggleTheme = () => {
    const newTheme = state.theme === 'light' ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', newTheme);
    localStorage.setItem('theme', newTheme);
    // 这里需要 dispatch 更新主题状态
  };

  // 切换侧边栏
  const toggleSidebar = () => {
    // 需要 dispatch 更新侧边栏状态
  };

  // 打开搜索
  const openSearch = () => {
    setSearchVisible(true);
    setTimeout(() => searchRef.current?.focus(), 0);
  };

  // 关闭搜索
  const closeSearch = () => {
    setSearchVisible(false);
  };

  // 键盘快捷键
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        openSearch();
      }
      if (e.key === 'Escape') {
        closeSearch();
      }
      if ((e.metaKey || e.ctrlKey) && e.key === 'b') {
        e.preventDefault();
        // toggleSidebar()
      }
      if (e.key === 'Escape') {
        // 关闭抽屉、模态框等
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, []);

  // 模拟通知数据
  const mockNotifications = [
    { id: '1', level: 'red', title: '涨停预警', content: 'sh.600519 涨停，成交额 12.5 亿', time: '09:32:15', read: false },
    { id: '2', level: 'orange', title: '异动提醒', content: 'sz.000001 放量上涨 5.2%，主力净流入 2.3 亿', time: '09:45:22', read: false },
    { id: '3', level: 'yellow', title: '技术形态', content: 'sh.600036 形成双底形态，关注颈线位突破', time: '10:15:33', read: true },
    { id: '4', level: 'blue', title: '研报发布', content: '中信证券发布贵州茅台深度报告，维持买入评级', time: '09:00:00', read: true },
  ];

  const unreadCount = mockNotifications.filter(n => !n.read).length;

  const notificationMenu = (
    <Menu
      items={[
        { label: '全部标记已读', key: 'read-all', icon: 'check-circle' },
        { type: 'divider' },
        ...mockNotifications.map(n => ({
          key: n.id,
          label: (
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8, padding: '4px 0' }}>
              <span style={{ 
                width: 8, height: 8, borderRadius: '50%', 
                background: n.level === 'red' ? '#c62828' : 
                           n.level === 'orange' ? '#e67e22' : 
                           n.level === 'yellow' ? '#f39c12' : '#3498db',
                flexShrink: 0, marginTop: 4 
              }} />
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 2 }}>
                  <span style={{ fontWeight: 500, fontSize: 13 }}>{n.title}</span>
                  <span style={{ fontSize: 11, color: '#999' }}>{n.time}</span>
                </div>
                <div style={{ fontSize: 12, color: '#666', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {n.content}
                </div>
              </div>
            </div>
          ),
        })),
        { type: 'divider' },
        { label: '查看所有通知', key: 'view-all' },
      ]}
    />
  );

  const userMenu = (
    <Menu
      items={[
        { label: '个人中心', key: 'profile', icon: 'user' },
        { label: '设置', key: 'settings', icon: 'setting' },
        { type: 'divider' },
        { label: '切换主题', key: 'theme', icon: 'sun' },
        { type: 'divider' },
        { label: '退出登录', key: 'logout', icon: 'logout', danger: true },
      ]}
    />
  );

  return (
    <header className="top-bar" role="banner">
      <div className="top-bar-left">
        <button 
          className="sidebar-toggle" 
          onClick={() => {}}
          aria-label={state.sidebarCollapsed ? '展开侧边栏' : '折叠侧边栏'}
          aria-expanded={!state.sidebarCollapsed}
        >
          {state.sidebarCollapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
        </button>
        <div className="logo" onClick={() => window.location.href = '/'}>
          <span>Fusion<span>Trader</span></span>
        </div>
      </div>

      <div className="top-bar-center">
        <div className="nav-tabs" role="tablist">
          {[
            { key: 'dashboard', label: '仪表盘', icon: 'dashboard' },
            { key: 'watch', label: '盯盘', icon: 'stock' },
            { key: 'backtest', label: '回测', icon: 'line-chart' },
            { key: 'data', label: '数据', icon: 'database' },
          ].map(tab => (
            <button
              key={tab.key}
              role="tab"
              aria-selected={false}
              className={`nav-tab ${false ? 'active' : ''}`}
              onClick={() => {}}
            >
              <span>{tab.label}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="top-bar-right">
        {/* 搜索 */}
        <div className="search-wrapper" style={{ position: 'relative' }}>
          <button 
            className="search-trigger" 
            onClick={() => {}}
            aria-label="搜索股票 (⌘K)"
            aria-expanded={false}
          >
            <SearchOutlined />
            <span className="search-placeholder">搜索股票代码/名称 (⌘K)</span>
            <kbd style={{ marginLeft: 8, fontSize: 11, padding: '1px 4px', background: '#f0f0f0', borderRadius: 3 }}>⌘K</kbd>
          </button>
          
          {false && (
            <div className="search-dropdown" role="search">
              <input
                ref={searchRef}
                type="text"
                placeholder="输入代码/名称/拼音..."
                autoFocus
                onKeyDown={(e) => { if (e.key === 'Escape') closeSearch(); }}
              />
            </div>
          )}
        </div>

        {/* 通知 */}
        <div className="notification-wrapper" style={{ position: 'relative' }}>
          <button 
            className="notification-trigger"
            onClick={() => {}}
            aria-label={`通知 (${3} 未读)`}
            aria-expanded={false}
            aria-haspopup="true"
          >
            <BellOutlined />
            {3 > 0 && <span className="notification-badge">{3 > 99 ? '99+' : 3}</span>}
          </button>
        </div>

        {/* 主题切换 */}
        <button 
          className="theme-toggle" 
          onClick={() => {}}
          aria-label="切换主题"
          aria-pressed={false}
        >
          <SunOutlined />
        </button>

        {/* 用户菜单 */}
        <div className="user-menu-wrapper" style={{ position: 'relative' }}>
          <button 
            className="user-trigger"
            onClick={() => {}}
            aria-expanded={false}
            aria-haspopup="true"
          >
            <UserOutlined />
            <span className="username">超级管理员</span>
          </button>
        </div>
      </div>
    </header>
  );
};

export default TopBar;