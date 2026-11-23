export const UNVERIFIED = '未验证 · 仅供研究参考';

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
