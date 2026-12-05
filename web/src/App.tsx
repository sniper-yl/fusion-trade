/** App.tsx - DS-DEV-029/030 前端仪表盘
 *
 * AppProvider（状态管理）+ ThemeProvider（深色唯一，U-1 合规）+ AntD ConfigProvider darkAlgorithm（R-5b 单轨）
 * LayoutShell（仪表盘 Shell：TopBar/Sidebar/MainView/BottomBar/StockDetailDrawer）
 */
import React from 'react';
import { ConfigProvider, theme as antdTheme } from 'antd';
import { AppProvider } from './context/AppContext';
import { ThemeProvider } from './context/ThemeContext';
import { LayoutShell } from './components/layout/LayoutShell';

function ThemedApp() {
  return (
    <ConfigProvider
      theme={{
        algorithm: antdTheme.darkAlgorithm,
        token: {
          borderRadius: 4,
          borderRadiusLG: 6,
          fontSize: 12,
          // DS-DEV-057 病灶③（R-5b）：字体栈唯一源 = styles.css --font-sans（含 Segoe UI），
          // antd token 经 var() 消费同一来源，禁再写字面量副本
          fontFamily: 'var(--font-sans)',
          controlHeight: 28,
          controlHeightSM: 24,
          boxShadow: 'none',
          boxShadowSecondary: 'none',
          boxShadowTertiary: 'none',
          colorBgLayout: '#0e1116',
          colorBgContainer: '#151a21',
          colorBorder: '#252d38',
          colorText: '#d6dde6',
          colorTextSecondary: '#8b97a6',
          colorPrimary: '#2f6fed',
          lineWidth: 1,
          motion: false,
        },
        components: {
          Table: {
            cellPaddingBlock: 4,
            cellPaddingInline: 8,
            headerBg: '#151a21',
            rowHoverBg: '#1c232c',
            borderColor: '#1e242d',
            fontSize: 12,
          },
          Card: { paddingLG: 12, borderRadiusLG: 6, headerFontSize: 13 },
          Tabs: { horizontalItemPadding: '8px 0', titleFontSize: 12, cardGutter: 8 },
          Button: { paddingInline: 12, fontSize: 12, fontWeight: 400, primaryShadow: 'none', defaultShadow: 'none', dangerShadow: 'none' },
          // DS-DEV-057 病灶③：contentFontSize 24→18 与首页指数卡/基线 §3.1（content 18px）统一；
          // 字重无 antd token，由 styles.css 同特异性规则补 600（非 !important，见 R1 边界说明）
          Statistic: { contentFontSize: 18, titleFontSize: 11 },
          Tag: { fontSizeSM: 11, defaultBg: '#1c232c', defaultColor: '#8b97a6' },
          Modal: { titleFontSize: 15 },
          Alert: { fontSize: 12, withDescriptionPadding: '8px 12px' },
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