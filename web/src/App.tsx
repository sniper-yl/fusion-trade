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
          // DS-DEV-058 批A：antd token 全部改为消费 CSS token（单源，禁字面量副本）；
          // 亮/暗成对由 styles.css :root/[data-theme] 切换，此处不再区分主题
          colorBgLayout: 'var(--bg-primary)',
          colorBgContainer: 'var(--bg-card)',
          colorBorder: 'var(--border-color)',
          colorText: 'var(--text-primary)',
          colorTextSecondary: 'var(--text-secondary)',
          colorPrimary: 'var(--color-blue)',
          lineWidth: 1,
          // DS-DEV-058 批C：弹层层级单源——zIndexPopupBase=1000 与 styles.css --z-drawer-mask(1000)
          // 同值同源（antd token 仅收数值、不收 var()，同 echarts 豁免口径）；antd mask=1000/panel=1001/1002
          // 由 base 派生，与 --z-topbar(100)/--z-sidebar(90) 同族（禁散落硬编码）
          zIndexPopupBase: 1000,
          motion: false,
        },
        components: {
          Table: {
            cellPaddingBlock: 4,
            cellPaddingInline: 8,
            headerBg: 'var(--bg-card)',
            rowHoverBg: 'var(--bg-hover)',
            borderColor: 'var(--border-light)',
            fontSize: 12,
          },
          Card: { paddingLG: 12, borderRadiusLG: 6, headerFontSize: 13 },
          Tabs: { horizontalItemPadding: '8px 0', titleFontSize: 12, cardGutter: 8 },
          Button: { paddingInline: 12, fontSize: 12, fontWeight: 400, primaryShadow: 'none', defaultShadow: 'none', dangerShadow: 'none' },
          // DS-DEV-057 病灶③：contentFontSize 24→18 与首页指数卡/基线 §3.1（content 18px）统一；
          // 字重无 antd token，由 styles.css 同特异性规则补 600（非 !important，见 R1 边界说明）
          Statistic: { contentFontSize: 18, titleFontSize: 11 },
          Tag: { fontSizeSM: 11, defaultBg: 'var(--bg-hover)', defaultColor: 'var(--text-secondary)' },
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