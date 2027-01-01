/** 大盘看板（dash：mkt/ladder/sec）——DS-DEV-086 UI 全量返工：完全按 v8 原型结构实现
 *
 * 唯一基准：ui-prototype/advisor-20261206/fusiontrader-prototype-v8-advisor.html
 * - mkt：指数条 idxbar + KPI 行 kpirow + grid(1.35fr/1fr)：涨跌分布/广度 + 情绪雷达（radar 按 DS-AR-070 不接）
 * - ladder：趋势强度/涨跌停细节 + 连板天梯/晋级率与断层 + 涨停池(6列)/炸板池(5列)
 * - sec：板块热力(treemap)/板块资金流TOP + 概念热度榜(4列)/行业轮动象限(quad)/板块5日动量(4列) + 自选盯盘(7列)/今日信号
 * 口径：缺数据一律「—」（DSH），禁 0/示意值；情绪雷达图不接（DS-AR-070 架构裁定）。
 */
import React, { useEffect, useState } from 'react';
import { Card, Table, Empty, Tag, Space, Typography, Drawer } from 'antd';
import { api } from '../api';
import { UNVERIFIED } from '../copy';
import { useApp } from '../context/AppContext';
import { LazyChart, tokenColor } from './common/LazyChart';
import { TradingChart } from './TradingChart';
import { DSH, SgGrid, Note, SectionLabel, ProtoTag, chgColor, fmtPct } from './common/Proto';
import { StrongPoolSection, NewStocksSection, SectorFlowSection } from './views/sec-three';
import { UI_CONFIG } from '../ui-config';

const { Text } = Typography;

const INDEX_NAMES: Record<string, string> = {
  '000001.SH': '上证指数',
  '399001.SZ': '深证成指',
  '899050.BJ': '北证50',
  '000300.SH': '沪深300',
  '000905.SH': '中证500',
  '000852.SH': '中证1000',
  'csi932000': '中证2000',
};

// 涨跌分布 8 档（原型 BUCKETS 标签，顺序一致）
const DIST_LABELS = ['<-5%', '-5~-3%', '-3~-1%', '-1~0%', '0~1%', '1~3%', '3~5%', '>5%'];

/** 数值单元格：仅接受有限数值；null/undefined/空串/非数 → null（显 —，禁填 0/示意值） */
const numVal = (v: unknown): number | null => {
  if (typeof v === 'number') return Number.isFinite(v) ? v : null;
  if (typeof v === 'string' && v.trim() !== '') {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }
  return null;
};

/** /api/sector/quad item → 横=5日涨幅(%)；后端 `x_pct`/`x`=percent，`ret_5d`=fraction */
const quadX = (s: any): number | null =>
  numVal(s?.x_pct) ?? numVal(s?.x) ?? (numVal(s?.ret_5d) == null ? null : numVal(s?.ret_5d)! * 100);

/** /api/sector/quad item → 纵=资金流（亿）；后端 `fund_flow_yi`/`y`=CNY_100m，`fund_flow`=CNY */
const quadY = (s: any): number | null =>
  numVal(s?.fund_flow_yi) ?? numVal(s?.y) ?? (numVal(s?.fund_flow) == null ? null : numVal(s?.fund_flow)! / 1e8);

const quadName = (s: any): string => String(s?.industry ?? s?.name ?? '').trim();

/** 行业 5 日涨幅：优先后端 `ret_5d`（fraction）；仅在其缺失时从 x_pct/x percent 还原 */
const quadRet5d = (s: any): number | null =>
  numVal(s?.ret_5d) ?? (numVal(s?.x_pct ?? s?.x) == null ? null : numVal(s?.x_pct ?? s?.x)! / 100);

/** DS-DEV-307（DS-DEV-297 补件）：文本列排序——按字段顺序取首个非空字符串比较，缺失排最后 */
const txtSort = (keys: string[]) => (a: any, b: any) => {
  const pick = (r: any) => {
    for (const k of keys) { const v = String(r?.[k] ?? '').trim(); if (v) return v; }
    return '';
  };
  const av = pick(a); const bv = pick(b);
  if (!av && !bv) return 0;
  if (!av) return 1;
  if (!bv) return -1;
  return av.localeCompare(bv, 'zh-CN');
};

// DS-DEV-289：数据新鲜度仪表盘已迁至 DataView.tsx（数据全景 → 质检与新鲜度），
// 依派单 §一/§二（数据集新鲜度矩阵所在页面）唯一落点；DashboardView 不再重复实现。

export const DashboardView: React.FC = () => {
  const { state, dispatch } = useApp();
  const sub = state.activeSub;

  // DS-DEV-309：页签定位——anchor_target 由后端注册表声明；目标区块滚入视口并短暂高亮
  // （outline 不参与布局，无尺寸抖动；1.2s 后恢复，无常驻样式残留）
  useEffect(() => {
    if (sub !== 'sec' || !state.anchorTarget) return;
    const el = document.querySelector(`[data-anchor="${state.anchorTarget}"]`) as HTMLElement | null;
    if (!el) return;
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    const prevOutline = el.style.outline;
    const prevOffset = el.style.outlineOffset;
    el.style.outline = '2px solid #faad14';
    el.style.outlineOffset = '2px';
    const t = window.setTimeout(() => {
      el.style.outline = prevOutline;
      el.style.outlineOffset = prevOffset;
    }, 1200);
    return () => { window.clearTimeout(t); el.style.outline = prevOutline; el.style.outlineOffset = prevOffset; };
  }, [sub, state.anchorTarget, state.anchorSeq]);

  // DS-DEV-087：行点击/图上点击 → 明细弹窗；个股行 → 复用全局 StockDetailDrawer（AppContext）
  const [detail, setDetail] = useState<null | { kind: 'index' | 'dist' | 'ladder' | 'sector' | 'kpi' | 'quad'; title: string; row?: any; rows?: any[] }>(null);
  // DS-DEV-293：KPI/分布下钻（服务端分页；空集合可降级均匀抽样）
  const [kpi, setKpi] = useState<any>(null);
  const [kpiLoading, setKpiLoading] = useState(false);
  const [kpiParams, setKpiParams] = useState<{ group?: string; label?: string; sample?: number; offset?: number }>({});
  // DS-DEV-292：指数/板块 K 线（本地只读；板块未采集 → 显式模板）
  const [indexK, setIndexK] = useState<any>(null);
  const [indexKLoading, setIndexKLoading] = useState(false);
  const [indexKRow, setIndexKRow] = useState<any>(null);
  // DS-DEV-289：数据新鲜度仪表盘迁出本视图 → DataView.tsx（数据全景·质检与新鲜度）
  const [sectorK, setSectorK] = useState<any>(null);
  const [sectorKLoading, setSectorKLoading] = useState(false);
  const openStock = (code?: string | null) => {
    if (code) dispatch({ type: 'SELECT_STOCK', code, source: 'table' });
  };
  const loadKpi = async (params: { group?: string; label?: string; sample?: number; offset?: number }, title?: string) => {
    const p = { limit: 20, offset: 0, ...params };
    setKpiParams(p);
    if (title) setDetail({ kind: 'kpi', title, row: p });
    setKpiLoading(true);
    try { setKpi(await api.marketStocks(p)); }
    catch { setKpi(null); }
    finally { setKpiLoading(false); }
  };
  const openKpi = (params: { group?: string; label?: string }, title: string) => { void loadKpi(params, title); };
  const openIndex = async (idx: any) => {
    setDetail({ kind: 'index', title: `${INDEX_NAMES[idx.index_code] ?? idx.index_code} · 指数详情`, row: idx });
    setIndexK(null); setIndexKRow(null); setIndexKLoading(true);
    try { const r = await api.indexKline(idx.index_code); setIndexK(r); }
    catch { setIndexK(null); }
    finally { setIndexKLoading(false); }
  };
  const openSector = async (p: { code?: string; name?: string }) => {
    setDetail({ kind: 'sector', title: `板块详情 · ${p.name ?? p.code ?? DSH}`, row: p });
    setSectorK(null); setSectorKLoading(true);
    try { const r = await api.sectorKline(p); setSectorK(r); }
    catch { setSectorK(null); }
    finally { setSectorKLoading(false); }
  };

  const [breadth, setBreadth] = useState<any>(null);
  const [indices, setIndices] = useState<any>(null);
  const [judgement, setJudgement] = useState<any>(null);
  const [dist, setDist] = useState<any>(null);
  const [limitUpData, setLimitUpData] = useState<any>(null);
  const [zhabanData, setZhabanData] = useState<any>(null);
  const [sectorHeat, setSectorHeat] = useState<any>(null);
  const [quadData, setQuadData] = useState<any>(null);  // D1-A：/api/sector/quad 31 行业真数据（只读）
  // DS-DEV-310：板块资金流 TOP（复用 /api/v2/sectorflow，与同页「板块资金流」视图同源）
  const [sectorFlowTop, setSectorFlowTop] = useState<any>(null);
  const [signals, setSignals] = useState<any>(null);
  const [namesMap, setNamesMap] = useState<Record<string, { name: string | null; industry: string | null }>>({});

  const loadNames = (codes: string[]) => {
    const uniq = [...new Set(codes.filter(Boolean))];
    if (uniq.length === 0) return;
    api.names(uniq).then((r) => setNamesMap((prev) => ({ ...prev, ...r.items }))).catch(() => {});
  };

  useEffect(() => {
    api.marketIndices().then(setIndices).catch(() => {});
    api.marketJudgement().then(setJudgement).catch(() => {});
    api.marketBreadth().then(setBreadth).catch(() => {});
    api.marketDist().then(setDist).catch(() => setDist(null));
    api.limitUp().then((r) => { setLimitUpData(r); loadNames((r.items ?? []).map((x: any) => x.code)); }).catch(() => {});
    api.zhaban().then((r) => { setZhabanData(r); loadNames((r.items ?? []).map((x: any) => x.code)); }).catch(() => {});
    api.sectorHeat().then(setSectorHeat).catch(() => setSectorHeat(null));
    api.sectorQuad().then(setQuadData).catch(() => setQuadData(null));
    // DS-DEV-310：板块资金流 TOP 卡取数（limit=6，与 SectorFlowSection 同端点同口径）
    api.sectorFlow(6).then(setSectorFlowTop).catch(() => setSectorFlowTop(null));
    api.signals().then((r) => {
      setSignals(r);
      // 今日信号代码名称映射（单次请求内合并，避免重复拉取延迟首屏可点）
      loadNames((r.items ?? []).map((x: any) => x.code));
    }).catch(() => { setSignals(null); });
  }, []);

  const nm = (code: string) => namesMap[code]?.name ?? DSH;
  const ind = (code: string) => namesMap[code]?.industry ?? DSH;

  // ============ mkt：指数条 + KPI 行 + 涨跌分布/广度 + 情绪雷达 ============
  const renderMkt = () => {
    const idxList: any[] = indices?.indices ? Object.values(indices.indices) : [];
    const distBuckets: { label: string; count: number | null }[] = dist?.buckets?.length
      ? dist.buckets.map((b: any) => ({ label: b.label, count: b.count }))
      : DIST_LABELS.map((l) => ({ label: l, count: null }));
    const maxB = Math.max(1, ...distBuckets.map((b) => b.count ?? 0));
    const dTotal = (breadth?.up ?? 0) + (breadth?.flat ?? 0) + (breadth?.down ?? 0);

    return (
      <>
        {/* 指数条 idxbar（原型 4 列网格；7 实源指数全列，换手/成交额无源不显） */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
          {idxList.length > 0 ? idxList.map((idx: any) => {
            const chg = idx.open > 0 ? (idx.close - idx.open) / idx.open : null;
            return (
              <div key={idx.index_code} onClick={() => void openIndex(idx)} style={{
                background: 'var(--bg-secondary)', border: '1px solid var(--border-light)',
                borderLeft: `3px solid ${chg != null && chg >= 0 ? 'var(--color-red)' : 'var(--color-green)'}`,
                borderRadius: 6, padding: 'calc(8px * var(--density)) calc(10px * var(--density))',
                display: 'flex', justifyContent: 'space-between', alignItems: 'center', cursor: 'pointer',
              }}>
                <div>
                  <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{INDEX_NAMES[idx.index_code] ?? idx.index_code}</div>
                  <div style={{ fontSize: 16, fontWeight: 700, fontVariantNumeric: 'tabular-nums' }}>
                    {idx.close?.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) ?? DSH}
                  </div>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <div style={{ fontSize: 12, fontWeight: 600, color: chgColor(chg) }}>{fmtPct(chg)}</div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>as_of {idx.as_of ?? DSH}</div>
                </div>
              </div>
            );
          }) : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="指数数据源未就绪（禁 mock）" />}
        </div>

        {/* KPI 行 kpirow（6 格：涨/跌/平/涨停/跌停/成交额——breadth 实值，派生表停更如实「—」） */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
          {([
            { k: '上涨家数', v: breadth?.up, c: 'var(--color-red)', g: 'up' },
            { k: '下跌家数', v: breadth?.down, c: 'var(--color-green)', g: 'down' },
            { k: '平盘家数', v: breadth?.flat, c: undefined, g: 'flat' },
            { k: '涨停', v: breadth?.limit_up, c: 'var(--color-red)', g: 'limit_up' },
            { k: '跌停', v: breadth?.limit_down, c: 'var(--color-green)', g: 'limit_down' },
            { k: '成交额', v: breadth?.amount != null ? `${(breadth.amount / 1e8).toFixed(0)} 亿` : null, c: undefined, g: 'amount' },
          ] as { k: string; v: number | null | undefined; c?: string; g: string }[]).map((it) => (
            <div key={it.k} className="ft-clickable" title={`下钻：${it.k} 组合/个股明细`} onClick={() => openKpi({ group: it.g }, `${it.k} · 组合与个股下钻`)} style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-light)', borderRadius: 6, padding: 'calc(8px * var(--density)) calc(10px * var(--density))' }}>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{it.k}</div>
              <div style={{ fontSize: 18, fontWeight: 700, fontVariantNumeric: 'tabular-nums', color: it.c ?? 'var(--text-primary)' }}>
                {it.v == null ? DSH : it.v}
              </div>
              {it.v == null && breadth?.stale_since ? (
                <div style={{ fontSize: 10, color: 'var(--warn-orange, #f0a020)' }}>未更新至 {breadth.stale_since}</div>
              ) : null}
            </div>
          ))}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.35fr) minmax(0,1fr)', gap: 'calc(8px * var(--density))' }}>
          {/* 涨跌分布 / 广度（原型卡①：8 档柱 + 跌/平/涨分隔条 + 平均涨跌/中位数涨 sg） */}
          <Card size="small" title="涨跌分布 / 广度" extra={
            <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
              {dist?.count != null ? `${dist.count.toLocaleString()} 只 · as_of ${dist.asof ?? DSH}` : '分布数据未就绪'}
            </span>
          }>
            {/* 8 档分布柱（无源档位如实「—」，禁填 0） */}
            <div style={{ display: 'flex', alignItems: 'flex-end', gap: 'calc(6px * var(--density))', height: 110, padding: '0 calc(4px * var(--density))' }}>
              {distBuckets.map((b) => {
                const isDown = b.label.includes('-') && !b.label.startsWith('0~');
                const h = b.count == null ? 0 : Math.max(2, (b.count / maxB) * 82);
                const spanWeight = ({ '<-5%': 2.2, '-5~-3%': 2, '-3~-1%': 2, '-1~0%': 1, '0~1%': 1, '1~3%': 2, '3~5%': 2, '>5%': 2.2 } as Record<string, number>)[b.label] ?? 1;
                return (
                  <div key={b.label} title={`点击下钻：${b.label} 区间个股`} onClick={() => openKpi({ label: b.label }, `涨跌分布 · ${b.label} · 区间个股`)} style={{ flexGrow: spanWeight, flexBasis: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'flex-end', height: '100%', cursor: 'pointer' }}>
                    <div style={{ fontSize: 10, color: 'var(--text-secondary)', marginBottom: 2 }}>{b.count == null ? DSH : b.count}</div>
                    <div style={{
                      width: '70%', height: b.count == null ? 2 : h,
                      background: b.count == null ? 'var(--bg-hover)' : isDown ? 'var(--color-green)' : 'var(--color-red)',
                      opacity: b.count == null ? 0.5 : 0.55 + 0.45 * (b.count / maxB), borderRadius: '2px 2px 0 0',
                    }} />
                    <div style={{ fontSize: 10, color: 'var(--text-muted)', marginTop: 2, whiteSpace: 'nowrap' }}>{b.label}</div>
                  </div>
                );
              })}
            </div>
            {/* 跌/平/涨 分隔条（market_snapshot 收盘口径实值） */}
            <div style={{ display: 'flex', height: 6, borderRadius: 3, overflow: 'hidden', margin: 'calc(8px * var(--density)) 0 calc(4px * var(--density))', background: 'var(--bg-hover)' }}>
              {dTotal > 0 && breadth ? (
                <>
                  <div style={{ width: `${((breadth.down ?? 0) / dTotal) * 100}%`, background: 'var(--color-green)' }} />
                  <div style={{ width: `${((breadth.flat ?? 0) / dTotal) * 100}%`, background: 'var(--text-muted)' }} />
                  <div style={{ width: `${((breadth.up ?? 0) / dTotal) * 100}%`, background: 'var(--color-red)' }} />
                </>
              ) : null}
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11 }}>
              <span style={{ color: 'var(--color-green)' }}>跌 {breadth?.down ?? DSH}</span>
              <span style={{ color: 'var(--text-muted)' }}>平 {breadth?.flat ?? DSH}</span>
              <span style={{ color: 'var(--color-red)' }}>涨 {breadth?.up ?? DSH}</span>
            </div>
            <div style={{ marginTop: 'calc(7px * var(--density))' }}>
              <SgGrid cols={2} items={[
                { k: '平均涨跌', v: fmtPct(dist?.avg_chg ?? null), color: chgColor(dist?.avg_chg) },
                { k: '中位数涨', v: fmtPct(dist?.median_up ?? null), color: chgColor(dist?.median_up) },
              ]} />
            </div>
            <Note text="分布=最新两交易日 stock_daily 收盘价实算（prev 缺失如实剔除）；平均涨跌/中位数涨同口径；无源档位显 —，禁填 0" />
          </Card>

          {/* 情绪雷达（radar 图按 DS-AR-070 架构裁定不接；卡片结构与评分位保留，研判实值如实） */}
          <Card size="small" title="情绪雷达" extra={
            <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>评分 {DSH} · 雷达图按架构裁定不接</span>
          }>
            <div style={{ minHeight: 180, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
              <SgGrid cols={2} items={[
                { k: '情绪周期阶段', v: judgement?.stage ?? DSH },
                { k: '评分', v: DSH, reason: '评分：雷达图与多维评分无数据资产支撑，经架构裁定 DS-AR-070 剔除，不放开。', reasonCode: 'ruling:DS-AR-070' },
              ]} />
              {judgement?.basis ? <Note text={`研判依据：${judgement.basis}`} /> : <Note text="研判未生成（如实空态，禁 mock）" />}
            </div>
          </Card>
        </div>
      </>
    );
  };

  // ============ ladder：趋势强度/涨跌停细节 + 连板天梯/晋级率断层 + 涨停池/炸板池 ============
  const renderLadder = () => {
    // 连板天梯：limit-up 实池按 lianban 分组（原型 LADDER 结构：档/家数/名单 chips；普通计算——render 函数内禁用 hooks）
    const items: any[] = limitUpData?.items ?? [];
    const byLv = new Map<number, string[]>();
    for (const it of items) {
      const lv = it.lianban ?? 1;
      if (!byLv.has(lv)) byLv.set(lv, []);
      byLv.get(lv)!.push(it.code);
    }
    const ladderGroups = [...byLv.entries()].sort((a, b) => b[0] - a[0]).map(([lv, codes]) => ({
      lv, count: codes.length, codes: codes.slice(0, 8),
    }));

    return (
      <>
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.1fr) minmax(0,1.1fr)', gap: 'calc(8px * var(--density))' }}>
          {/* 趋势强度（市场环境；情绪周期定位=cycle 2 格） */}
          <Card size="small" title="趋势强度" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>市场环境</span>}>
            <SgGrid cols={4} items={[
              { k: '上涨', v: breadth?.up ?? DSH, color: 'var(--color-red)' },
              { k: '平盘', v: breadth?.flat ?? DSH },
              { k: '下跌', v: breadth?.down ?? DSH, color: 'var(--color-green)' },
              { k: '广度(涨-跌)', v: breadth?.up != null && breadth?.down != null ? breadth.up - breadth.down : DSH },
            ]} />
            <SectionLabel text="情绪周期定位" />
            <SgGrid cols={2} items={[
              { k: '阶段', v: judgement?.stage ?? DSH },
              { k: '评分', v: DSH, reason: '评分：雷达图与多维评分无数据资产支撑，经架构裁定 DS-AR-070 剔除，不放开。', reasonCode: 'ruling:DS-AR-070' },
            ]} />
          </Card>

          {/* 涨跌停细节（底表口径；盘中触发计数无源如实 —） */}
          <Card size="small" title="涨跌停细节" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>梯队明细见本页下方</span>}>
            <SgGrid cols={3} items={[
              { k: '涨停', v: breadth?.limit_up ?? DSH, color: 'var(--color-red)' },
              {
                k: '跌停', v: breadth?.limit_down ?? DSH, color: 'var(--color-green)',
                // E4 接口驱动：仅值为空且接口报该字段成因时出现说明
                ...(breadth?.limit_down == null && breadth?.errors?.some((e: { field: string; reason: string }) => e.field === 'limit_down')
                  ? { reason: '跌停：跌停家数数据源未接入（接口报 missing_table），非 0。', reasonCode: 'source_missing:limit_down' }
                  : {}),
              },
              {
                k: '最高连板', v: breadth?.max_board ?? DSH,
                ...(breadth?.max_board == null && breadth?.pending?.includes('max_board')
                  ? { reason: '最高连板：后端接口暂未计算（列入 pending），非 0。', reasonCode: 'backend_pending:max_board' }
                  : {}),
              },
            ]} />
            <SectionLabel text="盘中触发计数（告警规则在「实盘 · 交易与监控」管理）" />
            <SgGrid cols={3} items={[
              { k: '炸板', v: breadth?.zhaaban ?? DSH },
              { k: '炸板率', v: breadth?.bomb_rate != null ? `${(breadth.bomb_rate * 100).toFixed(1)}%` : DSH },
              {
                k: '昨日涨停表现', v: breadth?.prev_limit_perf ?? DSH,
                ...(breadth?.prev_limit_perf == null && breadth?.pending?.includes('prev_limit_perf')
                  ? { reason: '昨日涨停表现：后端接口暂未计算（列入 pending），非 0。', reasonCode: 'backend_pending:prev_limit_perf' }
                  : {}),
              },
            ]} />
            {breadth?.stale_since ? <Note text={`派生表未更新至 ${breadth.stale_since}（如实标注，禁旧值冒充）`} /> : null}
          </Card>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) minmax(0,1.3fr)', gap: 'calc(8px * var(--density))', margin: 'calc(8px * var(--density)) 0' }}>
          {/* 连板天梯（涨停池实数据按连板数分组） */}
          <Card size="small" title="连板天梯" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{limitUpData?.trade_date ? `as_of ${limitUpData.trade_date}` : DSH}</span>}>
            {ladderGroups.length > 0 ? ladderGroups.map((g) => (
              <div key={g.lv} onClick={() => setDetail({
                kind: 'ladder', title: `涨停梯队 · ${g.lv >= 2 ? `${g.lv}板` : '首板'} · ${g.count} 只`,
                rows: items.filter((it: any) => (it.lianban ?? 1) === g.lv),
              })} style={{ display: 'flex', alignItems: 'center', gap: 'calc(8px * var(--density))', padding: 'calc(5px * var(--density)) 0', borderBottom: '1px solid var(--border-light)', cursor: 'pointer' }}>
                <span style={{ width: 38, fontWeight: 700, color: 'var(--color-red)', fontSize: 13 }}>{g.lv >= 2 ? `${g.lv}板` : '首板'}</span>
                <span style={{ width: 24, color: 'var(--text-secondary)', fontSize: 11 }}>{g.count}</span>
                <span style={{ display: 'flex', gap: 4, flexWrap: 'wrap', flex: 1 }}>
                  {g.codes.map((c) => (
                    <span
                      key={c}
                      className="ft-clickable"
                      title={`查看个股详情：${c}`}
                      onClick={(e) => { e.stopPropagation(); openStock(c); }}
                    >
                      <ProtoTag tone="gray">{nm(c)} {c.split('.')[1] ?? c}</ProtoTag>
                    </span>
                  ))}
                  {g.count > g.codes.length ? <ProtoTag tone="gray">+{g.count - g.codes.length}</ProtoTag> : null}
                </span>
              </div>
            )) : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="涨停池无数据（如实空态）" />}
          </Card>

          {/* 晋级率与断层（晋级率无源如实 —；连板高度历史 svg 无源占位） */}
          <Card size="small" title="晋级率与断层" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>1→2板为情绪核心指标</span>}>
            <SgGrid cols={3} items={[
              { k: '1→2板晋级率', v: DSH },
              { k: '2→3板晋级率', v: DSH },
              {
                k: '最高板', v: breadth?.max_board ?? DSH,
                ...(breadth?.max_board == null && breadth?.pending?.includes('max_board')
                  ? { reason: '最高连板：后端接口暂未计算（列入 pending），非 0。', reasonCode: 'backend_pending:max_board' }
                  : {}),
              },
            ]} />
            <SectionLabel text="连板高度历史（近 40 交易日 · 空间板走势）" />
            <div style={{ height: 86, display: 'flex', alignItems: 'center', justifyContent: 'center', border: '1px dashed var(--border-light)', borderRadius: 6 }}>
              <Text type="secondary" style={{ fontSize: 11 }}>连板高度历史序列无数据源——如实空态（禁 mock）</Text>
            </div>
          </Card>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) minmax(0,1fr)', gap: 'calc(8px * var(--density))' }}>
          {/* 涨停池 6 列（原型列序：代码/名称 · 连板 · 封单 · 炸板次数 · 首次封板 · 所属行业） */}
          <Card size="small" title="涨停池" extra={
            <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
              {limitUpData ? `${limitUpData.trade_date ?? DSH} · ${limitUpData.count ?? 0} 只` : DSH}
            </span>
          }>
            <Table
              rowKey="code" size="small" bordered pagination={{ pageSize: 8, showSizeChanger: false }}
              scroll={{ x: 'max-content', y: 220 }}
              dataSource={limitUpData?.items ?? []}
              onRow={(r: any) => ({ onClick: () => openStock(r.code), style: { cursor: 'pointer' } })}
              columns={[
                { title: '代码/名称', key: 'cn', width: 140, render: (_: any, r: any) => <span>{nm(r.code)} <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{r.code}</span></span> },
                { title: '连板', dataIndex: 'lianban', width: 56, render: (v: number | null) => v ?? DSH },
                { title: '封单', key: 'seal', width: 70, render: () => DSH },
                { title: '炸板次数', key: 'zb', width: 76, render: () => DSH },
                { title: '首次封板', key: 'first', width: 76, render: () => DSH },
                { title: '所属行业', key: 'ind', width: 110, render: (_: any, r: any) => ind(r.code) },
              ]}
            />
            <Note text="封单/炸板次数/首次封板库内无字段（stock_limit_up 实际列如实）——显 —，禁填 0；名称/行业=stock_meta+stock_industry 实值" />
          </Card>

          {/* 炸板池 / 昨涨停今表现 5 列（代码/名称 · 板型 · 尾盘状态 · 今日表现 · 隔日溢价） */}
          <Card size="small" title="炸板池 / 昨涨停今表现" extra={
            <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
              {zhabanData ? `${zhabanData.trade_date ?? DSH} · ${zhabanData.count ?? 0} 只` : DSH}
            </span>
          }>
            <Table
              rowKey="code" size="small" bordered pagination={{ pageSize: 8, showSizeChanger: false }}
              scroll={{ x: 'max-content', y: 220 }}
              dataSource={zhabanData?.items ?? []}
              onRow={(r: any) => ({ onClick: () => openStock(r.code), style: { cursor: 'pointer' } })}
              columns={[
                { title: '代码/名称', key: 'cn', width: 140, render: (_: any, r: any) => <span>{nm(r.code)} <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{r.code}</span></span> },
                { title: '板型', dataIndex: 'board', width: 70, render: (v: string | null) => v ?? DSH },
                { title: '尾盘状态', key: 'tail', width: 76, render: () => DSH },
                { title: '今日表现', dataIndex: 'pct_chg', width: 84, render: (v: number | null) => <span style={{ color: chgColor(v) }}>{fmtPct(v)}</span> },
                { title: '隔日溢价', key: 'prem', width: 76, render: () => DSH },
              ]}
            />
            <Note text="尾盘状态/隔日溢价库内无字段（stock_zhaaban 实际列如实）——显 —；今日表现=收盘涨幅实值" />
          </Card>
        </div>
      </>
    );
  };

  // ============ sec：板块热力/资金流 + 概念热度/轮动象限/5日动量 + 自选盯盘/今日信号 ============
  const renderSec = () => {
    const watchRows = state.watchlist ?? [];
    const sigItems: any[] = signals?.items ?? [];
    // D1-A：/api/sector/quad 31 行业真数据（只读；缺数据显 —，禁 mock）
    const quadItems: any[] = Array.isArray(quadData?.items) ? quadData.items : [];
    const quadPoints = quadItems
      .map((s: any) => {
        const x = quadX(s); const y = quadY(s); const name = quadName(s);
        if (x == null || y == null || !name) return null;
        return { name, value: [x, y] as [number, number], raw: s };
      })
      .filter((p): p is { name: string; value: [number, number]; raw: any } => p != null);
    return (
      <>
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.6fr) minmax(0,1fr)', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
          {/* 板块热力（treemap 实例：面积=行业流通市值实聚合；涨跌色无板块点位源→中性色如实） */}
          <Card size="small" title="板块热力" extra={
            <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>行业 · 面积=流通市值 · as_of {sectorHeat?.asof ?? DSH}</span>
          }>
            <LazyChart
              dataKey="dash:sec:treemap"
              height={280}
              emptyText="板块热力无数据（daily_market_cap 未就绪）——如实空态，禁 mock"
              onChartReady={(chart) => {
                chart.off('click');
                chart.on('click', (p: any) => { if (p?.name) void openSector({ name: String(p.name) }); });
              }}
              buildOption={() => {
                const items: any[] = sectorHeat?.items ?? [];
                if (items.length === 0) return null;
                return {
                  backgroundColor: 'transparent',
                  tooltip: { formatter: (p: any) => `${p.name}：${(p.value / 1e8).toFixed(0)} 亿` },
                  series: [{
                    type: 'treemap', roam: false, nodeClick: false, width: '100%', height: '100%',
                    label: { show: true, fontSize: 10, color: tokenColor('--text-primary', '#E8EAED') },
                    breadcrumb: { show: false },
                    itemStyle: { borderColor: tokenColor('--bg-secondary', '#151a21'), gapWidth: 1 },
                    data: items.slice(0, 40).map((s) => ({
                      name: s.industry, value: s.total_mv,
                      itemStyle: { color: tokenColor('--color-blue-soft', '#2f6fed33') },
                    })),
                  }],
                };
              }}
            />
            <Note text="面积=daily_market_cap×stock_industry 实聚合（申万一级）；板块涨跌点位库内无——单色如实，禁造涨跌色" />
          </Card>

          {/* 板块资金流 TOP（DS-DEV-310：/api/v2/sectorflow limit=6，申万一级行业主力净流入降序；与同页「板块资金流」视图同源） */}
          <Card size="small" title="板块资金流 TOP" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>asof {sectorFlowTop?.asof ?? DSH} · 主力净流入 · 亿</span>}>
            <div style={{ minHeight: 200 }}>
              {(sectorFlowTop?.items ?? []).length > 0 ? (
                (sectorFlowTop.items as any[]).map((it: any, i: number) => {
                  const yi = it?.ni_yi ?? it?.net_inflow_yi ?? null;
                  return (
                    <div key={`${it?.industry ?? i}`} style={{ display: 'flex', justifyContent: 'space-between', padding: 'calc(7px * var(--density)) calc(4px * var(--density))', borderBottom: '1px solid var(--border-light)', fontSize: 12 }}>
                      <span style={{ color: 'var(--text-secondary)' }}>{it?.industry ?? DSH}</span>
                      <span style={{ color: chgColor(it?.net_inflow ?? yi), fontVariantNumeric: 'tabular-nums' }}>
                        {yi == null ? DSH : `${Number(yi) >= 0 ? '+' : ''}${Number(yi).toFixed(2)}`}
                      </span>
                    </div>
                  );
                })
              ) : (
                <Note text="板块资金流接口无数据——如实空态（禁 mock）；不填 0" />
              )}
              <Note text={`按申万一级行业聚合个股主力净流入 · ${sectorFlowTop?.source ?? DSH} · ${sectorFlowTop?.vs ?? sectorFlowTop?.verification_status ?? DSH}`} />
            </div>
          </Card>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) minmax(0,1fr) minmax(0,1fr)', gap: 'calc(8px * var(--density))' }}>
          {/* 概念热度榜 4 列（概念强度无源如实空表） */}
          <Card size="small" title="概念热度榜" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>按 3 日强度</span>}>
            <Table
              rowKey={(r: any) => r.k} size="small" bordered pagination={false}
              dataSource={[]}
              locale={{ emptyText: '概念 3 日强度无数据源——如实空态（禁 mock）' }}
              columns={[
                { title: '概念', dataIndex: 'a', render: () => DSH },
                { title: '3日强度', dataIndex: 'b', render: () => DSH },
                { title: '涨停数', dataIndex: 'c', render: () => DSH },
                { title: '领涨', dataIndex: 'd', render: () => DSH },
              ]}
            />
          </Card>

          {/* 行业轮动象限（D1-A：/api/sector/quad 31 行业；横=5日涨幅 纵=资金流；点击点位看明细） */}
          <Card size="small" title="行业轮动象限" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>横=5日涨幅 纵=资金流 · {quadPoints.length} 行业</span>}>
            <LazyChart
              dataKey="dash:sec:quad"
              height={230}
              emptyText="暂无行业轮动象限真实数据——如实空态，禁 mock"
              buildOption={() => {
                if (quadPoints.length === 0) return null;
                return {
                  backgroundColor: 'transparent',
                  grid: { left: 44, right: 16, top: 14, bottom: 28 },
                  tooltip: {
                    formatter: (p: any) => {
                      const name = p?.name ?? p?.data?.name ?? '';
                      const v = p?.value ?? p?.data?.value ?? [];
                      const x = numVal(v[0]); const y = numVal(v[1]);
                      return `${name}<br/>5日 ${x == null ? DSH : `${x >= 0 ? '+' : ''}${x.toFixed(1)}%`} · 资金 ${y == null ? DSH : `${y >= 0 ? '+' : ''}${y.toFixed(1)}亿`}`;
                    },
                  },
                  xAxis: {
                    name: '5日%', type: 'value',
                    nameTextStyle: { color: tokenColor('--text-muted', '#7e8da3') },
                    axisLabel: { color: tokenColor('--text-muted', '#7e8da3'), fontSize: 11 },
                    splitLine: { show: false },
                    axisLine: { lineStyle: { color: tokenColor('--border-light', '#263450') } },
                  },
                  yAxis: {
                    name: '资金流', type: 'value',
                    nameTextStyle: { color: tokenColor('--text-muted', '#7e8da3') },
                    axisLabel: { color: tokenColor('--text-muted', '#7e8da3'), fontSize: 11 },
                    splitLine: { show: false },
                    axisLine: { lineStyle: { color: tokenColor('--border-light', '#263450') } },
                  },
                  series: [{
                    type: 'scatter', symbolSize: 8, data: quadPoints,
                    itemStyle: {
                      color: (p: any) => {
                        const v = p?.value ?? p?.data?.value ?? [];
                        const x = numVal(v[0]);
                        return x == null ? tokenColor('--text-muted', '#7e8da3') : x > 0 ? tokenColor('--color-red', '#f5222d') : x < 0 ? tokenColor('--color-green', '#52c41a') : tokenColor('--text-muted', '#7e8da3');
                      },
                    },
                  }],
                };
              }}
              onChartReady={(chart) => {
                chart.off('click');
                chart.on('click', (p: any) => {
                  const raw = p?.data?.raw ?? p?.data ?? {};
                  const name = quadName(raw) || String(p?.name ?? '').trim();
                  if (!name) return;
                  setDetail({ kind: 'quad', title: `行业轮动象限 · ${name}`, row: { ...raw, industry: raw.industry ?? name, name: raw.name ?? name } });
                });
              }}
            />
            <Note text="x=5日涨幅（%）· y=资金流（亿）；数据源 /api/sector/quad（只读真实源，禁 mock）；点击点位看明细；未提供字段显 —" />
          </Card>

          {/* 板块 5 日动量 4 列（DS-DEV-307 补件：/api/sector/quad 31 行业 ret_5d；可排序；斜率=加速度） */}
          <Card size="small" title="板块 5 日动量" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>斜率=加速度 · {quadItems.length} 行业</span>}>
            <Table
              rowKey={(r: any, i?: number) => String(r?.industry ?? r?.name ?? r?.k ?? i ?? '')} size="small" bordered pagination={false}
              scroll={{ y: 230 }}
              dataSource={quadItems}
              locale={{ emptyText: '暂无板块 5 日动量真实数据——如实空态（禁 mock）' }}
              columns={[
                { title: '行业', key: 'industry', render: (_: any, r: any) => quadName(r) || DSH, sorter: txtSort(['industry', 'name']) },
                { title: '5日', key: 'ret_5d', render: (_: any, r: any) => <span style={{ color: chgColor(quadRet5d(r)), fontVariantNumeric: 'tabular-nums' }}>{fmtPct(quadRet5d(r))}</span>, sorter: (a: any, b: any) => { const av = quadRet5d(a); const bv = quadRet5d(b); if (av == null && bv == null) return 0; if (av == null) return 1; if (bv == null) return -1; return av - bv; } },
                { title: '趋势', key: 'trend', render: () => DSH },   // 后端 /api/sector/quad 未提供，不补造
                { title: '相位', key: 'phase', render: () => DSH },   // 后端 /api/sector/quad 未提供，不补造
              ]}
            />
            <Note text="斜率=加速度 · 数据源 /api/sector/quad ret_5d（只读真实源，禁 mock）；5日=ret_5d；后端未提供的列显 —，不补造" />
          </Card>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.3fr) minmax(0,1fr)', gap: 'calc(8px * var(--density))', marginTop: 'calc(8px * var(--density))' }}>
          {/* 自选盯盘 7 列（watchlist 实值 + 缺列如实 —） */}
          <Card size="small" title="自选盯盘" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>支持分组 · 行点击→个股抽屉</span>}>
            <Table
              rowKey="code" size="small" bordered pagination={{ pageSize: 8, showSizeChanger: false }}
              scroll={{ x: 'max-content', y: 220 }}
              dataSource={watchRows}
              onRow={(r: any) => ({ onClick: () => openStock(r.code), style: { cursor: 'pointer' } })}
              locale={{ emptyText: '暂无自选（标的池为空，如实空态）' }}
              columns={[
                { title: '代码/名称', dataIndex: 'code', width: 140, render: (v: string, r: any) => <span>{r.name || nm(v)} <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{v}</span></span> },
                { title: '信号', dataIndex: 'signal', width: 64, render: (v: string | null) => v || DSH },
                { title: '现价', dataIndex: 'price', width: 76, render: (v: number | null) => v != null ? Number(v).toFixed(2) : DSH },
                { title: '涨跌', dataIndex: 'changePct', width: 80, render: (v: number | null) => <span style={{ color: chgColor(v) }}>{fmtPct(v)}</span> },
                { title: '量比', key: 'lb', width: 64, render: () => DSH },
                { title: '换手', key: 'to', width: 64, render: () => DSH },
                { title: '5日', key: 'd5', width: 70, render: () => DSH },
              ]}
            />
          </Card>

          {/* 今日信号（/api/signals 实值：代码/名称 · 方向 · 现价） */}
          <Card size="small" title="今日信号" extra={
            <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{signals?.data_date ? `as_of ${signals.data_date}` : DSH}</span>
          }>
            <Table
              rowKey={(r: any) => r.id ?? r.code} size="small" bordered pagination={{ pageSize: 8, showSizeChanger: false }}
              scroll={{ y: 240 }}
              dataSource={sigItems}
              onRow={(r: any) => ({ onClick: () => openStock(r.code), style: { cursor: 'pointer' } })}
              locale={{ emptyText: '暂无信号（如实空态）' }}
              columns={[
                { title: '代码/名称', key: 'cn', width: 150, render: (_: any, r: any) => <span>{nm(r.code)} <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{r.code}</span></span> },
                { title: '方向', dataIndex: 'signal_type', width: 70, render: (v: string | null) => v === 'buy' ? <ProtoTag tone="red">买入</ProtoTag> : v === 'sell' ? <ProtoTag tone="green">卖出</ProtoTag> : (v ?? DSH) },
                { title: '现价', key: 'cur', width: 80, render: (_: any, r: any) => r.cur_price != null ? Number(r.cur_price).toFixed(2) : DSH },
              ]}
            />
          </Card>
        </div>
        {/* DS-DEV-294：强势池/次新/板块资金流 三视图 */}
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) minmax(0,1fr)', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) minmax(0,1fr) minmax(0,1fr)', gap: 'calc(8px * var(--density))' }}>
            <StrongPoolSection anchorId="strongpool" />
            <NewStocksSection anchorId="newstocks" />
            <SectorFlowSection anchorId="sectorflow" />
          </div>
        </div>
      </>
    );
  };

  const titleMap: Record<string, string> = { mkt: '市场总览', ladder: '连板梯队', sec: '板块与自选' };

  return (
    <Card
      title={`${titleMap[sub] ?? '看板'} · 市场看板`}
      extra={<Tag color="warning">{UNVERIFIED}</Tag>}
      style={{ height: '100%', display: 'flex', flexDirection: 'column' }}
    >
      <div style={{ padding: 'calc(6px * var(--density)) calc(12px * var(--density))', borderBottom: '1px solid var(--border-light)', background: 'var(--bg-tertiary)' }}>
        <Space size={6}>
          <Text type="secondary" style={{ fontSize: 12 }}>
            结构基准：v8 原型（DS-DEV-086）· 密度 {UI_CONFIG.enableDrillDown ? '下钻开' : '下钻关'} · 缺失一律 —（禁 0/示意值）
          </Text>
        </Space>
      </div>
      <div style={{ flex: 1, overflow: 'auto', padding: 'calc(10px * var(--density))' }}>
        {sub === 'mkt' && renderMkt()}
        {sub === 'ladder' && renderLadder()}
        {sub === 'sec' && renderSec()}
      </div>
      {/* DS-DEV-087：原型弹窗交互（指数→成分股 Top / 涨跌分布→区间样本股 / 连板天梯→涨停梯队 / 涨停池→详情行） */}
      <Drawer open={!!detail} title={detail?.title} width={520} placement="right" onClose={() => setDetail(null)} destroyOnClose>
        {detail?.kind === 'quad' && (
          <div>
            <SgGrid cols={2} items={[
              { k: '行业', v: quadName(detail.row) || detail.row?.industry || detail.row?.name || DSH },
              { k: '5日涨幅', v: fmtPct(quadRet5d(detail.row)), color: chgColor(quadRet5d(detail.row)) },
              { k: '5日涨幅(%)', v: quadX(detail.row) == null ? DSH : `${quadX(detail.row)!.toFixed(2)}%` },
              { k: '资金流（亿）', v: quadY(detail.row) == null ? DSH : `${quadY(detail.row)! >= 0 ? '+' : ''}${quadY(detail.row)!.toFixed(2)}` },
              { k: '资金流（元）', v: numVal(detail.row?.fund_flow) == null ? DSH : `${numVal(detail.row?.fund_flow)!.toFixed(2)}` },
              { k: '参与个股数', v: numVal(detail.row?.n) == null ? DSH : String(numVal(detail.row?.n)) },
              { k: '资金流覆盖数', v: numVal(detail.row?.n_fund_flow) == null ? DSH : String(numVal(detail.row?.n_fund_flow)) },
              { k: '数据源', v: String(detail.row?.source ?? quadData?.source ?? DSH) },
            ]} />
            <Note text="点击点位明细；所有数值来自 /api/sector/quad；后端未返回字段显 —，不补造。" />
          </div>
        )}

        {detail?.kind === 'index' && (
          <div>
            <SgGrid cols={2} items={[
              { k: '收盘', v: detail.row?.close != null ? Number(detail.row.close).toFixed(2) : DSH },
              { k: '涨跌幅', v: detail.row?.open > 0 ? fmtPct((detail.row.close - detail.row.open) / detail.row.open) : DSH, color: chgColor(detail.row?.open > 0 ? (detail.row.close - detail.row.open) / detail.row.open : null) },
              { k: '数据日期', v: detail.row?.as_of ?? DSH },
              { k: '换手率', v: DSH },
            ]} />
            <SectionLabel text="指数日 K（本地基准库只读）" />
            {indexKLoading ? <div className="ft-chart-skeleton" style={{ height: 300, borderRadius: 6 }} /> : null}
            {!indexKLoading && indexK?.items?.length ? (
              <>
                <TradingChart code={indexK?.index_code ?? undefined} klineData={indexK.items} height={320} width="100%" />
                <SgGrid cols={3} items={[
                  { k: '选中日期', v: indexKRow?.trade_date ?? (indexK.items[indexK.items.length - 1]?.trade_date ?? DSH) },
                  { k: '价格(收)', v: (indexKRow ?? indexK.items[indexK.items.length - 1])?.close != null ? Number((indexKRow ?? indexK.items[indexK.items.length - 1]).close).toFixed(2) : DSH },
                  { k: '成交量', v: (() => { const v = (indexKRow ?? indexK.items[indexK.items.length - 1])?.volume; return v == null ? DSH : v >= 1e8 ? `${(v / 1e8).toFixed(2)} 亿` : `${(v / 1e4).toFixed(0)} 万`; })() },
                  { k: '主力资金', v: DSH },
                  { k: '数据源', v: indexK?.vendor ?? DSH },
                  { k: 'as_of', v: indexK?.as_of ?? DSH },
                ]} />
                <Table
                  rowKey="trade_date" size="small" bordered pagination={false}
                  scroll={{ y: 220 }} dataSource={indexK.items.slice().reverse()}
                  onRow={(r: any) => ({ onClick: () => setIndexKRow(r), style: { cursor: 'pointer' } })}
                  locale={{ emptyText: '无日 K（如实空态）' }}
                  columns={[
                    { title: '日期', dataIndex: 'trade_date', width: 100 },
                    { title: '开', dataIndex: 'open', width: 80, render: (v: number | null) => v != null ? Number(v).toFixed(2) : DSH },
                    { title: '高', dataIndex: 'high', width: 80, render: (v: number | null) => v != null ? Number(v).toFixed(2) : DSH },
                    { title: '低', dataIndex: 'low', width: 80, render: (v: number | null) => v != null ? Number(v).toFixed(2) : DSH },
                    { title: '收', dataIndex: 'close', width: 80, render: (v: number | null) => v != null ? Number(v).toFixed(2) : DSH },
                    { title: '成交量', dataIndex: 'volume', render: (v: number | null) => v == null ? DSH : v >= 1e8 ? `${(v / 1e8).toFixed(2)} 亿` : `${(v / 1e4).toFixed(0)} 万` },
                  ]}
                />
                <Note text="数据源=store_sys_benchmark.index_benchmark（只读）；换手率/主力资金库内无字段——显 —，禁填 0；点行切换上方价格/成交量。" />
              </>
            ) : (!indexKLoading ? <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={indexK?.reason || '该指数无本地日 K（如实空态，禁 mock）'} /> : null)}
          </div>
        )}
        {detail?.kind === 'sector' && (
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 'calc(8px * var(--density))' }}>
              <ProtoTag tone="amber">尚未开始采集</ProtoTag>
              <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{sectorK?.message ?? '板块点位序列尚未接入（本周数据非空心占位）'}</span>
            </div>
            <SgGrid cols={2} items={[
              { k: '板块', v: sectorK?.name ?? detail.row?.name ?? DSH },
              { k: '块代码', v: sectorK?.code ?? detail.row?.code ?? DSH },
              { k: '元数据快照', v: sectorK?.meta?.snapshot_date ?? DSH },
              { k: '数据源', v: sectorK?.meta?.source_tag ?? DSH },
            ]} />
            <SectionLabel text="板块成交 K 线（数据未到位，不画假线）" />
            <div style={{ height: 260, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', border: '1px dashed var(--border-light)', borderRadius: 6, gap: 6 }}>
              <ProtoTag tone="amber">本周数据非空心</ProtoTag>
              <Text type="secondary" style={{ fontSize: 12 }}>板块点位/成交序列尚未采集——缺口去向：数据工程补齐后本接口直接升级；此处不放行空图、不填 0。</Text>
            </div>
            {sectorKLoading ? <div className="ft-chart-skeleton" style={{ height: 40, marginTop: 8, borderRadius: 6 }} /> : null}
          </div>
        )}
        {detail?.kind === 'kpi' && (
          <div>
            <SgGrid cols={3} items={[
              { k: '筛选', v: kpiParams.label ? `区间 ${kpiParams.label}` : ({ up: '上涨', down: '下跌', flat: '平盘', limit_up: '涨停', limit_down: '跌停', amount: '成交额' } as any)[kpiParams.group ?? 'all'] ?? '全池' },
              { k: '个股数', v: kpi?.total != null ? String(kpi.total) : DSH },
              { k: '数据日期', v: kpi?.asof ?? DSH },
              { k: '平均涨跌', v: kpi?.avg_pct != null ? fmtPct(kpi.avg_pct) : DSH, color: chgColor(kpi?.avg_pct) },
              { k: '成交额合计', v: kpi?.sum_amount != null ? `${(Number(kpi.sum_amount) / 1e8).toFixed(1)} 亿` : DSH },
              { k: '误差说明', v: '个股=收盘实算；重要性=成交额' },
            ]} />
            {kpi?.sampled ? (
              <div style={{ margin: 'calc(6px * var(--density)) 0', padding: 'calc(6px * var(--density)) calc(10px * var(--density))', background: 'rgba(240,160,32,0.1)', borderRadius: 6, fontSize: 12, color: 'var(--warn-orange, #f0a020)' }}>
                样本不足 · 仅供参考：当前为全池均匀抽样（非该区间全集），不作为结论依据。
              </div>
            ) : null}
            {kpiLoading ? <div className="ft-chart-skeleton" style={{ height: 260, borderRadius: 6 }} /> : null}
            {!kpiLoading && kpi?.total > 0 ? (
              <>
                <Table
                  rowKey="code" size="small" bordered
                  dataSource={kpi.items}
                  pagination={{
                    current: Math.floor((kpiParams.offset ?? 0) / 20) + 1,
                    pageSize: 20, total: kpi.total, showSizeChanger: false,
                    onChange: (pg: number) => void loadKpi({ ...kpiParams, offset: (pg - 1) * 20 }),
                  }}
                  onRow={(r: any) => ({ onClick: () => { setDetail(null); openStock(r.code); }, style: { cursor: 'pointer' } })}
                  locale={{ emptyText: '该区间暂无可列个股（如实空态）' }}
                  columns={[
                    { title: '排名', dataIndex: 'rank', width: 64 },
                    { title: '代码/名称', key: 'cn', width: 170, render: (_: any, r: any) => <span>{r.name ?? DSH} <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{r.code}</span></span> },
                    { title: '价格', dataIndex: 'close', width: 88, render: (v: number | null) => v != null ? Number(v).toFixed(2) : DSH },
                    { title: '涨跌幅', dataIndex: 'pct', width: 92, render: (v: number | null) => <span style={{ color: chgColor(v) }}>{fmtPct(v)}</span> },
                    { title: '重要性(成交额)', dataIndex: 'amount', width: 130, render: (v: number | null) => v == null ? DSH : v >= 1e8 ? `${(v / 1e8).toFixed(2)} 亿` : `${(v / 1e4).toFixed(0)} 万` },
                  ]}
                />
                <Note text={kpi?.caption ?? '点行→个股抽屉；分页每次 20 行，服务端 offset/limit 限流。'} />
              </>
            ) : null}
            {!kpiLoading && kpi && kpi.total === 0 ? (
              <div style={{ padding: 'calc(10px * var(--density))', border: '1px dashed var(--border-light)', borderRadius: 6, marginTop: 'calc(8px * var(--density))' }}>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 8 }}>该区间个股集合为空（无满足条件的实值个股）——不放行空图。</div>
                <Space>
                  <ProtoTag tone="amber">空集合降级</ProtoTag>
                  <button className="ft-clickable" style={{ fontSize: 12, padding: '2px 8px', background: 'var(--bg-hover)', border: '1px solid var(--border-light)', borderRadius: 4, color: 'var(--text-primary)' }}
                    onClick={() => void loadKpi({ group: 'all', sample: 1, offset: 0 }, detail?.title)}>用全池均匀抽样（仅供参考）</button>
                </Space>
              </div>
            ) : null}
          </div>
        )}
        {detail?.kind === 'dist' && (
          <div>
            <SgGrid cols={2} items={[
              { k: '区间', v: detail.row?.label ?? DSH },
              { k: '家数', v: detail.row?.count ?? DSH },
              { k: '数据日期', v: dist?.asof ?? DSH },
              { k: '口径', v: 'stock_daily 收盘涨幅' },
            ]} />
            <SectionLabel text="区间样本股（点击行进个股抽屉）" />
            <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="分区间样本股无数据源（如实空态，禁 mock）" />
          </div>
        )}
        {detail?.kind === 'ladder' && (
          <div>
            <Note text="梯队成员=涨停池 lianban 分组实值；点击行打开个股抽屉。" />
            <Table
              rowKey="code" size="small" bordered pagination={false}
              dataSource={detail.rows ?? []}
              onRow={(r: any) => ({ onClick: () => { openStock(r.code); setDetail(null); }, style: { cursor: 'pointer' } })}
              locale={{ emptyText: '该梯队无成员（如实空态）' }}
              columns={[
                { title: '代码/名称', key: 'cn', render: (_: any, r: any) => <span>{nm(r.code)} <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{r.code}</span></span> },
                { title: '连板', dataIndex: 'lianban', width: 64, render: (v: number | null) => v ?? DSH },
                { title: '所属行业', key: 'ind', width: 110, render: (_: any, r: any) => ind(r.code) },
              ]}
            />
          </div>
        )}
      </Drawer>
    </Card>
  );
};

export default DashboardView;