/** Proto 公共小件（DS-DEV-086 · UI 全量返工原型一致）
 *
 * 原型 v8 的通用结构单元：sg 指标格矩阵（.sg > .c > .k/.v）、卡内小注（.note）、
 * 空值口径常量 DSH（'—'，J4：缺数据显 —，禁填 0/示意值）。
 * 颜色走项目 token：红涨绿跌（--color-red / --color-green），灰注 --text-muted。
 */
import React from 'react';
import { Tooltip } from 'antd';

/** 空值口径常量：缺失一律 '—'（禁填 0、禁示意值） */
export const DSH = '—';

/** 涨跌着色类（红涨绿跌）；null → 无着色 */
export const chgColor = (v: number | null | undefined): string | undefined =>
  v == null ? undefined : v > 0 ? 'var(--color-red)' : v < 0 ? 'var(--color-green)' : undefined;

/** 百分比格式化（小数 → +X.XX%）；null → '—' */
export const fmtPct = (v: number | null | undefined, digits = 2): string =>
  v == null ? DSH : `${v >= 0 ? '+' : ''}${(v * 100).toFixed(digits)}%`;

export type SgItem = { k: string; v: React.ReactNode; color?: string; reason?: string; reasonCode?: string };

/** 留白原因说明（DS-DEV-304 D1-J）：hover/focus 显原因，data-blank-reason 供断言。
 *  不新增可见元素（仅 hover 浮层）；不传则渲染与原先完全一致。 */
export const BlankReason: React.FC<{ code: string; text: string; children: React.ReactNode }> = ({ code, text, children }) => (
  <Tooltip title={text}>
    <span data-blank-reason={code} tabIndex={0} style={{ cursor: 'help', outline: 'none' }}>{children}</span>
  </Tooltip>
);

/** sg 指标格矩阵（原型 .sg）：k=小标签，v=值（可为节点），color=值着色 */
export const SgGrid: React.FC<{ cols?: number; items: SgItem[] }> = ({ cols = 3, items }) => (
  <div style={{
    display: 'grid', gridTemplateColumns: `repeat(${cols}, 1fr)`,
    gap: 'calc(6px * var(--density))',
  }}>
    {items.map((it, i) => (
      <div key={i} style={{
        background: 'var(--bg-tertiary)', borderRadius: 6,
        padding: 'calc(6px * var(--density)) calc(8px * var(--density))',
      }}>
        <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 2 }}>{it.k}</div>
        <div style={{ fontSize: 14, fontWeight: 600, fontVariantNumeric: 'tabular-nums', color: it.color ?? 'var(--text-primary)' }}>
          {it.reason && it.reasonCode ? <BlankReason code={it.reasonCode} text={it.reason}>{it.v}</BlankReason> : it.v}
        </div>
      </div>
    ))}
  </div>
);

/** 卡内小注（原型 .note / 灰字口径行） */
export const Note: React.FC<{ text: string; style?: React.CSSProperties }> = ({ text, style }) => (
  <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 'calc(6px * var(--density))', ...style }}>
    {text}
  </div>
);

/** 小节灰标（原型卡内分节小标题，如「情绪周期定位」「盘中触发计数」） */
export const SectionLabel: React.FC<{ text: string }> = ({ text }) => (
  <div style={{ fontSize: 11, color: 'var(--text-muted)', margin: 'calc(9px * var(--density)) 0 calc(5px * var(--density))' }}>
    {text}
  </div>
);

/** 涨跌停/晋级类 pill（原型 .tag red/green/amber/gray/blue） */
export const ProtoTag: React.FC<{ tone: 'red' | 'green' | 'amber' | 'blue' | 'gray'; children: React.ReactNode }> = ({ tone, children }) => {
  const map: Record<string, { bg: string; fg: string }> = {
    red: { bg: 'rgba(229,72,77,0.15)', fg: 'var(--color-red)' },
    green: { bg: 'rgba(24,160,88,0.15)', fg: 'var(--color-green)' },
    amber: { bg: 'rgba(240,160,32,0.15)', fg: 'var(--warn-orange, #f0a020)' },
    blue: { bg: 'rgba(47,111,237,0.15)', fg: 'var(--color-blue, #2f6fed)' },
    gray: { bg: 'var(--bg-hover)', fg: 'var(--text-secondary)' },
  };
  const c = map[tone];
  return (
    <span style={{
      display: 'inline-block', padding: '0 calc(6px * var(--density))', borderRadius: 4,
      fontSize: 11, lineHeight: '18px', background: c.bg, color: c.fg, whiteSpace: 'nowrap',
    }}>
      {children}
    </span>
  );
};

/** 顶栏式 pill（原型 .pill：圆点 + 文字） */
export const ProtoPill: React.FC<{ dot?: boolean; children: React.ReactNode }> = ({ dot, children }) => (
  <span style={{
    display: 'inline-flex', alignItems: 'center', gap: 6,
    border: '1px solid var(--border-light)', borderRadius: 999,
    padding: 'calc(2px * var(--density)) calc(10px * var(--density))',
    fontSize: 12, color: 'var(--text-secondary)', background: 'var(--bg-secondary)',
  }}>
    {dot ? <span style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--color-green)', display: 'inline-block' }} /> : null}
    {children}
  </span>
);

/** 筛选 chip（原型 .chip：可点击胶囊） */
export const ProtoChip: React.FC<{ active?: boolean; onClick?: () => void; children: React.ReactNode }> = ({ active, onClick, children }) => (
  <span
    onClick={onClick}
    style={{
      display: 'inline-block', padding: 'calc(2px * var(--density)) calc(10px * var(--density))',
      borderRadius: 999, fontSize: 12, cursor: onClick ? 'pointer' : 'default',
      border: `1px solid ${active ? 'var(--color-red)' : 'var(--border-light)'}`,
      color: active ? 'var(--color-red)' : 'var(--text-secondary)',
      background: active ? 'rgba(229,72,77,0.08)' : 'transparent',
      userSelect: 'none',
    }}
  >
    {children}
  </span>
);
