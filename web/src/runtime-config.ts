/** DS-DEV-290 · 运行时阈值本地存储（设置页可编辑项）
 *
 * 边界：后端暂无配置写接口，本模块只做前端本地暂存（localStorage），
 * 仅影响前端展示口径（如质检页的新鲜度阈值行），不改后端计算与告警。
 * 口径/策略常量不在此列（红线：只读）。
 */
import { useSyncExternalStore } from 'react';
import { UI_CONFIG } from './ui-config';

export type RuntimeParams = {
  freshnessWarnDays: number;
  qcSampleSize: number;
  qcConsistencyMin: number;
  factorCoverageMin: number;
};

export const RUNTIME_DEFAULTS: RuntimeParams = {
  freshnessWarnDays: UI_CONFIG.dataStaleWarnDays,
  qcSampleSize: 200,
  qcConsistencyMin: 99,
  factorCoverageMin: 95,
};

const KEY = 'ft.runtimeParams';
const listeners = new Set<() => void>();
let cache: RuntimeParams = load();

function load(): RuntimeParams {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return { ...RUNTIME_DEFAULTS };
    const p = JSON.parse(raw);
    return {
      freshnessWarnDays: Number(p.freshnessWarnDays) || RUNTIME_DEFAULTS.freshnessWarnDays,
      qcSampleSize: Number(p.qcSampleSize) || RUNTIME_DEFAULTS.qcSampleSize,
      qcConsistencyMin: Number(p.qcConsistencyMin) || RUNTIME_DEFAULTS.qcConsistencyMin,
      factorCoverageMin: Number(p.factorCoverageMin) || RUNTIME_DEFAULTS.factorCoverageMin,
    };
  } catch {
    return { ...RUNTIME_DEFAULTS };
  }
}

export const getRuntimeParams = (): RuntimeParams => cache;

export const setRuntimeParam = (k: keyof RuntimeParams, v: number) => {
  if (!Number.isFinite(v) || v <= 0) return;
  cache = { ...cache, [k]: v };
  try { localStorage.setItem(KEY, JSON.stringify(cache)); } catch { /* 存储不可用时仅本会话生效 */ }
  listeners.forEach((fn) => fn());
};

const subscribe = (fn: () => void) => {
  listeners.add(fn);
  return () => { listeners.delete(fn); };
};

export const useRuntimeParams = (): RuntimeParams =>
  useSyncExternalStore(subscribe, getRuntimeParams, getRuntimeParams);
