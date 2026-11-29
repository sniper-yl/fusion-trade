// 核心类型定义 - 单一事实来源
// 所有共享状态的类型定义，严禁 any

// ============ 基础类型 ============

export type DrawerTab = 'chart' | 'quote' | 'news' | 'finance' | 'advice' | 'trade';

export type LayoutMode = 'full' | 'sidebar-collapsed' | 'mobile';

export type AlertLevel = 'red' | 'orange' | 'yellow' | 'blue';

export type SignalType = 'buy' | 'hold' | 'watch' | 'sell';

export type ExecutionStatus = '按提示执行' | '改价改量' | '未执行';

export type TradeDirection = 'buy' | 'sell';

export type MarketStage = '启动期' | '上涨期' | '震荡期' | '回调期' | '退潮期';

// ============ 基础数据结构 ============

export interface KlineItem {
  trade_date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface QuoteSnapshot {
  code: string;
  name: string;
  price: number;
  change: number;
  changePct: number;
  volume: number;
  amount: number;
  open: number;
  high: number;
  low: number;
  preClose: number;
  timestamp: number;
}

export interface WatchItem {
  code: string;
  name: string;
  signal: SignalType;
  tag: string;
  price: number;
  changePct: number;
  group?: string;
}

export interface WatchResp {
  code: string;
  name: string;
  series: Array<{
    trade_date: string;
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
  }>;
  factorContributions?: Record<string, number>;
  factorLibraryStatus?: string;
}

export interface PanoramaResp {
  code: string;
  name: string;
  kline: Array<{
    trade_date: string;
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
  }>;
  basis: string[];
  factors: Record<string, number>;
}

export interface QuoteSnapshot {
  code: string;
  price: number;
  change: number;
  changePct: number;
  volume: number;
  amount: number;
  open: number;
  high: number;
  low: number;
  preClose: number;
  timestamp: number;
}

export interface SignalItem {
  code: string;
  name: string;
  signalType: SignalType;
  confidence: number;
  plannedPrice: number;
  stopLoss: number;
  targetPrice: number;
  decisionBasis: string;
  triggerFactor: string;
  positionSuggestion: number;
}

export interface TradeItem {
  id: number;
  date: string;
  code: string;
  name: string;
  direction: TradeDirection;
  entryPrice: number;
  exitPrice: number;
  quantity: number;
  cost: number;
  plannedPrice: number;
  stopLoss: number;
  targetPrice: number;
  decisionBasis: string;
  setupTag: string;
  executionStatus: ExecutionStatus;
  violationFlag: boolean;
  source: string;
  createdAt: string;
  // 计算字段
  holdingDays?: number;
  floatPnl?: number;
  floatPnlPct?: number;
  realizedPnl?: number;
}

export interface PortfolioSnapshot {
  totalValue: number;
  floatPnl: number;
  floatPnlPct: number;
  realizedPnl: number;
  totalCost: number;
  positions: Array<{
    code: string;
    name: string;
    quantity: number;
    costPrice: number;
    currentPrice: number;
    marketValue: number;
    floatPnl: number;
    floatPnlPct: number;
    weight: number;
    daysHeld: number;
    stopLoss: number;
    targetPrice: number;
  }>;
}

export interface TradeLogResp {
  count: number;
  items: TradeItem[];
  verificationStatus: string;
}

export interface ReviewResp {
  totalNetPnl: number;
  nTrades: number;
  nAbandoned: number;
  executionGap: {
    delayCost: number;
    executionCost: number;
    fixedCost: number;
    opportunityCost: number;
    totalIs: number;
  };
  perTrade: TradeItem[];
}

export interface BacktestConfig {
  strategy: string;
  pool: string;
  startDate: string;
  endDate: string;
  initialCapital: number;
  commission: string;
  stampTax: string;
  slippage: string;
}

export interface BacktestResult {
  strategy: string;
  codes: string;
  startDate: string;
  endDate: string;
  initialCapital: number;
  finalEquity: number;
  totalReturn: number;
  annualReturn: number;
  maxDrawdown: number;
  sharpe: number;
  winRate: number;
  nTrades: number;
  nUnfilled: number;
  slippage: string;
  commission: string;
}

export interface BacktestTrade {
  code: string;
  name: string;
  direction: string;
  entryDate: string;
  exitDate: string;
  entryPrice: number;
  exitPrice: number;
  shares: number;
  pnl: number;
  return: number;
  mae: number;
  mfe: number;
  holdingDays: number;
  exitReason: string;
}

export interface BacktestUnfilled {
  code: string;
  name: string;
  signalDate: string;
  signalType: string;
  reason: string;
}

export interface AbandonedTrade {
  code: string;
  name: string;
  signalDate: string;
  signalType: string;
  reasonAbandoned: string;
  r5: number;
  r10: number;
}

// ============ 消息/告警 ============

export interface Message {
  id: string;
  timestamp: number;
  level: 'red' | 'orange' | 'yellow' | 'blue';
  title: string;
  content: string;
  code?: string;
  read: boolean;
  source: string;
}

export interface AlertItem {
  id: string;
  level: 'red' | 'orange' | 'yellow' | 'blue';
  title: string;
  message: string;
  code?: string;
  timestamp: number;
  acknowledged: boolean;
}

// ============ 市场研判 ============

export interface MarketJudgement {
  tradeDate: string;
  stage: string;
  basis: string;
  risk: string;
  positionAdvice?: string;
  allowAction?: string;
  forbidAction?: string;
  createdAt: string;
  source: string;
}

export interface MarketBreadth {
  up: number;
  flat: number;
  down: number;
  limitUp: number;
  limitDown: number;
  bombRate: number;
  prevLimitPerf: number;
  maxBoard: number;
}

export interface VolumeStats {
  total: number;
  prev: number;
  ratio: number;
  cyb: number;
}

export interface MarketJudgementResp {
  tradeDate: string;
  stage: string;
  basis: string;
  risk: string;
  positionAdvice?: string;
  allowAction?: string;
  forbidAction?: string;
}

export interface IndexCard {
  code: string;
  name: string;
  value: number;
  change: number;
  changePct: number;
}

// ============ 回测 ============

export interface BacktestConfig {
  strategy: string;
  pool: string;
  startDate: string;
  endDate: string;
  initialCapital: number;
  commission: string;
  stampTax: string;
  slippage: string;
}

export interface BacktestResult {
  strategy: string;
  codes: string;
  startDate: string;
  endDate: string;
  initialCapital: number;
  finalEquity: number;
  totalReturn: number;
  annualReturn: number;
  maxDrawdown: number;
  sharpe: number;
  winRate: number;
  nTrades: number;
  nUnfilled: number;
  slippage: string;
  commission: string;
}

export interface BacktestEquityPoint {
  runId: string;
  d: string;
  equity: number;
}

export interface BacktestTrade {
  code: string;
  name: string;
  direction: string;
  entryDate: string;
  exitDate: string;
  entryPrice: number;
  exitPrice: number;
  shares: number;
  pnl: number;
  return: number;
  mae: number;
  mfe: number;
  holdingDays: number;
  exitReason: string;
}

export interface BacktestUnfilled {
  code: string;
  name: string;
  signalDate: string;
  signalType: string;
  reason: string;
}

export interface AbandonedTrade {
  code: string;
  name: string;
  signalDate: string;
  signalType: string;
  reasonAbandoned: string;
  r5: number;
  r10: number;
}

// ============ 数据页 ============

export interface DataAsset {
  name: string;
  kind: string;
  coverStart: string;
  coverEnd: string;
  frequency: string;
  qualityStatus: string;
  notes: string;
}

export interface EtlStateItem {
  task: string;
  lastCode: string;
  updatedAt: string;
  note: string;
}

export interface QualityLedgerItem {
  code: string;
  date: string;
  issue: string;
  sample: string;
  ts: string;
  resolved: string;
}

export interface EtlRunLog {
  ts: string;
  action: string;
  dataset: string;
  mode: string;
  files: number;
  bytes: number;
  status: string;
  detail: string;
}

// ============ 数据页操作 ============

export interface SyncDataset {
  value: string;
  label: string;
}

export interface IngestDataset {
  value: string;
  label: string;
}

// ============ UI 状态 ============

// DrawerTab/LayoutMode 已在文件顶部定义（line 6/8）

export interface AlertItem {
  id: string;
  level: 'red' | 'orange' | 'yellow' | 'blue';
  title: string;
  message: string;
  code?: string;
  timestamp: number;
  acknowledged: boolean;
}

export interface MessageItem {
  id: string;
  timestamp: number;
  level: 'red' | 'orange' | 'yellow' | 'blue';
  title: string;
  content: string;
  code?: string;
  read: boolean;
  source: string;
}

// ============ 交易相关 ============

export interface TradeConfirmPayload {
  code: string;
  signalDate: string;
  entryDate: string;
  exitDate: string;
  direction: 'buy' | 'sell';
  entryPrice: number;
  quantity: number;
  plannedPrice?: number;
  stopLoss?: number;
  targetPrice?: number;
  decisionBasis: string;
  setupTag: string;
  executionStatus: ExecutionStatus;
  confirm: boolean;
}

export interface TradeConfirmResp {
  id: number;
  record: any;
}

export interface TradeConfirmPayload {
  action: 'open' | 'close';
  code: string;
  name: string;
  direction: 'buy' | 'sell';
  price: number;
  quantity: number;
  plannedPrice?: number;
  stopLoss?: number;
  targetPrice?: number;
  decisionBasis: string;
  setupTag: string;
  executionStatus: ExecutionStatus;
  confirm: boolean;
}

export interface TradeFormData {
  code: string;
  name: string;
  direction: 'buy' | 'sell';
  price: number;
  quantity: number;
  plannedPrice?: number;
  stopLoss?: number;
  targetPrice?: number;
  decisionBasis: string;
  setupTag: string;
  executionStatus: ExecutionStatus;
  confirm: boolean;
}

// ============ 图表相关 ============

export type Resolution = '1d' | '5d' | '1w' | '1m';

export interface ChartProps {
  code?: string;
  klineData?: Array<{
    trade_date: string;
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
  }>;
  height?: number;
  width?: string;
  onCodeChange?: (code: string) => void;
  availableCodes?: string[];
  resolution?: string;
  onResolutionChange?: (res: string) => void;
}

// ============ 消息流 ============

export interface MessageItem {
  id: string;
  timestamp: number;
  level: 'red' | 'orange' | 'yellow' | 'blue';
  title: string;
  content: string;
  code?: string;
  read: boolean;
  source: string;
}

export interface AlertItem {
  id: string;
  level: 'red' | 'orange' | 'yellow' | 'blue';
  title: string;
  message: string;
  code?: string;
  timestamp: number;
  acknowledged: boolean;
}

// ============ 数据页相关 ============

export interface DataAsset {
  name: string;
  kind: string;
  coverStart: string;
  coverEnd: string;
  frequency: string;
  qualityStatus: string;
  notes: string;
}

export interface EtlStateItem {
  task: string;
  lastCode: string;
  updatedAt: string;
  note: string;
}

export interface QualityLedgerItem {
  code: string;
  date: string;
  issue: string;
  sample: string;
  ts: string;
  resolved: string;
}

export interface EtlRunLog {
  ts: string;
  action: string;
  dataset: string;
  mode: string;
  files: number;
  bytes: number;
  status: string;
  detail: string;
}

export interface SyncDataset {
  value: string;
  label: string;
}

export interface IngestDataset {
  value: string;
  label: string;
}

// ============ 回测相关 ============

export interface BacktestConfig {
  strategy: string;
  pool: string;
  startDate: string;
  endDate: string;
  initialCapital: number;
  commission: string;
  stampTax: string;
  slippage: string;
}

export interface BacktestResult {
  strategy: string;
  codes: string;
  startDate: string;
  endDate: string;
  initialCapital: number;
  finalEquity: number;
  totalReturn: number;
  annualReturn: number;
  maxDrawdown: number;
  sharpe: number;
  winRate: number;
  nTrades: number;
  nUnfilled: number;
  slippage: string;
  commission: string;
}

export interface BacktestResult {
  strategy: string;
  codes: string;
  startDate: string;
  endDate: string;
  initialCapital: number;
  finalEquity: number;
  totalReturn: number;
  annualReturn: number;
  maxDrawdown: number;
  sharpe: number;
  winRate: number;
  nTrades: number;
  nUnfilled: number;
  slippage: string;
  commission: string;
}

export interface BacktestEquityPoint {
  runId: string;
  d: string;
  equity: number;
}

export interface BacktestTrade {
  code: string;
  name: string;
  direction: string;
  entryDate: string;
  exitDate: string;
  entryPrice: number;
  exitPrice: number;
  shares: number;
  pnl: number;
  return: number;
  mae: number;
  mfe: number;
  holdingDays: number;
  exitReason: string;
}

export interface BacktestUnfilled {
  code: string;
  name: string;
  signalDate: string;
  signalType: string;
  reason: string;
}

export interface AbandonedTrade {
  code: string;
  name: string;
  signalDate: string;
  signalType: string;
  reasonAbandoned: string;
  r5: number;
  r10: number;
}

// ============ 回测详情 ============

export interface BacktestConfig {
  strategy: string;
  pool: string;
  startDate: string;
  endDate: string;
  initialCapital: number;
  commission: string;
  stampTax: string;
  slippage: string;
}

export interface BacktestResult {
  strategy: string;
  codes: string;
  startDate: string;
  endDate: string;
  initialCapital: number;
  finalEquity: number;
  totalReturn: number;
  annualReturn: number;
  maxDrawdown: number;
  sharpe: number;
  winRate: number;
  nTrades: number;
  nUnfilled: number;
  slippage: string;
  commission: string;
}

export interface BacktestEquityPoint {
  runId: string;
  d: string;
  equity: number;
}

export interface BacktestTrade {
  code: string;
  name: string;
  direction: string;
  entryDate: string;
  exitDate: string;
  entryPrice: number;
  exitPrice: number;
  shares: number;
  pnl: number;
  return: number;
  mae: number;
  mfe: number;
  holdingDays: number;
  exitReason: string;
}

export interface BacktestUnfilled {
  code: string;
  name: string;
  signalDate: string;
  signalType: string;
  reason: string;
}

export interface AbandonedTrade {
  code: string;
  name: string;
  signalDate: string;
  signalType: string;
  reasonAbandoned: string;
  r5: number;
  r10: number;
}