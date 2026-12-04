/** UI_CONFIG - ui-config.json 唯一开关源的前端消费层（DS-DEV-039 X-9）
 *
 * 值与仓库根 ui-prototype/ui-config.json 同源（v5 · 2026-11-30）。
 * 改任何一项都必须同步 ui-prototype/ui-config.json 并在《原型版本记录.md》登记。
 * 接入后端下发后由 /api 供给，届时本文件只保留类型与默认值。
 */

export interface UiConfig {
  showReviewPage: boolean;
  showJudgementCard: boolean;
  judgementMode: 'fact' | 'verdict';
  signalDisplay: 'fact' | 'direction';
  showSimPanel: boolean;
  dateAnchor: 'latest' | string;
  enableDrillDown: boolean;
  enableKeyboard: boolean;
  dataStaleWarnDays: number;
  showFundFlow: boolean;
  bottomBarCollapsed: boolean;
}

export const UI_CONFIG: UiConfig = {
  showReviewPage: false,
  showJudgementCard: false,
  judgementMode: 'fact',
  signalDisplay: 'fact',
  showSimPanel: false,
  dateAnchor: 'on',  // DS-DEV-042 GL-5：打开全局日期锚点消费（值='latest' 时 DatePicker 不渲染）
  enableDrillDown: true,
  enableKeyboard: true,
  dataStaleWarnDays: 3,
  showFundFlow: true,
  // DS-DEV-053：首访底部面板折叠状态（true=首访折叠，主区=视口−48px 不强制遮挡；
  // 展开态默认高 280px、拖拽 120px~视口60%，localStorage 记忆优先于本开关）
  bottomBarCollapsed: true,
};

/** ui-config 硬口径：缺失数据不填 0（任何消费方统一走此 helper）。 */
export const fmtPct = (v: number | null | undefined, digits = 2): string =>
  v == null ? '—' : `${(v * 100).toFixed(digits)}%`;

export const fmtNum = (v: number | null | undefined, digits = 2): string =>
  v == null ? '—' : v.toFixed(digits);

/** DS-DEV-039 X-19：YYYY-MM-DD → MM-DD（截取尾部，禁 replace 漏 g 导致 2026/11-04 之类）。 */
export const mmdd = (d: string | null | undefined): string => {
  if (!d) return '—';
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(d.trim());
  return m ? `${m[2]}-${m[3]}` : d;
};
