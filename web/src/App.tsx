import React, { useEffect, useState } from 'react';
import {
  Layout, Menu, Typography, Card, Tag, Button, Space, Tooltip, Badge,
  Row, Col, Statistic, Spin, Empty, Divider, Input, Table, Select,
} from 'antd';
import * as echarts from 'echarts';
import {
  UNVERIFIED, APP_TITLE, LINE_LABEL, GLOBAL_CAPTION, TABS,
  FOOTER_CAPTION, FOOTER,
} from './copy';
import { api, type UniverseResp } from './api';
import { DashboardView } from './components/DashboardView';
import { WatchView } from './components/WatchView';
import { BacktestView } from './components/BacktestView';
import { DataView } from './components/DataView';
import { UNIVERSE, ADVICE, POSITION, PANORAMA, FUNDFLOW, SECTORFUND, WATCHLIST, REVIEW, MONITOR, TRADE, QUANT, S14, POSTCLOSE, DEV } from './copy';

const { Header, Content, Footer, Sider } = Layout;
const { Title, Text } = Typography;

const s = (v: unknown): string => (v === null || v === undefined || v === '' ? '—' : String(v));

function StatusTag() {
  return <Tag color="default">{UNVERIFIED}</Tag>;
}

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 12 }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}

// ========================================================================
// 主 App：FreqUI 骨架（顶栏导航 + 四页签路由 + 开发者模式）
// ========================================================================

export default function App() {
  const [tab, setTab] = useState('dashboard');
  const [dates, setDates] = useState<string[]>([]);
  const [health, setHealth] = useState('');
  const [tick, setTick] = useState(0);
  const [devMode, setDevMode] = useState(false);

  // 开发者模式快捷键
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
    void api.health().then((h) => setHealth(h.line)).catch(() => setHealth(''));
    void api.universe('', '', 1, 0).then((u) => {
      setDates(u.rebalance_dates);
    }).catch(() => setDates([]));
  }, []);

  // 过滤菜单项
  const userTabs = TABS.filter(t => !t.devOnly);
  const devTabs = TABS.filter(t => t.devOnly);
  const visibleTabs = devMode ? TABS : userTabs;

  // 用户页渲染
  const renderUserPage = (key: string) => {
    switch (key) {
      case 'dashboard': return <DashboardView />;
      case 'watch': return <WatchView />;
      case 'backtest': return <BacktestView />;
      case 'data': return <DataView />;
      default: return <DashboardView />;
    }
  };

  // 开发者页渲染（保留原技术页）
  const renderDevPage = (key: string) => {
    switch (key) {
      case 'dev_monitor': return <DevMonitorView dates={dates} />;
      case 'dev_trade': return <DevTradeView />;
      case 'dev_quant': return <DevQuantView />;
      case 'dev_s14': return <DevS14View dates={dates} />;
      case 'dev_postclose': return <DevPostcloseView dates={dates} />;
      default: return null;
    }
  };

  const renderContent = () => {
    if (devMode && devTabs.some(t => t.key === tab)) {
      return renderDevPage(tab);
    }
    return renderUserPage(tab);
  };

  return (
    <Layout style={{ minHeight: '100vh', background: '#f5f6f8' }}>
      {/* 顶部导航栏 - FreqUI 风格 */}
      <Header style={{ background: '#ffffff', borderBottom: '1px solid #e5e7eb', padding: '0 24px', height: 56, position: 'sticky', top: 0, zIndex: 100 }}>
        <Row align="middle" justify="space-between" style={{ height: '100%' }}>
          <Col>
            <Space>
              <Title level={4} style={{ margin: 0 }}>{APP_TITLE}</Title>
              <Badge status={devMode ? 'processing' : 'success'} text={devMode ? DEV.enabledTip : DEV.disabledTip} />
            </Space>
          </Col>
          <Col>
            <Space>
              <Text type="secondary" style={{ fontSize: 12 }}>{health || LINE_LABEL}</Text>
              <StatusTag />
              <Tooltip title="开发者模式 (Ctrl+Shift+D)">
                <Button type={devMode ? 'primary' : 'default'} size="small" onClick={() => setDevMode(d => !d)}>
                  {devMode ? '🔧 开发者模式' : '👤 用户模式'}
                </Button>
              </Tooltip>
            </Space>
          </Col>
        </Row>
      </Header>

      <Layout style={{ display: 'flex', flex: 1 }}>
        {/* 左侧菜单 Sider - 始终显示；开发者模式追加技术分区 */}
        <Sider
          trigger={null}
          collapsible
          collapsed={false}
          width={220}
          breakpoint="lg"
          theme="light"
          style={{ background: '#fff', borderRight: '1px solid #e5e7eb', height: 'calc(100vh - 56px)', position: 'sticky', top: 56 }}
        >
          <div style={{ padding: '16px 12px', borderBottom: '1px solid #e5e7eb' }}>
            <Title level={4} style={{ margin: 0 }}>功能导航</Title>
          </div>
          <Menu
            mode="inline"
            selectedKeys={[tab]}
            items={visibleTabs.map(t => ({ key: t.key, label: t.label }))}
            onClick={(e) => setTab(e.key)}
            style={{ marginTop: 8 }}
          />
          <div style={{ position: 'absolute', bottom: 12, left: 12, right: 12, paddingTop: 12 }}>
            <Button type="link" size="small" onClick={() => setDevMode(d => !d)}>
              {devMode ? '退出开发者模式 (Ctrl+Shift+D)' : '进入开发者模式 (Ctrl+Shift+D)'}
            </Button>
          </div>
        </Sider>

        <Layout style={{ flex: 1, display: 'flex', flexDirection: 'column', minHeight: 'calc(100vh - 56px)' }}>
          <Content style={{ padding: '16px 24px', flex: 1, overflow: 'auto', background: '#f5f6f8' }}>
            <Caption text={GLOBAL_CAPTION} />
            {renderContent()}
          </Content>
          <Footer style={{ textAlign: 'center', background: '#ffffff', color: '#6b7280', fontSize: 12, borderTop: '1px solid #e5e7eb' }}>
            {FOOTER_CAPTION} | {devMode ? '开发者模式 · Ctrl+Shift+D 退出' : '用户模式 · Ctrl+Shift+D 进入开发者模式'}
          </Footer>
        </Layout>
      </Layout>
    </Layout>
  );
}

// ========================================================================
// 开发者模式页面（保留原技术页，开发者模式可见）
// ========================================================================

function DevMonitorView({ dates }: { dates: string[] }) {
  return <Card title={MONITOR.title} extra={<StatusTag />}><Caption text={MONITOR.desc} /><Empty description="开发者模式页面" /></Card>;
}
function DevTradeView() {
  return <Card title={TRADE.title} extra={<StatusTag />}><Caption text={TRADE.desc} /><Empty description="开发者模式页面" /></Card>;
}
function DevQuantView() {
  return <Card title={QUANT.title} extra={<StatusTag />}><Caption text={QUANT.desc} /><Empty description="开发者模式页面" /></Card>;
}
function DevS14View({ dates }: { dates: string[] }) {
  return <Card title={S14.title} extra={<StatusTag />}><Caption text={S14.desc} /><Empty description="开发者模式页面" /></Card>;
}
function DevPostcloseView({ dates }: { dates: string[] }) {
  return <Card title={POSTCLOSE.title} extra={<StatusTag />}><Caption text={POSTCLOSE.desc} /><Empty description="开发者模式页面" /></Card>;
}