/** App 全局状态管理 - Context + Reducer + Provider（DS-DEV-029 仪表盘重构）
 * 单一事实来源，单向数据流；子组件通过 useApp() 消费
 */
import React, { createContext, useContext, useReducer, ReactNode } from 'react';

// ============ 状态类型 ============

// DS-DEV-072 #7（DS-AR-070 #7 裁定）：抽屉收敛 5 页签 K线+模型分/概况/财务/资讯/资金流
export type DrawerTab = 'chart' | 'overview' | 'finance' | 'news' | 'fundflow';
export type LayoutMode = 'full' | 'sidebar-collapsed' | 'mobile';
export type AlertLevel = 'red' | 'orange' | 'yellow' | 'blue';
export type MainTab = 'dashboard' | 'watch' | 'backtest' | 'data' | 'settings';

// DS-DEV-072 #1（DS-AR-070 #1 裁定）：两级导航状态——侧栏一级 6 模块 + 顶部二级 16 子页
// 模块/子页清单由后端 /api/nav/modules 返回（MODULES 唯一可信来源，前端禁写死）
export interface NavState {
  activeModule: string; // 'dash' | 'watch' | 'live' | 'bt' | 'data' | 'set'（以后端注册表为准）
  activeSub: string;    // 子页 key（mkt/ladder/sec/top/cmp/...）
}

export interface AppState {
  // 核心选中态（全链路联动）
  selectedCode: string | null;
  drawerOpen: boolean;
  drawerTab: DrawerTab;
  // 主页签（legacy：MainView 仍按 activeTab 渲染视图；SET_NAV 会同步映射）
  activeTab: MainTab;
  // DS-DEV-072：两级导航（模块:子页，DS-AR-070 #1 裁定采纳 to-be）
  activeModule: string;
  activeSub: string;
  // DS-DEV-309：页签定位（后端注册表 anchor_target 驱动；seq 供重复点击同一目标时重新触发）
  anchorTarget: string | null;
  anchorSeq: number;
  // UI 状态
  sidebarCollapsed: boolean;
  layoutMode: LayoutMode;
  devMode: boolean;
  theme: 'dark';  // U-1：仅暗色，无亮色双轨
  // GL-5 全局日期锚点（原型 .date-anchor：所有页签共享「查看哪一天」；null=latest）
  selectedDate: string | null;
  // 用户资产
  trades: Array<Record<string, any>>;
  review: any;
  // 自选股
  watchlist: Array<{
    code: string;
    name: string;
    signal: string;
    tag: string;
    price: number;
    changePct: number;
    group?: string;
  }>;
  // 实时消息/告警（红/橙/黄/蓝四级）
  messages: Array<{
    id: string; timestamp: number; level: AlertLevel;
    title: string; content: string; code?: string; read: boolean; source: string;
  }>;
  alerts: Array<{
    id: string; level: AlertLevel; title: string; message: string;
    code?: string; timestamp: number; acknowledged: boolean;
  }>;
  // 报价
  quotes: Record<string, any>;
  // 盯盘数据
  watchResp: any;
  panorama: any;
  // 大盘研判
  marketJudgement: any;
  marketBreadth: any;
  volumeStats: any;
  marketIndices: any;
}

// ============ Action 类型 ============

export type AppAction =
  | { type: 'SELECT_STOCK'; code: string; source?: 'sidebar' | 'chart' | 'trade' | 'search' | 'table' }
  | { type: 'SET_DRAWER_OPEN'; open: boolean }
  | { type: 'SET_DRAWER_TAB'; tab: DrawerTab }
  | { type: 'SET_ACTIVE_TAB'; tab: MainTab }
  | { type: 'SET_NAV'; module: string; sub: string; view: MainTab; anchor?: string | null }
  | { type: 'SET_SIDEBAR_COLLAPSED'; collapsed: boolean }
  | { type: 'SET_LAYOUT_MODE'; mode: LayoutMode }
  | { type: 'SET_DEV_MODE'; devMode: boolean }
  | { type: 'SET_SELECTED_DATE'; date: string | null }
  | { type: 'SET_ALERTS'; alerts: Array<{ id: string; level: AlertLevel; title: string; message: string; code?: string; timestamp: number; acknowledged: boolean }> }
  | { type: 'ADD_ALERT'; alert: { id: string; level: AlertLevel; title: string; message: string; code?: string; timestamp: number; acknowledged: boolean } }
  | { type: 'ACK_ALERT'; id: string }
  | { type: 'ADD_MESSAGE'; message: { id: string; timestamp: number; level: AlertLevel; title: string; content: string; code?: string; read: boolean; source: string } }
  | { type: 'SET_MESSAGES'; messages: AppState['messages'] }
  | { type: 'SET_TRADES'; trades: Array<Record<string, any>> }
  | { type: 'SET_REVIEW'; review: any }
  | { type: 'SET_PANORAMA'; panorama: any }
  | { type: 'SET_WATCH_RESP'; resp: any }
  | { type: 'SET_MARKET_JUDGEMENT'; judgement: any }
  | { type: 'SET_MARKET_BREADTH'; breadth: any }
  | { type: 'SET_VOLUME_STATS'; stats: any }
  | { type: 'SET_MARKET_INDICES'; indices: any };

// ============ 初始状态 ============

const initialState: AppState = {
  selectedCode: null,
  drawerOpen: false,
  drawerTab: 'chart',
  activeTab: 'dashboard',
  // DS-DEV-072 #1：两级导航初始（默认看板-市场总览）
  activeModule: 'dash',
  activeSub: 'mkt',
  anchorTarget: null,
  anchorSeq: 0,
  sidebarCollapsed: false,
  layoutMode: 'full',
  devMode: false,
  theme: 'dark',
  selectedDate: null,
  trades: [],
  review: null,
  watchlist: [],
  messages: [],
  alerts: [],
  quotes: {},
  watchResp: null,
  panorama: null,
  marketJudgement: null,
  marketBreadth: null,
  volumeStats: null,
  marketIndices: null,
};

// ============ Reducer ============

function appReducer(state: AppState, action: AppAction): AppState {
  switch (action.type) {
    case 'SELECT_STOCK':
      return { ...state, selectedCode: action.code, drawerOpen: true, drawerTab: 'chart' };
    case 'SET_DRAWER_OPEN':
      return { ...state, drawerOpen: action.open };
    case 'SET_DRAWER_TAB':
      return { ...state, drawerTab: action.tab };
    case 'SET_ACTIVE_TAB':
      return { ...state, activeTab: action.tab };
    case 'SET_NAV':
      // DS-DEV-072 #1：模块:子页 切换；view 同步 legacy activeTab（MainView 视图路由不变）
      // DS-DEV-309：带 anchor 时记录定位目标并递增 seq（同目标重复点击可再次滚动+高亮）
      return {
        ...state,
        activeModule: action.module,
        activeSub: action.sub,
        activeTab: action.view,
        anchorTarget: action.anchor ?? null,
        anchorSeq: action.anchor ? state.anchorSeq + 1 : state.anchorSeq,
      };
    case 'SET_SIDEBAR_COLLAPSED':
      return { ...state, sidebarCollapsed: action.collapsed };
    case 'SET_LAYOUT_MODE':
      return { ...state, layoutMode: action.mode };
    case 'SET_DEV_MODE':
      return { ...state, devMode: action.devMode };
    case 'SET_SELECTED_DATE':
      return { ...state, selectedDate: action.date };
    case 'SET_ALERTS':
      return { ...state, alerts: action.alerts };
    case 'ADD_ALERT':
      return { ...state, alerts: [action.alert, ...state.alerts].slice(0, 50) };
    case 'ACK_ALERT':
      return { ...state, alerts: state.alerts.map(a => a.id === action.id ? { ...a, acknowledged: true } : a) };
    case 'ADD_MESSAGE':
      return { ...state, messages: [action.message, ...state.messages].slice(0, 200) };
    case 'SET_MESSAGES':
      return { ...state, messages: action.messages };
    case 'SET_TRADES':
      return { ...state, trades: action.trades };
    case 'SET_REVIEW':
      return { ...state, review: action.review };
    case 'SET_PANORAMA':
      return { ...state, panorama: action.panorama };
    case 'SET_WATCH_RESP':
      return { ...state, watchResp: action.resp };
    case 'SET_MARKET_JUDGEMENT':
      return { ...state, marketJudgement: action.judgement };
    case 'SET_MARKET_BREADTH':
      return { ...state, marketBreadth: action.breadth };
    case 'SET_VOLUME_STATS':
      return { ...state, volumeStats: action.stats };
    case 'SET_MARKET_INDICES':
      return { ...state, marketIndices: action.indices };
    default:
      return state;
  }
}

// ============ Context ============

export const AppContext = createContext<{ state: AppState; dispatch: React.Dispatch<AppAction> } | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(appReducer, initialState);
  return <AppContext.Provider value={{ state, dispatch }}>{children}</AppContext.Provider>;
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used within AppProvider');
  return ctx;
}