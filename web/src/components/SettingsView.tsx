/** SettingsView - 设置模块（set 模块 dp/tp/ui 三子页，DS-DEV-073 密度滑块落地）
 *
 * 密度滑块（附件 §2.3 ui 类「密度」参数，唯一直接编辑入口——附件 §2.3 其余 11 项维持
 * 「PM 审批后写入 config、前端不提供直接编辑」口径不变）：
 *   档位 紧凑 0.85 / 标准 1.0 / 宽松 1.15（本单自行定档并登记，R4 禁照抄原型示意值）
 *   实时驱动全站间距（--space-* calc(Npx * var(--density)) 单源），localStorage 保持（同列设置惯例）
 * R2：字号零改动（4 档裁定成果），本组件不触 font-size。
 */
import React, { useEffect, useState } from 'react';
import { Card, Radio, Typography, Descriptions, Tag } from 'antd';
import { useApp } from '../context/AppContext';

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

export const SettingsView: React.FC = () => {
  const { state } = useApp();  // DS-DEV-074：按 activeSub 分支 dp/tp/ui
  const sub = state.activeSub;
  const [density, setDensityState] = useState<number>(getStoredDensity);

  // 挂载即应用（localStorage 读回，刷新保持）
  useEffect(() => { applyDensity(density); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const setDensity = (v: number) => {
    setDensityState(v);
    applyDensity(v);
  };

  const current = DENSITY_LEVELS.find((l) => Math.abs(l.value - density) < 0.01);

  return (
    <>
    {sub === 'ui' && (
      <Card title="设置 · 显示与交互（ui）" style={{ height: '100%', overflow: 'auto' }}>
        <Card size="small" title="信息密度（唯一直接编辑入口 · 附件 §2.3 ui 类）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Radio.Group value={density} onChange={(e) => setDensity(e.target.value)} optionType="button" style={{ marginBottom: 'calc(12px * var(--density))' }}>
            {DENSITY_LEVELS.map((l) => (<Radio.Button key={l.value} value={l.value}>{l.label}</Radio.Button>))}
          </Radio.Group>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 'calc(8px * var(--density))' }}>
            {current?.desc}　·　当前 `--density: {density}`（localStorage 保持）
          </div>
          <input type="range" min={0.7} max={1.4} step={0.05} value={density} onChange={(e) => setDensity(Number(e.target.value))} style={{ width: 320 }} aria-label="信息密度滑块" />
          <div style={{ marginTop: 'calc(8px * var(--density))' }}>
            <Text type="secondary" style={{ fontSize: 11 }}>全站 padding/margin/gap 走 calc(Npx × var(--density))；字号 4 档不随密度变化（DS-AR-070 #2 裁定隔离）</Text>
          </div>
        </Card>
      </Card>
    )}

    {sub === 'dp' && (
      <Card title="设置 · 数据与质检（dp）" style={{ height: '100%', overflow: 'auto' }}>
        <Descriptions column={2} size="small" bordered>
          <Descriptions.Item label="freshnessWarnDays"><Tag>3 天</Tag><Text type="secondary">行情超期黄条阈值</Text></Descriptions.Item>
          <Descriptions.Item label="qcSampleSize"><Tag>200</Tag><Text type="secondary">THS 对拍抽样条数</Text></Descriptions.Item>
          <Descriptions.Item label="qcConsistencyMin"><Tag>99%</Tag><Text type="secondary">对拍一致率下限</Text></Descriptions.Item>
          <Descriptions.Item label="factorCoverageMin"><Tag>95%</Tag><Text type="secondary">复权因子覆盖下限</Text></Descriptions.Item>
          <Descriptions.Item label="missingValuePolicy"><Tag>—（不填 0）</Tag><Text type="secondary">缺失值展示口径</Text></Descriptions.Item>
          <Descriptions.Item label="taskSuccessMin"><Tag>99%</Tag><Text type="secondary">任务成功率下限</Text></Descriptions.Item>
        </Descriptions>
        <div style={{ marginTop: 'calc(8px * var(--density))', fontSize: 11, color: 'var(--text-muted)' }}>
          数据与质检参数「PM 审批后写入 config，前端不提供直接编辑入口」（附件 §2.3）——仅显示当前值。
        </div>
      </Card>
    )}

    {sub === 'tp' && (
      <Card title="设置 · 交易与风控（tp）" style={{ height: '100%', overflow: 'auto' }}>
        <Descriptions column={2} size="small" bordered>
          <Descriptions.Item label="maxPositionPct"><Tag>20%</Tag><Text type="secondary">单只仓位上限</Text></Descriptions.Item>
          <Descriptions.Item label="stopLossPct"><Tag>-5%</Tag><Text type="secondary">止损线</Text></Descriptions.Item>
          <Descriptions.Item label="takeProfitPct"><Tag>+10%</Tag><Text type="secondary">止盈线</Text></Descriptions.Item>
          <Descriptions.Item label="maxDailyTrades"><Tag>8</Tag><Text type="secondary">日交易笔数上限</Text></Descriptions.Item>
          <Descriptions.Item label="riskBudgetDaily"><Tag>2%</Tag><Text type="secondary">单日回撤预算</Text></Descriptions.Item>
          <Descriptions.Item label="minLiquidity"><Tag>1 亿元</Tag><Text type="secondary">流动性门槛</Text></Descriptions.Item>
        </Descriptions>
        <div style={{ marginTop: 'calc(8px * var(--density))', fontSize: 11, color: 'var(--text-muted)' }}>
          交易与风控参数「PM 审批后写入 config，前端不提供直接编辑入口」（附件 §2.3）——仅显示当前值。
        </div>
      </Card>
    )}
    </>
  );
};

export default SettingsView;
