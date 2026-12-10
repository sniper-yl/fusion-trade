/** DS-DEV-290 · 中文命名映射（用户可见文案一律业务语言，技术 ID 退到 hover/副标题）
 *
 * 映射只做展示层：找不到的键原样回显（不臆造、不拼名）。
 * 任务 8 项 / 数据集 27 项 / 参数中文名。原始 ID 一律保留在 title/hover/副标题。
 */

export const TASK_LABELS: Record<string, string> = {
  systemd_unit_heartbeat: '服务心跳',
  process_alive_check: '进程存活检查',
  disk_space_check: '磁盘空间检查',
  database_size_check: '数据库容量检查',
  log_error_rate_check: '日志错误率检查',
  data_freshness_check: '数据新鲜度检查',
  memory_usage_check: '内存占用检查',
  l2_business_metrics: 'L2 业务指标',
};

export const DATASET_LABELS: Record<string, string> = {
  daily_market_cap: '每日市值',
  stock_daily: '股票日线',
  factor_validation_results: '因子校验结果',
  macro_indicator: '宏观指标',
  market_judgement: '市场研判',
  market_snapshot: '市场快照',
  share_capital: '股本结构',
  'rt:query': '实时查询',
  'rt:trade_date': '实时交易日期',
  'rt:write_delta': '实时写入增量',
  stock_disclosure_schedule: '披露预约',
  stock_dzjy_factor: '大宗交易因子',
  stock_gdhq_factor: '股东户数因子',
  stock_industry: '股票行业',
  stock_l4_fund_flow_eastmoney: '四级资金流（东财）',
  stock_lhb_detail: '龙虎榜明细',
  stock_lhb_seat: '龙虎榜席位',
  stock_lianban: '连板数据',
  stock_limit_up: '涨停数据',
  stock_pead_factor: 'PEAD 因子',
  stock_st_history: '风险警示历史',
  stock_st_period: '风险警示区间',
  stock_xdxr_event: '除权除息事件',
  stock_yjkb_report: '业绩快报',
  stock_yjyg_report: '业绩预告',
  stock_zhaaban: '炸板数据',
  universe_snapshot: '股票池快照',
};

export const PARAM_LABELS: Record<string, string> = {
  freshnessWarnDays: '新鲜度预警天数',
  qcSampleSize: '质检抽样条数',
  qcConsistencyMin: '对拍一致率下限',
  factorCoverageMin: '因子覆盖下限',
  missingValuePolicy: '缺失值口径',
  taskSuccessMin: '任务成功率下限',
  maxPositionPct: '单只仓位上限',
  stopLossPct: '止损线',
  takeProfitPct: '止盈线',
  maxDailyTrades: '日交易笔数上限',
  riskBudgetDaily: '单日回撤预算',
  minLiquidity: '流动性门槛',
  enableDrillDown: '数字下钻弹层',
  enableKeyboard: '键盘快捷键',
  showJudgementCard: '研判卡显示',
  judgementMode: '研判模式',
  signalDisplay: '信号显示口径',
  showFundFlow: '资金流显示',
  dateAnchor: '全局日期锚点',
  bottomBarCollapsed: '底部面板默认态',
};

export const taskLabel = (raw: string | null | undefined): string =>
  (raw && TASK_LABELS[raw]) || raw || '—';

export const datasetLabel = (raw: string | null | undefined): string =>
  (raw && DATASET_LABELS[raw]) || raw || '—';

export const paramLabel = (raw: string): string => PARAM_LABELS[raw] ?? raw;
