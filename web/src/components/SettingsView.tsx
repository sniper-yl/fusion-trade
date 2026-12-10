/** SettingsView - 设置模块（set 模块 dp/tp/ui 三子页）——DS-DEV-086 返工 + DS-DEV-290 交互统一
 *
 * 原型结构：每子页 1 卡 + 3 列参数表（参数/当前值/说明）。
 * - dp「数据源与质检参数」/ tp「交易与风控参数」：PM 审批后写入 config；DS-DEV-290 起参数名可点击看说明。
 *   仅 4 个运行时阈值（新鲜度天数/质检抽样条数/对拍一致率下限/因子覆盖下限）提供前端本地编辑，
 *   明确标注「本地暂存 · 后端配置接口未接入」；口径/策略常量一律只读（红线，防口径漂移）。
 * - ui「显示与交互」：ui-config 唯一开关源（UI_CONFIG）实值 + 密度滑块（DS-DEV-073 唯一直接编辑入口，保留）
 * R2：字号零改动（4 档裁定成果），本组件不触 font-size。
 */
import React, { useEffect, useState } from 'react';
import { Card, Radio, Table, Typography, Tooltip, Tag, InputNumber, Modal } from 'antd';
import { useApp } from '../context/AppContext';
import { UI_CONFIG } from '../ui-config';
import { useRuntimeParams, setRuntimeParam, type RuntimeParams } from '../runtime-config';

const { Text } = Typography;

// 档位映射（DS-DEV-073 自定并登记——非原型示意值；附件 §4.1 基准 14/8px 在 density=1.0 成立）
const DENSITY_LEVELS: { label: string; value: number; desc: string }[] = [
  { label: '紧凑', value: 0.85, desc: '间距缩至 85%，信息密度更高' },
  { label: '标准', value: 1, desc: '基准 100%（附件 §4.1：主区 14px / 卡片 8px 基准）' },
  { label: '宽松', value: 1.15, desc: '间距放大至 115%，可读性优先' },
];

const LS_KEY = 'ft.density';

export const getStoredDensity = (): number => {
  try {
    const v = Number(localStorage.getItem(LS_KEY));
    if (v && v >= 0.5 && v <= 2) return v;
  } catch { /* 存储不可用如实回退默认 */ }
  return 1;
};

export const applyDensity = (v: number) => {
  document.documentElement.style.setProperty('--density', String(v));
  try { localStorage.setItem(LS_KEY, String(v)); } catch { /* 同上 */ }
};

type ParamRow = { id: string; label: string; v: string; d: string; editable?: boolean; unit?: string; rtKey: keyof RuntimeParams };
type Explain = { id: string; label: string; v: string; d: string; editable: boolean } | null;

export const SettingsView: React.FC = () => {
  const { state } = useApp();
  const sub = state.activeSub;
  const [density, setDensityState] = useState<number>(getStoredDensity);
  const rt = useRuntimeParams();
  const [explain, setExplain] = useState<Explain>(null);

  // 挂载即应用（localStorage 读回，刷新保持）
  useEffect(() => { applyDensity(density); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const setDensity = (v: number) => {
    setDensityState(v);
    applyDensity(v);
  };

  const current = DENSITY_LEVELS.find((l) => Math.abs(l.value - density) < 0.01);

  // dp 参数：前 4 项为运行时阈值（本地可编辑），其余常量只读
  const DP_PARAMS: ParamRow[] = [
    { id: 'freshnessWarnDays', label: '新鲜度预警天数', rtKey: 'freshnessWarnDays', v: `${rt.freshnessWarnDays} 天`, unit: '天', d: '行情超期黄条阈值；前端本地暂存，后端配置接口未接入', editable: true },
    { id: 'qcSampleSize', label: '质检抽样条数', rtKey: 'qcSampleSize', v: String(rt.qcSampleSize), d: 'THS 对拍抽样条数；前端本地暂存，后端配置接口未接入', editable: true },
    { id: 'qcConsistencyMin', label: '对拍一致率下限', rtKey: 'qcConsistencyMin', v: `${rt.qcConsistencyMin}%`, unit: '%', d: '对拍一致率下限；前端本地暂存，后端配置接口未接入', editable: true },
    { id: 'factorCoverageMin', label: '因子覆盖下限', rtKey: 'factorCoverageMin', v: `${rt.factorCoverageMin}%`, unit: '%', d: '复权因子覆盖下限；前端本地暂存，后端配置接口未接入', editable: true },
    { id: 'missingValuePolicy', label: '缺失值口径', rtKey: 'freshnessWarnDays', v: '不填 0，显示 —', d: '缺失值展示口径（前端硬口径，只读）' },
    { id: 'taskSuccessMin', label: '任务成功率下限', rtKey: 'freshnessWarnDays', v: '99%', d: '任务成功率下限（config 只读，PM 审批后写入）' },
  ];

  // tp 参数（config 只读展示口径，DS-DEV-074 既定值）
  const TP_PARAMS: ParamRow[] = [
    { id: 'maxPositionPct', label: '单只仓位上限', rtKey: 'freshnessWarnDays', v: '20%', d: '单只仓位上限（config 只读，PM 审批后写入）' },
    { id: 'stopLossPct', label: '止损线', rtKey: 'freshnessWarnDays', v: '-5%', d: '止损线（策略常量，只读）' },
    { id: 'takeProfitPct', label: '止盈线', rtKey: 'freshnessWarnDays', v: '+10%', d: '止盈线（策略常量，只读）' },
    { id: 'maxDailyTrades', label: '日交易笔数上限', rtKey: 'freshnessWarnDays', v: '8', d: '日交易笔数上限（config 只读）' },
    { id: 'riskBudgetDaily', label: '单日回撤预算', rtKey: 'freshnessWarnDays', v: '2%', d: '单日回撤预算（策略常量，只读）' },
    { id: 'minLiquidity', label: '流动性门槛', rtKey: 'freshnessWarnDays', v: '1 亿元', d: '流动性门槛（策略常量，只读）' },
  ];

  // ui 参数（UI_CONFIG 唯一开关源实值）
  const UI_PARAMS: ParamRow[] = [
    { id: 'enableDrillDown', label: '数字下钻弹层', rtKey: 'freshnessWarnDays', v: UI_CONFIG.enableDrillDown ? '开' : '关', d: '数字下钻弹层（ui-config 只读）' },
    { id: 'enableKeyboard', label: '键盘快捷键', rtKey: 'freshnessWarnDays', v: UI_CONFIG.enableKeyboard ? '开' : '关', d: '键盘快捷键 1-5·N·/（ui-config 只读）' },
    { id: 'showJudgementCard', label: '研判卡显示', rtKey: 'freshnessWarnDays', v: UI_CONFIG.showJudgementCard ? '开' : '关', d: '研判卡显示（ui-config 只读）' },
    { id: 'judgementMode', label: '研判模式', rtKey: 'freshnessWarnDays', v: UI_CONFIG.judgementMode, d: '研判模式（fact=事实陈述，只读）' },
    { id: 'signalDisplay', label: '信号显示口径', rtKey: 'freshnessWarnDays', v: UI_CONFIG.signalDisplay, d: '信号显示口径（fact/direction，只读）' },
    { id: 'showFundFlow', label: '资金流显示', rtKey: 'freshnessWarnDays', v: UI_CONFIG.showFundFlow ? '开' : '关', d: '资金流显示（ui-config 只读）' },
    { id: 'dateAnchor', label: '全局日期锚点', rtKey: 'freshnessWarnDays', v: String(UI_CONFIG.dateAnchor), d: '全局日期锚点（latest 时 DatePicker 不渲染，只读）' },
    { id: 'bottomBarCollapsed', label: '底部面板默认态', rtKey: 'freshnessWarnDays', v: UI_CONFIG.bottomBarCollapsed ? '折叠' : '展开', d: '底部面板首访默认态（ui-config 只读）' },
  ];

  const toRows = (params: ParamRow[]) => params.map((x, i) => ({ ...x, key: i }));

  const paramCols = [
    { title: '参数', dataIndex: 'label', width: 200, render: (v: string, r: ParamRow) => (
      <div>
        <Tooltip title={r.d} placement="topLeft">
          <a className="ft-clickable" onClick={() => setExplain({ id: r.id, label: v, v: r.v, d: r.d, editable: !!r.editable })}>{v}</a>
        </Tooltip>
        <div style={{ color: 'var(--text-muted)', fontSize: 11 }}>{r.id}</div>
      </div>
    ) },
    { title: '当前值', dataIndex: 'v', width: 180, render: (v: string, r: ParamRow) => (
      r.editable ? (
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
          <InputNumber
            size="small" min={1} step={1} value={Number(rt[r.rtKey])}
            onChange={(n) => { if (typeof n === 'number') setRuntimeParam(r.rtKey, n); }}
            style={{ width: 90 }}
            aria-label={`${r.label}（本地暂存）`}
          />
          <span style={{ color: 'var(--text-secondary)', fontSize: 12 }}>{r.unit ?? ''}</span>
          <Tag color="blue" style={{ marginInlineEnd: 0 }}>本地暂存</Tag>
        </span>
      ) : (
        <span>{v} <Tag style={{ marginInlineEnd: 0 }}>只读</Tag></span>
      )
    ) },
    { title: '说明', dataIndex: 'd' },
  ];

  return (
    <>
      {sub === 'dp' && (
        <Card title="数据源与质检参数" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击参数名看说明 · 前 4 项运行时阈值本地可编辑</span>} style={{ height: '100%', overflow: 'auto' }}>
          <Table size="small" bordered pagination={false} dataSource={toRows(DP_PARAMS)} columns={paramCols} />
          <div style={{ marginTop: 'calc(8px * var(--density))', fontSize: 11, color: 'var(--text-muted)' }}>
            运行时阈值（新鲜度天数 / 质检抽样条数 / 对拍一致率下限 / 因子覆盖下限）可在本页编辑并保存在浏览器本地；后端配置写接口未接入，改动仅影响前端展示口径。口径/策略常量只读（红线，防口径漂移）。
          </div>
        </Card>
      )}

      {sub === 'tp' && (
        <Card title="交易与风控参数" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击参数名看说明</span>} style={{ height: '100%', overflow: 'auto' }}>
          <Table size="small" bordered pagination={false} dataSource={toRows(TP_PARAMS)} columns={paramCols} />
          <div style={{ marginTop: 'calc(8px * var(--density))', fontSize: 11, color: 'var(--text-muted)' }}>
            交易与风控参数「PM 审批后写入 config，前端不提供直接编辑入口」（附件 §2.3）——仅显示当前值。
          </div>
        </Card>
      )}

      {sub === 'ui' && (
        <Card title="显示与交互" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击参数名看说明</span>} style={{ height: '100%', overflow: 'auto' }}>
          <Table size="small" bordered pagination={false} dataSource={toRows(UI_PARAMS)} columns={paramCols} />
          <div style={{ marginTop: 'calc(12px * var(--density))' }}>
            <Text strong style={{ fontSize: 13 }}>信息密度（唯一直接编辑入口 · DS-DEV-073）</Text>
            <div style={{ marginTop: 'calc(8px * var(--density))' }}>
              <Radio.Group value={density} onChange={(e) => setDensity(e.target.value)} optionType="button" style={{ marginBottom: 'calc(12px * var(--density))' }}>
                {DENSITY_LEVELS.map((l) => (<Radio.Button key={l.value} value={l.value}>{l.label}</Radio.Button>))}
              </Radio.Group>
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 'calc(8px * var(--density))' }}>
              {current?.desc}　·　当前 `--density: {density}`（localStorage 保持）
            </div>
            <input type="range" min={0.7} max={1.4} step={0.05} value={density} onChange={(e) => setDensity(Number(e.target.value))} style={{ width: 320 }} aria-label="信息密度滑块" />
            <div style={{ marginTop: 'calc(8px * var(--density))' }}>
              <Text type="secondary" style={{ fontSize: 11 }}>全站 padding/margin/gap 走 calc(Npx × var(--density))；字号 4 档不随密度变化（DS-AR-070 #2 裁定隔离）</Text>
            </div>
          </div>
        </Card>
      )}

      {/* DS-DEV-290 C 类：参数名点击 → 说明弹层（Esc/×/遮罩三路径可关） */}
      <Modal open={!!explain} title={explain ? `参数说明 · ${explain.label}` : ''} footer={null} width={520} onCancel={() => setExplain(null)} destroyOnClose>
        {explain && (
          <div style={{ display: 'grid', gridTemplateColumns: '96px 1fr', rowGap: 8, fontSize: 13 }}>
            <span style={{ color: 'var(--text-muted)' }}>参数名</span><span>{explain.label} <Text type="secondary" style={{ fontSize: 11 }}>{explain.id}</Text></span>
            <span style={{ color: 'var(--text-muted)' }}>当前值</span><span>{explain.v}</span>
            <span style={{ color: 'var(--text-muted)' }}>可编辑性</span><span>{explain.editable ? '运行时阈值 · 本地暂存可编辑' : '只读（口径/策略常量，红线）'}</span>
            <span style={{ color: 'var(--text-muted)' }}>说明</span><span style={{ color: 'var(--text-secondary)' }}>{explain.d}</span>
          </div>
        )}
      </Modal>
    </>
  );
};

export default SettingsView;
