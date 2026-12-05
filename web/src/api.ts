export const UNVERIFIED = '未验证 · 仅供研究参考';

// ===== DS-DEV-035 返工 B-1：选股结果 / 日期维度类型 =====

export type SelectionResultItem = {
  id: number;
  ts: string;
  data_date: string;
  batch: string;
  code: string;
  rank: number;
  score: number | null;
  main_net_inflow_pct: number | null;
  source: string;
};

export type SelectionResultsResp = {
  data_date: string;
  requested_date: string;
  last_trade_date: string;
  data_date_lag: number;
  count: number;
  items: SelectionResultItem[];
  verification_status: string;
};

export type UniverseResp = {
  rebalance_dates: string[];
  rebalance_date: string;
  distinct_included_total: number;
  period_included: number;
  returned: number;
  offset: number;
  rule_version: string[];
  items: Record<string, unknown>[];
  verification_status: string;
};

export type RunResp = {
  run_id: string;
  rebalance_date: string;
  asof: string | null;
  n_codes: number;
  n_factors: number;
  factor_names: string[];
  weights_mode: string;
  module_calls: { selection: string; signals: string; internal_records: number };
  data_basis: string;
  items: { code: string; asof: string; factors: Record<string, number | null>; verification_status: string }[];
  verification_status: string;
};

export type WatchResp = {
  code: string;
  points: number;
  series: { trade_date: string; close: number; volume: number }[];
  price_basis: string;
  verification_status: string;
};

export type TradePayload = {
  code: string;
  signal_date: string;
  entry_date: string;
  exit_date: string;
  entry_price: number;
  exit_price: number;
  quantity: number;
  cost: number;
  planned_price: number;
  actual_price: number;
  execution_status: string;
  decision_basis: string;
  direction: string;
};

export type S14Resp = {
  ok: boolean;
  run_id?: string;
  rebalance_date?: string;
  n_codes?: number;
  three_state?: { filled: number; holding: number; abandoned: number };
  verification_status?: string;
  reason?: string;
};

async function get<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`请求未成功：${r.status}`);
  return (await r.json()) as T;
}

async function post<T>(url: string, body: unknown): Promise<T> {
  const r = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(`请求未成功：${r.status} ${t.slice(0, 160)}`);
  }
  return (await r.json()) as T;
}

export const api = {
  health: () => get<{ status: string; line: string; service: string }>('/api/health'),
  universe: (reb: string, q: string, limit: number, offset: number) =>
    get<UniverseResp>(`/api/universe?reb=${encodeURIComponent(reb)}&q=${encodeURIComponent(q)}&limit=${limit}&offset=${offset}`),
  run: (nCodes: number, reb: string) =>
    post<RunResp>('/api/postclose/run', { n_codes: nCodes, rebalance_date: reb }),
  watch: (code: string) => get<WatchResp>(`/api/watch?code=${encodeURIComponent(code)}&days=60`),
  trades: () => get<{ count: number; items: Record<string, unknown>[]; verification_status: string }>('/api/sim/trades'),
  addTrade: (p: TradePayload) => post<{ id: number; record: Record<string, unknown> }>('/api/sim/trades', p),
  review: () => get<ReviewResp>('/api/review'),
  runs: () => get<{ count: number; items: Record<string, unknown>[] }>('/api/sim/runs'),
  s14AutoRun: (nCodes: number, reb: string) =>
    post<S14Resp>('/api/s14/auto-run', { n_codes: nCodes, rebalance_date: reb }),
  // ===== DS-DEV-028 新端点（消费 DS-DEV-027 端点层）=====
  // DS-DEV-053：空 code 硬闸门——空/非字符串 code 不发请求、直接 resolve null（console 零 422/503）；
  // server 端 `def panorama(code: str)` 必填签名不动（派单 §二.3），跳过请求为前端适配。
  panorama: (code: string): Promise<PanoramaResp | null> =>
    typeof code === 'string' && code.trim() !== ''
      ? get<PanoramaResp>(`/api/panorama?code=${encodeURIComponent(code.trim())}`)
      : Promise.resolve(null),
  marketBreadth: () => get<MarketBreadthResp>('/api/market/breadth'),
  marketIndices: () => get<MarketIndicesResp>('/api/market/indices'),
  // DS-DEV-062：指数 K 线（index_daily 只读；volume 视图未含，如实不返）
  marketIndexKline: (code: string) =>
    get<{ kline: { trade_date: string; open: number; high: number; low: number; close: number }[]; verification_status: string }>(
      `/api/market/index-kline?code=${encodeURIComponent(code)}`,
    ),
  marketJudgement: () => get<MarketJudgementResp>('/api/market/judgement'),
  backtestConfig: (runId?: string) =>
    get<BacktestConfigResp>(`/api/backtest/config${runId ? `?run_id=${encodeURIComponent(runId)}` : ''}`),
  backtestEquity: (runId: string) => get<BacktestEquityResp>(`/api/backtest/equity?run_id=${encodeURIComponent(runId)}`),
  backtestTrades: (runId: string) => get<BacktestTradesResp>(`/api/backtest/trades?run_id=${encodeURIComponent(runId)}`),
  backtestUnfilled: (runId: string) => get<BacktestUnfilledResp>(`/api/backtest/unfilled?run_id=${encodeURIComponent(runId)}`),
  backtestReplay: (runId: string) => get<BacktestReplayResp>(`/api/backtest/replay?run_id=${encodeURIComponent(runId)}`),
  dataAssets: () => get<DataAssetsResp>('/api/data/assets'),
  dataSyncStatus: () => get<DataSyncStatusResp>('/api/data/sync-status'),
  dataIngest: (dataset: string) => post<DataIngestResp>('/api/data/ingest', { dataset }),
  dataSync: (dataset: string) => post<DataSyncResp>('/api/data/sync', { dataset }),
  dataEtlLogs: () => get<EtlLogsResp>('/api/data/etl-logs'),
  // DS-DEV-037 R-1/R-2：定时任务监控出口
  monitorTasks: (date: string = '') =>
    get<MonitorTasksResp>(`/api/monitor/tasks?date=${encodeURIComponent(date)}`),
  monitorDataFreshness: (date: string = '') =>
    get<MonitorFreshnessResp>(`/api/monitor/data-freshness?date=${encodeURIComponent(date)}`),
  // DS-DEV-039 X-5：三时段切换
  marketSession: (date: string, session: string) =>
    get<MarketSessionResp>(`/api/market/session?date=${encodeURIComponent(date)}&session=${encodeURIComponent(session)}`),
  // DS-DEV-039 X-2：全局状态条四时间
  dataFreshness: () => get<DataFreshnessResp>('/api/data/freshness'),
  addTradeConfirm: (p: TradeConfirmPayload) => post<TradeConfirmResp>('/api/trades', p),
  // R-A (DS-DEV-030 续令②)：标的搜索（stock_meta 代码+名称模糊）
  search: (q: string) => get<SearchResp>(`/api/search?q=${encodeURIComponent(q)}`),
  // DS-DEV-035 返工 B-1：选股结果 + 日期维度（data_date / data_date_lag）
  selectionResults: (date: string = '') =>
    get<SelectionResultsResp>(`/api/selection/results?date=${encodeURIComponent(date)}`),
};

export type ReviewResp = {
  n_trades: number;
  n_abandoned: number;
  total_net_pnl: number;
  per_trade: {
    id: number; code: string; entry_date: string; exit_date: string;
    gross_pnl: number; net_pnl: number; cumulative_net_pnl: number;
    execution_status: string; source: string;
  }[];
  equity_curve: { id: number; exit_date: string; cumulative_net_pnl: number }[];
  execution_gap: {
    delay_cost: number; execution_cost: number; fixed_cost: number;
    opportunity_cost: number; total_is: number;
  };
  verification_status: string;
};

// ===== DS-DEV-028 新端点类型定义（消费 DS-DEV-027 端点层）=====

export type PanoramaResp = {
  code: string;
  kline: { trade_date: string; open: number; high: number; low: number; close: number; volume: number }[];
  factors: { name: string; value: number | null; icir?: number | null; state: string; window_end?: string }[];
  // DS-DEV-038 R-1：事件区分近期/停更两桶；stale_trading_days 按 trade_calendar 开市日计（禁自然日），
  // 日历缺失降级为 null；events_note 无近期事件时的明确截止日文案（非空列表冒充）
  events: { type: string; date: string; desc: string; tone: string; stale_trading_days?: number | null }[];
  stale_events?: { type: string; date: string; desc: string; tone: string; stale_trading_days?: number | null }[];
  events_note?: string | null;
  basis: string[];
  exec_plan: { signal_date: string; plan_price: number; qty: number; stop: number; target: number };
  as_of: string;
  calendar_asof?: string;
  lag_sessions?: number;
  verification_status: string;
};

export type MarketBreadthResp = {
  trade_date: string; as_of?: string; up: number; flat: number; down: number;
  limit_up: number | null; limit_down: number | null; lianban: number | null; zhaaban: number | null;
  volume: number; amount: number; bomb_rate: number | null;
  prev_limit_perf: number | null; max_board: number | null;
  // DS-DEV-032 R-1：数据日 vs 日历日分离
  calendar_asof?: string; lag_sessions?: number; data_through?: string;
  // DS-DEV-032 R-2/R-3/R-4：派生表 null 语义 + 错误显式 + 占位显式
  stale_since?: string | null; pending?: string[]; errors?: { field: string; reason: string }[];
  verification_status: string;
};

export type MarketIndicesResp = {
  indices: Record<string, { index_code: string; open: number; high: number; low: number; close: number; as_of: string }>;
  verification_status: string;
};

export type MarketJudgementResp = {
  trade_date: string; stage: string; basis: string; risk: string;
  verification_status: string;
};
// DS-DEV-039 X-5：三时段 market_snapshot
export type MarketSessionResp = {
  date: string;
  session: string;
  cnt: number;
  up_cnt: number;
  down_cnt: number;
  flat_cnt: number;
  limit_up_cnt: number;
  limit_down_cnt: number;
  stale: boolean;
  errors: { field: string; reason: string }[];
  verification_status: string;
};
// DS-DEV-039 X-2：全局状态条（freshness 四时间）
export type DataFreshnessResp = {
  dataThrough: string | null;
  derivedLimitThrough: string | null;
  derivedLimitLag: number | null;
  assets: { table: string; latest: string | null; lag: number | null }[];
  verification_status: string;
};

export type BacktestConfigResp = {
  strategy: string; params: string; start_date: string; end_date: string;
  initial_capital: number; slippage: number; commission: number;
  total_return: number; annual_return: number; max_drawdown: number;
  sharpe: number; win_rate: number; n_trades: number; n_unfilled: number;
  verification_status: string; oos_seal: boolean;
};

export type BacktestEquityResp = {
  run_id: string;
  equity_curve: { d: string; equity: number }[];
  verification_status: string;
};

export type BacktestTradesResp = {
  run_id: string;
  trades: Record<string, unknown>[];
  verification_status: string;
};

export type BacktestUnfilledResp = {
  run_id: string;
  unfilled: Record<string, unknown>[];
  abandoned: Record<string, unknown>[];
  verification_status: string;
};

export type BacktestReplayResp = {
  run_id: string;
  bt_trades: number; rl_trades: number;
  bt_win_rate: number; rl_win_rate: number;
  bt_avg_return: number; rl_avg_return: number;
  verification_status: string;
};

export type DataAssetsResp = {
  assets: { name: string; kind: string; cover_start: string | null; cover_end: string | null; frequency: string; quality_status: string; notes: string }[];
  verification_status: string;
};

// ===== DS-DEV-037：定时任务监控出口 =====

export type MonitorCheckerRow = {
  task_name: string;
  passed_count: number | null;
  failed_count: number | null;
  latest_status: boolean | null;
  latest_message: string | null;
  latest_timestamp: string | null;
  level_dist: Record<string, number> | null;
  reason: string | null;
};

export type MonitorTasksResp = {
  date: string;
  record_count?: number;
  latest_timestamp?: string | null;
  checkers: MonitorCheckerRow[] | null;
  reason?: string;
  verification_status: string;
};

export type MonitorFreshnessItem = {
  table: string | null;
  metric: string | null;
  latest: string | null;
  age_hours: number | null;
  workday_lag: number | null;
  max_age_hours: number | null;
  passed: boolean | null;
  level: string | null;
  message: string | null;
  timestamp: string | null;
};

export type MonitorFreshnessResp = {
  date: string;
  items: MonitorFreshnessItem[] | null;
  latest_timestamp?: string | null;
  record_count?: number;
  reason?: string;
  verification_status: string;
};

export type DataSyncStatusResp = {
  datasets: Record<string, { latest_mtime: string | null; path: string }>;
  verification_status: string;
};

export type DataIngestResp = { dataset: string; command: string; note: string; verification_status: string };
export type DataSyncResp = { dataset: string; windows_command: string; note: string; verification_status: string };
export type EtlLogsResp = { logs: Record<string, unknown>[]; verification_status: string };

export type TradeConfirmPayload = {
  confirm: boolean;
  action: string;
  code: string;
  signal_date?: string;
  entry_date?: string;
  entry_price?: number;
  quantity?: number;
  cost?: number;
  planned_price?: number;
  stop_loss?: number;
  target_price?: number;
  setup_tag?: string;
  decision_basis?: string;
  execution_status?: string;
  direction?: string;
  exit_date?: string;
  exit_price?: number;
  actual_price?: number;
  run_id?: string;
};

export type TradeConfirmResp = {
  id: number;
  record: Record<string, unknown>;
  six_step: { fingerprint_before: string; fingerprint_after: string; diff: { rows_added: number }; anchor: string };
  store: string; source: string; verification_status: string;
};

export type SearchResp = {
  count: number;
  items: { code: string; name: string; status: string }[];
  verification_status: string;
};
