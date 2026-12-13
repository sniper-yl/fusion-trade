// 顶栏 - Logo、导航、搜索、通知、全局状态条、用户菜单
// R-4 (DS-DEV-030 续令①)：清除 mock 假通知（R1 红线）；全部按钮真实接线
// DS-DEV-039：X-2 全局状态条四时间 / X-4 导航单套「市场」/ X-7 键盘 1-5·N·/ / U-1 无主题切换

import React, { useState, useEffect } from 'react';
import { useApp } from '../../context/AppContext';
import { SearchOutlined, BellOutlined, UserOutlined, MenuUnfoldOutlined, MenuFoldOutlined } from '@ant-design/icons';
import { Menu, Dropdown, Empty, DatePicker } from 'antd';
import dayjs from 'dayjs';
import { StockSearch } from '../common/StockSearch';
import { api, type DataFreshnessResp } from '../../api';
import { UI_CONFIG } from '../../ui-config';
import './TopBar.css';

// DS-DEV-072 #1（DS-AR-070 #1 裁定）：顶部二级 Tab 改为按当前模块动态渲染（MODULES 后端返回，前端禁写死）
// as-is NAV_TABS 四页签结构随裁定废止
const KEY_PAGE_MAP: Record<string, string> = {
  '1': 'dashboard', '2': 'watch', '3': 'backtest', '4': 'data', '5': 'data',
};

export const TopBar: React.FC = () => {
  const { state, dispatch } = useApp();
  // 搜索弹窗（接 StockSearch；无 mock 数据，消费 /api/universe 真实检索）
  const [searchOpen, setSearchOpen] = useState(false);
  // DS-DEV-072 #1：MODULES 后端返回（与 Sidebar 同源；二级 Tab 按 activeModule 动态渲染）
  const [modules, setModules] = useState<{ key: string; title: string; subs: { key: string; label: string; anchor_sub?: string; anchor_target?: string }[] }[]>([]);
  useEffect(() => {
    api.navModules().then((r) => setModules(r.modules ?? [])).catch(() => setModules([]));
  }, []);
  const activeModuleDef = modules.find((m) => m.key === state.activeModule) ?? modules[0];
  const subs = activeModuleDef?.subs ?? [];
  // MODULE_VIEW：子页 → legacy 视图映射（与 Sidebar 同表，视图路由在 MainView）
  const SUB_VIEW: Record<string, string> = {
    mkt: 'dashboard', ladder: 'dashboard', sec: 'dashboard',
    top: 'watch', cmp: 'watch',
    pos: 'watch', attr: 'watch', trade: 'watch',
    perf: 'backtest', siglib: 'backtest', paper: 'backtest',
    ov: 'data', qc: 'data', dp: 'settings', tp: 'settings', ui: 'settings',
  };
  // DS-DEV-039 X-2：全局数据新鲜度状态条（消费 /api/data/freshness 四时间 + etl/sync 真实时间）
  const [freshness, setFreshness] = useState<DataFreshnessResp | null>(null);
  const [lastSync, setLastSync] = useState<string | null>(null);
  const [lastIngest, setLastIngest] = useState<string | null>(null);

  // 消息未读数：消费全局 Context 真实消息流（无源=0，不渲染角标——R1 红线，禁 mock）
  const unreadCount = state.messages.filter((m) => !m.read).length;

  useEffect(() => {
    void api.dataFreshness().then(setFreshness).catch(() => {});
    // 上次同步 = sync-status 各数据集 mtime 最大值；上次入库 = etl-logs 最新一条 ts
    void api.dataSyncStatus()
      .then((s) => {
        const times = Object.values(s.datasets ?? {}).map((d: any) => d?.latest_mtime).filter(Boolean).sort();
        setLastSync(times.length ? String(times[times.length - 1]) : null);
      })
      .catch(() => {});
    void api.dataEtlLogs()
      .then((e) => setLastIngest(e.logs?.[0]?.ts ? String(e.logs[0].ts) : null))
      .catch(() => {});
  }, []);

  // 键盘快捷键（X-7）：1-5 切页、/ 搜索、Esc 关闭、⌘K 搜索、⌘B 折叠、Ctrl+Shift+D 开发者模式
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const typing = !!target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName) || target?.isContentEditable;
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setSearchOpen(true);
        return;
      }
      if (e.key === 'Escape') {
        setSearchOpen(false);
        return;
      }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'b') {
        e.preventDefault();
        dispatch({ type: 'SET_SIDEBAR_COLLAPSED', collapsed: !state.sidebarCollapsed });
        return;
      }
      if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === 'd') {
        e.preventDefault();
        dispatch({ type: 'SET_DEV_MODE', devMode: !state.devMode });
        return;
      }
      if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
      // 1-5 切页（ui-config enableKeyboard）
      if (KEY_PAGE_MAP[e.key]) {
        e.preventDefault();
        dispatch({ type: 'SET_ACTIVE_TAB', tab: KEY_PAGE_MAP[e.key] as typeof state.activeTab });
        return;
      }
      // / 聚焦搜索（原型键盘：/ 搜索）
      if (e.key === '/') {
        e.preventDefault();
        setSearchOpen(true);
      }
      // N 记一笔（ui-config enableKeyboard：N 记一笔——切盯盘页并打开录入，由 WatchView 承接弹窗）
      if (e.key.toLowerCase() === 'n') {
        e.preventDefault();
        dispatch({ type: 'SET_ACTIVE_TAB', tab: 'watch' as typeof state.activeTab });
        window.dispatchEvent(new CustomEvent('fusiontrader:new-trade'));
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [dispatch, state.sidebarCollapsed, state.devMode, setSearchOpen]);

  // DS-DEV-039 X-2：陈旧判定阈值来自 ui-config dataStaleWarnDays（X-9 开关消费）
  const staleWarnDays = UI_CONFIG.dataStaleWarnDays;
  const lagVal = freshness?.derivedLimitLag;
  const staleFlag = lagVal != null && lagVal >= staleWarnDays;

  // 通知下拉：无源态如实空展示（待 /api/messages 真实源就绪后接线，禁 mock）
  const notificationMenu = (
    <Menu
      items={[
        {
          key: 'empty',
          label: <Empty description="暂无消息源" image={Empty.PRESENTED_IMAGE_SIMPLE} style={{ margin: 'calc(12px * var(--density)) 0' }} />,
          disabled: true,
        },
      ]}
    />
  );

  const userMenu = (
    <Menu
      items={[
        { label: '用户', key: 'user', icon: <UserOutlined /> },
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
        {/* DS-DEV-072 #1：顶部二级 Tab——按当前模块动态渲染 MODULES.subs（后端返回） */}
        <div className="nav-tabs" role="tablist">
          {subs.map((s) => (
            <button
              key={s.key}
              role="tab"
              aria-selected={state.activeSub === s.key}
              className={`nav-tab ${state.activeSub === s.key ? 'active' : ''}`}
              onClick={() => {
                // DS-DEV-309：带定位元数据的页签（后端注册表声明）→ 切到 anchor_sub 页并带定位目标；
                // 不带元数据的页签行为不变（sub 仍为自身 key，anchor=null）
                const targetSub = s.anchor_sub ?? s.key;
                dispatch({
                  type: 'SET_NAV',
                  module: activeModuleDef?.key ?? state.activeModule,
                  sub: targetSub,
                  view: (SUB_VIEW[targetSub] ?? 'dashboard') as any,
                  anchor: s.anchor_target ?? null,
                });
              }}
            >
              <span>{s.label}</span>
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

        {/* DS-DEV-042 GL-5：全局日期锚点（原型 .date-anchor：所有页签共享「查看哪一天」；点击切换日期；UI_CONFIG.dateAnchor='latest' 时不消费） */}
        {UI_CONFIG.dateAnchor !== 'latest' && (
          <div className="date-anchor-wrapper" aria-label="全局日期锚点">
            <DatePicker
              size="small"
              allowClear
              placeholder="查看哪一天"
              value={state.selectedDate ? dayjs(state.selectedDate) : null}
              onChange={(d) => dispatch({ type: 'SET_SELECTED_DATE', date: d ? d.format('YYYY-MM-DD') : null })}
              style={{ fontSize: 11 }}
            />
          </div>
        )}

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

      {/* DS-DEV-086R：数据新鲜度状态条改为顶栏独立一行（不再与二级 Tab 争宽，修「二级菜单错行」） */}
      <div className="freshness-bar" role="status" aria-label="数据新鲜度状态">
        <span className="freshness-item">
          数据截止 <b>{freshness?.dataThrough ?? '—'}</b>
        </span>
        <span className="freshness-item">
          派生表 <b className={staleFlag ? 'stale' : ''}>{freshness?.derivedLimitThrough ?? '—'}</b>
          {/* DS-DEV-061 病灶②：staleFlag 真但日期为 null 时禁「未更新至 —」悬空——整行隐藏 */}
          {staleFlag && freshness?.derivedLimitThrough
            ? <i className="stale-note">未更新至 {freshness.derivedLimitThrough}</i>
            : null}
        </span>
        <span className="freshness-item">
          上次同步 <b>{lastSync ?? '—'}</b>
        </span>
        <span className="freshness-item">
          上次入库 <b>{lastIngest ?? '—'}</b>
        </span>
      </div>

      {/* 全局股票搜索弹窗 */}
      <StockSearch open={searchOpen} onClose={() => setSearchOpen(false)} />
    </header>
  );
};

export default TopBar;