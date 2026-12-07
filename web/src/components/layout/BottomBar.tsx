/** BottomBar - 成交流水 + 消息流 + 策略状态 + 数据时点
 *
 * DS-DEV-053（UI 高度观感 P1）：
 * - 可折叠：收起按钮 / 把手单击 / 右下角展开钮三处切换；折叠态高度 0 → 主区 = 视口−48px
 * - 展开态拖拽调高：上沿把手拖拽，边界 120px ~ 视口 60%（clamp）
 * - 记忆：折叠态 + 高度各存 localStorage（刷新恢复，优先于 ui-config 开关）
 * - 首访折叠状态可配：ui-config `bottomBarCollapsed`（双源同步 ui-prototype/ui-config.json）
 * - 展开态默认高度 280px（原值不变，仅改「写死」为「可配置可拖拽」）
 * 视觉守 DS-DEV-039 基线：暗色 / 零阴影 / 圆角≤6 / 颜色走 var() token。
 */
import React, { useEffect, useRef, useState } from 'react';
import { Tabs, Table, Tag, Typography, Empty, Button } from 'antd';
import { DownOutlined, UpOutlined } from '@ant-design/icons';
import { useApp } from '../../context/AppContext';
import { UI_CONFIG } from '../../ui-config';

const { Text } = Typography;

/** localStorage 键（折叠态 / 高度分键记忆） */
const LS_COLLAPSED = 'fusiontrader.bottomBar.collapsed';
const LS_HEIGHT = 'fusiontrader.bottomBar.height';

/** 展开态默认高度（原写死 280px，现为可拖拽的默认值） */
const DEFAULT_HEIGHT = 280;
/** 拖拽边界：120px ~ 视口 60% */
const MIN_HEIGHT = 120;
const MAX_RATIO = 0.6;
/** 把手单击与拖拽的区分阈值（px） */
const DRAG_THRESHOLD = 3;

const clampHeight = (h: number): number => {
  const max = Math.max(MIN_HEIGHT, Math.round(window.innerHeight * MAX_RATIO));
  return Math.min(Math.max(Math.round(h), MIN_HEIGHT), max);
};

/** 首访（无 localStorage 记录）→ 跟 ui-config 开关；有记录 → 记录优先 */
const readCollapsed = (): boolean => {
  try {
    const v = localStorage.getItem(LS_COLLAPSED);
    if (v !== null) return v === '1';
  } catch { /* localStorage 不可用 → 走 config 默认 */ }
  return UI_CONFIG.bottomBarCollapsed;
};

const readHeight = (): number => {
  try {
    const v = Number(localStorage.getItem(LS_HEIGHT));
    if (Number.isFinite(v) && v > 0) return clampHeight(v);
  } catch { /* ignore */ }
  return DEFAULT_HEIGHT;
};

export const BottomBar: React.FC = () => {
  const { state, dispatch } = useApp();
  const [collapsed, setCollapsed] = useState<boolean>(readCollapsed);
  const [height, setHeight] = useState<number>(readHeight);

  // 拖拽期间用 ref 持有当前值（避免闭包读到旧 state），mouseup 时落盘
  const heightRef = useRef<number>(height);
  const dragRef = useRef<{ y0: number; h0: number; moved: boolean } | null>(null);

  const applyHeight = (h: number) => {
    const c = clampHeight(h);
    heightRef.current = c;
    setHeight(c);
  };

  const setCollapsedPersist = (v: boolean) => {
    setCollapsed(v);
    try { localStorage.setItem(LS_COLLAPSED, v ? '1' : '0'); } catch { /* ignore */ }
  };

  // 视口变化时重新 clamp（如拖到 60vh 后缩小窗口）
  useEffect(() => {
    const onResize = () => {
      const c = clampHeight(heightRef.current);
      if (c !== heightRef.current) {
        heightRef.current = c;
        setHeight(c);
      }
    };
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  /** 把手 mousedown：进入拖拽；位移 <3px 的 click 视为「点击把手折叠」 */
  const onDragStart = (e: React.MouseEvent) => {
    if (collapsed) return;
    e.preventDefault();
    dragRef.current = { y0: e.clientY, h0: heightRef.current, moved: false };

    const move = (ev: MouseEvent) => {
      const s = dragRef.current;
      if (!s) return;
      if (Math.abs(ev.clientY - s.y0) > DRAG_THRESHOLD) s.moved = true;
      if (s.moved) applyHeight(s.h0 + (s.y0 - ev.clientY));
    };
    const up = () => {
      const s = dragRef.current;
      window.removeEventListener('mousemove', move);
      window.removeEventListener('mouseup', up);
      if (!s) return;
      dragRef.current = null;
      if (!s.moved) {
        setCollapsedPersist(true);   // 单击把手 = 折叠
        return;
      }
      try { localStorage.setItem(LS_HEIGHT, String(heightRef.current)); } catch { /* ignore */ }
    };
    window.addEventListener('mousemove', move);
    window.addEventListener('mouseup', up);
  };

  return (
    <>
      <div
        className={`bottom-bar${collapsed ? ' collapsed' : ''}`}
        style={{ height: collapsed ? 0 : height }}
        data-testid="bottom-bar"
        data-collapsed={collapsed ? '1' : '0'}
      >
        <div
          className="bottombar-drag"
          onMouseDown={onDragStart}
          title="拖拽调高（120px ~ 视口 60%）；单击折叠"
          role="separator"
          aria-orientation="horizontal"
        />
        <div className="bottombar-body">
          <Tabs
            defaultActiveKey="trades"
            size="small"
            items={[
              {
                key: 'trades', label: '成交流水', children: (
                  <Table
                    rowKey="id" size="small" bordered
                    dataSource={state.trades}
                    pagination={{ pageSize: 8, showSizeChanger: false }}
                    onRow={(r: any) => ({
                      style: { cursor: 'pointer' },
                      onClick: () => dispatch({ type: 'SELECT_STOCK', code: r.code, source: 'trade' }),
                    })}
                    columns={[
                      { title: '编号', dataIndex: 'id', width: 60 },
                      { title: '日期', dataIndex: 'exit_date', width: 100, render: (v: unknown) => v || '—' },
                      { title: '代码', dataIndex: 'code', width: 90,
                        render: (v: string) => (
                          <Button size="small" type="link" onClick={() => dispatch({ type: 'SELECT_STOCK', code: v, source: 'trade' })}>
                            {v}
                          </Button>
                        )},
                      { title: '方向', dataIndex: 'direction', width: 60, render: (v: string) => v === 'long' ? <Tag color="red">多</Tag> : <Tag color="green">空</Tag> },
                      { title: '开仓', dataIndex: 'entry_price', width: 70, render: (v: any) => Number(v || 0).toFixed(2) },
                      { title: '平仓', dataIndex: 'exit_price', width: 70, render: (v: any) => Number(v || 0).toFixed(2) },
                      { title: '盈亏', dataIndex: 'id', render: (_: any, r: any) => {
                        const pnl = (Number(r.exit_price || 0) - Number(r.entry_price || 0)) * Number(r.quantity || 0) - Number(r.cost || 0);
                        return <span style={{ color: pnl >= 0 ? 'var(--color-red)' : 'var(--color-green)' }}>{pnl.toFixed(2)}</span>;
                      }},
                    ]}
                  />
                ),
              },
              { key: 'messages', label: '消息流', children: <MessageStreamInline /> },
              { key: 'status', label: '策略状态', children: <Empty description="暂无策略状态" /> },
            ]}
            tabBarExtraContent={{
              right: (
                <Button
                  size="small"
                  type="text"
                  icon={<DownOutlined />}
                  onClick={() => setCollapsedPersist(true)}
                  data-testid="bottombar-collapse-btn"
                >
                  收起
                </Button>
              ),
            }}
          />
        </div>
      </div>

      {collapsed && (
        <button
          type="button"
          className="bottombar-expand"
          onClick={() => setCollapsedPersist(false)}
          data-testid="bottombar-expand-btn"
          aria-label="展开底部面板"
          title="展开底部面板"
        >
          <UpOutlined />
          <span>底部面板</span>
        </button>
      )}
    </>
  );
};

function MessageStreamInline() {
  const { state, dispatch } = useApp();
  return (
    <div style={{ padding: 'calc(8px * var(--density))' }}>
      {state.messages.length === 0 ? (
        <Empty description="暂无消息源" />
      ) : (
        state.messages.map((m) => (
          <div key={m.id} style={{ padding: 'calc(4px * var(--density)) calc(8px * var(--density))', marginBottom: 'calc(4px * var(--density))', borderLeft: `3px solid ${m.level === 'red' ? 'var(--warn-red)' : m.level === 'orange' ? 'var(--warn-orange)' : m.level === 'yellow' ? 'var(--warn-yellow)' : 'var(--warn-blue)'}` }}>
            <Text type="secondary" style={{ fontSize: 11 }}>{m.title}</Text>
            <Text style={{ fontSize: 12 }}>{m.content}</Text>
          </div>
        ))
      )}
    </div>
  );
}

export default BottomBar;
