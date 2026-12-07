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
  // DS-DEV-066：事件族聚合（解禁/停复牌/披露日程/业绩预告/增减持明细/户数变动 + 一致预期，只读）
  marketEvents: (code: string) =>
    get<{
      code: string;
      window: { start: string; end: string };
      events: { type: string; date: string; desc: string; source_tag?: string; source?: string; [k: string]: unknown }[];
      consensus: { year: number; institution_cnt: number; eps_mean: number | null; eps_min: number | null; eps_max: number | null; source: string }[];
      verification_status: string;
    }>(`/api/events?code=${encodeURIComponent(code)}`),
  // DS-DEV-068：龙虎榜板块（事实记录与计数，禁结论推断；mode=stock/market，只读）
  lhb: (code: string, mode: 'stock' | 'market' = 'stock') =>
    get<{
      mode: string;
      code?: string;
      trade_date?: string | null;
      window_start?: string | null;
      list?: { code: string; name: string; pct_chg: number; reason: string }[];
      details?: { trade_date: string; reason: string; close: number; pct_chg: number; net_buy_amt: number | null; lhb_amt: number | null }[];
      seats?: { trade_date: string; reason: string; direction: string; rank: number; seat_name: string; seat_type: string; buy_amt: number | null; sell_amt: number | null; net_amt: number | null }[];
      alias_map?: Record<string, string>;
      portrait?: { trade_date: string; inst_buy_rows: number; inst_sell_rows: number; inst_net_amt: number | null; board_seat_cnt: number | null; inst_seat_ratio: number | null }[];
      seat_counters?: { seat_name: string; count: number; days: number }[];
      has_alias?: boolean;
      verification_status: string;
    }>(`/api/lhb?code=${encodeURIComponent(code)}&mode=${mode}`),
  // DS-DEV-069：资金流四档结构（近 N 日，只读；缺档 NULL 如实返 null）
  fundflow: (code: string, windowDays: number = 20) =>
    get<{
      code: string;
      window_days: number;
      series: {
        trade_date: string;
        main: number | null;
        super_large: number | null;
        large: number | null;
        medium: number | null;
        small: number | null;
        source: string | null;
        as_of: string | null;
      }[];
      sources: string[];
      as_of: string | null;
      verification_status: string;
    }>(`/api/fundflow?code=${encodeURIComponent(code)}&window_days=${windowDays}`),
  // DS-DEV-070：板块族（个股行业/概念标签 + 板块指数速览，只读；禁板块轮动类推断）
  sector: (code: string, mode: 'stock' | 'index' = 'stock', offset = 0, limit = 100) =>
    get<{
      mode: string;
      code?: string;
      industry?: {
        tdx_l1: string | null; tdx_l2: string | null; tdx_l3: string | null;
        sw_l1: string | null; sw_l2: string | null; sw_l3: string | null;
        source_tag: string | null; snapshot_date: string | null;
      } | null;
      concepts?: { block_code: string; block_name: string; vendor: string | null; source_tag: string | null; snapshot_date: string | null }[];
      concept_cnt?: number;
      list?: { block_code: string; block_name: string; source_tag: string | null; snapshot_date: string | null }[];
      total?: number;
      as_of?: string | null;
      verification_status: string;
    }>(`/api/sector?code=${encodeURIComponent(code)}&mode=${mode}&offset=${offset}&limit=${limit}`),
  // DS-DEV-075：信号台账（只读；前端仅渲染事实列，R-C1 禁展示 confidence/trigger_factor/position_suggestion）
  signals: (date = '') =>
    get<{
      data_date: string | null;
      requested_date: string | null;
      data_date_lag: number | null;
      count: number;
      items: {
        id: number; ts: string; data_date: string; code: string; signal_type: string;
        confidence: number | null; trigger_factor: string | null; position_suggestion: number | null; source: string;
      }[];
      verification_status: string;
    }>(`/api/signals?date=${encodeURIComponent(date)}`),
  // DS-DEV-075：涨停池（只读，stock_limit_up 实际字段）
  limitUp: (date = '') =>
    get<{
      trade_date: string | null; count: number;
      items: { code: string; trade_date: string; board: string | null; is_st: number | null; pct_chg: number | null; limit_pct: number | null; prev_close: number | null; close: number | null; lianban: number | null }[];
      verification_status: string;
    }>(`/api/limit-up?date=${encodeURIComponent(date)}`),
  // DS-DEV-075：炸板池（只读，stock_zhaaban 实际字段）
  zhaban: (date = '') =>
    get<{
      trade_date: string | null; count: number;
      items: { code: string; trade_date: string; board: string | null; pct_chg: number | null; limit_pct: number | null }[];
      verification_status: string;
    }>(`/api/zhaban?date=${encodeURIComponent(date)}`),
  // DS-DEV-071：财务 tab（一致预期 EPS 摘要，只读；无数据空态禁 mock）
  finance: (code: string) =>
    get<{
      code: string;
      consensus: {
        year: string;
        institution_cnt: number;
        eps_min: number | null;
        eps_mean: number | null;
        eps_max: number | null;
        eps_industry_avg: number | null;
        source: string | null;
        as_of: string | null;
        fetch_date: string | null;
      }[];
      verification_status: string;
    }>(`/api/finance?code=${encodeURIComponent(code)}`),
  // DS-DEV-072：导航注册表 MODULES（后端返回唯一可信来源，前端禁写死——附件 §6 红线2）
  navModules: () =>
    get<{
      modules: {
        key: string;
        title: string;
        desc: string;
        subs: { key: string; label: string }[];
      }[];
      verification_status: string;
    }>('/api/nav/modules'),
  marketJudgement: () => get<MarketJudgementResp>('/api/market/judgement'),
  backtestConfig: (runId?: string) =>
    get<BacktestConfigResp>(`/api/backtest/config${runId ? `?run_id=${encodeURIComponent(runId)}` : ''}`),
  backtestEquity: (runId: string) => get<BacktestEquityResp>(`/api/backtest/equity?run_id=${encodeURIComponent(runId)}`),
  backtestTrades: (runId: string) => get<BacktestTradesResp>(`/api/backtest/trades?run_id=${encodeURIComponent(runId)}`),
  backtestUnfilled: (runId: string) => get<BacktestUnfilledResp>(`/api/backtest/unfilled?run_id=${encodeURIComponent(runId)}`),
  backtestReplay: (runId: string) => get<BacktestReplayResp>(`/api/backtest/replay?run_id=${encodeURIComponent(runId)}`),
  // DS-DEV-067：基准指数日线（index_benchmark 只读，基准叠加用）
  indexBenchmark: (code: string) =>
    get<{ kline: { trade_date: string; close: number }[]; verification_status: string }>(
      `/api/index-benchmark?code=${encodeURIComponent(code)}`,
    ),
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
  // DS-DEV-065：server 返回含 run_id 列（SELECT *），类型补声明供 X-6 下钻取数
  run_id?: string;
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
