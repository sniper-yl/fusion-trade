/** 第一批盘后 MVP 前台 · 全部用户可见文案集中于此，便于逐条核对界面信息边界。 */
export const UNVERIFIED = '未验证 · 仅供研究参考';
export const DEMO_TAG = '演示数据';

export const GLOBAL_CAPTION =
  '本页所有内容与数值均未经严格验证，不构成任何操作依据，仅供研究参考。';

export const FOOTER_CAPTION =
  '本页排序与展示不构成买入依据；回测区间：OOS 封存日后为样本外封存区，数字仅供参考。';

// DS-DEV-039 X-11：OOS 边界唯一源常量（唯一出处，页面一律引用；不再散落日期字面量）
// 值来自 backtest run s3_threshold 的 oos 封存日（已验收基线，改必须同步后端 run 配置）
export const OOS_SEAL_DATE = '2026-11-06';

export const TABS: { key: string; label: string; devOnly?: boolean }[] = [
  // 用户视角 4 大页签（FreqUI 骨架顺序；X-4：首签「市场」，一级导航单套在 TopBar）
  { key: 'dashboard', label: '市场' },
  { key: 'watch', label: '盯盘' },
  { key: 'backtest', label: '回测' },
  { key: 'data', label: '数据' },
  // 开发者模式分区（Ctrl+Shift+D 切换显示）
  { key: 'dev_monitor', label: '候选与持仓监控', devOnly: true },
  { key: 'dev_trade', label: '交易记录', devOnly: true },
  { key: 'dev_quant', label: '策略验证', devOnly: true },
  { key: 'dev_s14', label: 'S14 自动模拟', devOnly: true },
  { key: 'dev_postclose', label: '盘后选股 / 盯盘', devOnly: true },
];

// R-1 / B-1（DS-DEV-035）：滞后提示与标题清理
// 当 data_date_lag > 0 时：显示最近一次选股；今日标题改为中性；空态改写
// 当 data_date_lag = 0 时：保持「今日」标题（不误伤正常态）

export const TODAY = {
  // lag>0 时显示的标题（已改写，中性表述）
  // DS-DEV-039 X-18（QA-156）：原 todayCaption 带 MM-DD/N 占位符且从不替换 → 删该 key；
  // 滞后提示统一由 WatchView 运行时拼真值（data_date/lag）渲染，copy.ts 不再存模板串。
  todayTitle: '选股结果',
  todayEmpty: '暂无选股结果，请点击「运行盘后计算」生成',

  // lag=0 时恢复的标题（不误伤正常态）
  todayTitle0: '今日选股',
  todayCaption0: '今日研判',
  todayEmpty0: '暂无今日建议，请点击「运行盘后计算」生成',
};

// ========== 1. 大盘研判页 ==========

export const APP_TITLE = 'FusionTrader · 盘后研究工作台';
export const LINE_LABEL = '系统线 · 盘后单管线';

export const DASHBOARD = {
  title: '大盘研判',
  desc: '全市场行情概览与当日研判结论',
  // 指数卡
  indexTitle: '核心指数',
  indexCaption: '仅 3 实源（沪深300/中证500/中证1000）；中证2000/北证50 无源不展示',
  indexEmpty: '数据源就绪后启用',
  // 市场宽度
  breadthTitle: '市场宽度',
  breadthUp: '上涨',
  breadthFlat: '平盘',
  breadthDown: '下跌',
  breadthLimitUp: '涨停',
  breadthLimitDown: '跌停',
  breadthBomb: '炸板',
  breadthLianban: '连板',
  breadthMaxBoard: '最高连板',
  breadthPrevLimitPerf: '昨日涨停表现',
  breadthVolume: '两市成交额',
  breadthAmtChg: '较前日',
  breadthLianbanRate: '连板率',
  // 量能
  volumeTitle: '量能分析',
  volumeTurnover: '成交额',
  volumeChg: '增减',
  volumeRatio: '量能比',
  volumeIntraday: '分时量能',
  // 今日研判
  judgementTitle: '今日研判',
  judgementStage: '情绪周期阶段',
  judgementBasis: '数据事实依据',
  judgementRisk: '风险触发条件',
  judgementCaption: '仅 stage/basis/risk 上页；position_advice/allow_action/forbid_action 端点排除',
  // DS-DEV-063：两类空态（非交易日 / 交易日研判未生成）
  judgementNonTradingDay: (d: string, lastData: string) =>
    `今日非交易日（${d}），最近数据截至 ${lastData}`,
  judgementNotGenerated: '今日研判未生成（盘后计算未运行或数据未就绪）',
  runPostclose: '运行盘后计算',
};

// ========== 2. 盯盘页 ==========

export const WATCH = {
  title: '盯盘',
  desc: '今日选股 + 个股 K线 + 研判 + 持仓成交',
  // 左栏今日选股
  todayTitle: '今日选股',
  todayCaption: '今日选股结果，仅供研究参考',
  todayEmpty: '暂无今日建议，请点击「运行盘后计算」生成',
  colCode: '代码',
  colName: '名称',
  colSignal: '信号',
  colConfidence: '置信度',
  colChg: '涨跌幅',
  colTrigger: '触发因子',
  colSuggest: '建议',
  // K线
  klineTitle: 'K线分析',
  klineResolution: '周期',
  klineMA5: 'MA5',
  klineMA20: 'MA20',
  klineMA60: 'MA60',
  klineCrosshair: '十字光标',
  klinePriceBasis: '价格基准：apply_hfq 单点（前复权）',
  // 个股研判（技术面条件命中，§四.3 判据写死）
  analysisTitle: '个股研判',
  analysisCaption: '技术面条件命中 · 现算自行情 · 非选股依据 · 不构成操作建议',
  analysisEmpty: '点击左侧标的查看研判',
  analysisMA5: 'MA5',
  analysisMA20: 'MA20',
  analysisVolRatio: '量比',
  analysisPattern: '当日形态',
  analysisSupport: '支撑位',
  analysisResistance: '压力位',
  analysisHit: '命中条件',
  // 右栏持仓/成交/盈亏
  positionTitle: '持仓',
  positionCols: ['代码', '名称', '持仓', '成本', '现价', '浮盈亏', '盈亏%', '止损', '操作'],
  tradeTitle: '成交',
  pnlTitle: '盈亏分析',
  pnlWinRate: '胜率',
  pnlAvgR: '平均 R',
  pnlMaxDD: '最大回撤',
  // 持仓表列
  colQty: '持仓',
  colCost: '成本',
  colPrice: '现价',
  colPnl: '浮盈亏',
  colPnlPct: '盈亏%',
  colStop: '止损',
  colAction: '操作',
  // 手工录入弹窗
  modalTitleOpen: '录入开仓',
  modalTitleClose: '成交回填',
  modalConfirm: '需显式勾选 confirm=true 防误触',
};

// ========== 3. 回测页 ==========

export const BACKTEST = {
  title: '回测',
  desc: '事实台账版（仅统计事实，禁结论/参数优化）',
  // 配置条 + 指标卡
  configTitle: '回测配置',
  configStrategy: '策略',
  configParams: '参数',
  configPeriod: '区间',
  configCapital: '初始资金',
  configSlippage: '滑点',
  configCommission: '佣金',
  // 指标卡
  kpiTotalReturn: '总收益',
  kpiAnnualReturn: '年化收益',
  kpiMaxDD: '最大回撤',
  kpiSharpe: '夏普',
  kpiWinRate: '胜率',
  kpiTrades: '交易笔数',
  kpiUnfilled: '未成交',
  oosSeal: `OOS 封存：${OOS_SEAL_DATE} 后为样本外封存区，数字仅供参考`,
  // 净值与回撤图
  equityTitle: '净值与回撤',
  equityOOSCaption: `灰色区间为样本外封存区（${OOS_SEAL_DATE} 后）`,
  // 子页
  tabTrades: '成交明细',
  tabUnfilled: '未成交与放弃',
  tabParamOpt: '参数优化',
  tabReplay: '实盘反哺',
  paramOptEmpty: '参数优化属研究结论，见验证引擎后台',
  // 成交明细列
  tradeCols: ['代码', '方向', '开仓日', '平仓日', '开仓价', '平仓价', '股数', '盈亏', '收益率', 'MAE', 'MFE', '持仓天数', '离场原因'],
  unfilledCols: ['信号日', '信号类型', '未成交原因'],
  abandonedCols: ['放弃原因', '后续 5d 收益', '后续 10d 收益', '机会成本'],
  replayCols: ['回测胜率', '实盘胜率', '回测均值', '实盘均值'],
  // 策略演进
  iterTitle: '策略演进',
  iterEmpty: '暂无迭代记录',
};

// ========== 4. 数据页 ==========

export const DATA = {
  title: '数据',
  desc: '数据资产总览 + 同步/入库两按钮 + 执行留痕',
  // 资产总览
  assetsTitle: '数据资产总览',
  assetsCols: ['名称', '类别', '覆盖起', '覆盖止', '频率', '质量状态', '备注'],
  // 同步按钮
  syncTitle: '同步（Windows → Ubuntu）',
  syncCopy: '复制命令',
  syncStatus: '状态查询',
  syncCaption: '复制后在 Windows 侧 PowerShell 执行；不建跨机通道',
  // 入库按钮
  ingestTitle: '入库（Ubuntu 本机）',
  ingestDataset: '数据集',
  ingestHQCache: 'hq_cache（独立项）',
  ingestVipdoc: 'vipdoc（日线）',
  ingestMinline: 'minline（分钟线）',
  ingestXdxr: 'xdxr（除权除息）',
  ingestCaption: '按数据集分流调用对应脚本；六步状态条逐格变色',
  // 执行留痕
  etlTitle: '执行留痕',
  etlCols: ['时间', '动作', '数据集', '模式', '文件数', '字节', '状态', '详情'],
  etlCaption: '仅操作区展示，非历史运维面板',
  // 禁用
  bannedNotice: 'ETL 状态、质量台账已移出页面（裁定 §三）',
};

// ========== 开发者模式 ==========

export const DEV = {
  title: '开发者模式',
  toggleTip: 'Ctrl+Shift+D 切换',
  enabledTip: '开发者模式已开启，左侧菜单显示全部技术页面',
  disabledTip: '用户模式',
};

// ========== 复用既有组件的文案（开发者模式保留） ==========

// 保留原有文案常量供开发者模式组件使用
export const UNIVERSE = {
  title: '成分股列表',
  desc: '只读展示当前股票池成分。数据来自盘后快照，不含任何结论。',
  distinct: '股票池累计去重代码数',
  period: '本调仓期成分数',
  returned: '本页返回条数',
  term: '调仓期',
  search: '按代码/名称检索',
  colCode: '代码',
  colName: '名称',
  colMv: '流通市值',
  colChange: '涨跌幅',
  colInAdvice: '今日建议',
  colStatus: '验证状态',
};

export const POSTCLOSE = {
  title: '盘后选股 / 盯盘',
  desc: '基于已就绪的盘后数据，只读运行一次现有计算模块，展示参与计算的标的与原始因子值快照。',
  boundary: '本页仅展示标的清单与原始数值，不含任何结论性内容。',
  runButton: '运行一次盘后计算',
  running: '计算中…',
  nCodes: '参与标的数',
  term: '调仓期',
  runId: '运行标识',
  asof: '数据截止日',
  nFactors: '因子项数',
  internalRecords: '模块内部记录条数',
  weights: '权重口径',
  colCode: '代码',
  colAsOf: '数据截止日',
  colFactors: '原始因子值（节选）',
  colStatus: '验证状态',
  watchTitle: '盯盘 · 前复权收盘价',
  watchCaption: '仅展示历史价格曲线，不含判断。',
  empty: '尚未运行。点击上方按钮执行一次盘后计算。',
};

export const ADVICE = {
  title: '操作建议',
  desc: '当前持仓的操作指引：加仓 / 减仓 / 止损 / 持有。',
  empty: '暂无操作建议。',
  colCode: '代码',
  colName: '名称',
  colAction: '建议动作',
  colPrice: '建议价',
  colStop: '止损',
  colTarget: '目标',
  colConfidence: '置信度',
  colReason: '理由',
  colStatus: '状态',
};

export const POSITION = {
  title: '我的持仓',
  desc: '实时浮盈亏、止损价、补仓建议；可点击「录入成交」回填实单。',
  empty: '暂无持仓。点击右上角「加自选」或从「今日建议」买入。',
  colCode: '代码',
  colName: '名称',
  colQty: '持仓数',
  colCost: '成本价',
  colPrice: '现价',
  colPnl: '浮盈亏',
  colPnlPct: '盈亏%',
  colStop: '止损价',
  colAdvice: '补仓建议',
  colAction: '操作',
  statuses: ['按提示执行', '改价改量', '未执行'],
};

export const PANORAMA = {
  title: '标的全景',
  desc: 'K线形态 + 关键形态标记 + 一句话解读，不展示因子卡片/执行入口。',
  boundary: '本页不输出 score/rank/信号方向/买卖指令；不展示 IC/门槛/通过率等研究结论。',
  colPattern: '形态',
  colDate: '日期',
  colSignal: '信号',
  colReason: '解读',
};

export const FUNDFLOW = {
  title: '资金流/筹码',
  desc: '主力/大单净流入、筹码峰分布，仅展示结果图，不展示原始计算细节。',
  empty: '暂无资金流数据。',
  tabMain: '主力资金',
  tabChip: '筹码分布',
};

export const SECTORFUND = {
  title: '板块/资金',
  desc: '行业涨跌幅、主力资金流向、概念热度。',
  empty: '暂无板块资金数据。',
  colSector: '板块',
  colChange: '涨跌幅',
  colNetIn: '主力净流入',
  colHot: '热度',
};

export const WATCHLIST = {
  title: '自选股',
  desc: '我的关注列表：实时行情、浮盈亏、建议状态。',
  empty: '暂无自选股。在「标的池」或「标的全景」点击星标添加。',
  colCode: '代码',
  colName: '名称',
  colPrice: '现价',
  colChange: '涨跌幅',
  colPnl: '浮盈亏',
  colInAdvice: '今日建议',
  colAction: '操作',
};

export const REVIEW = {
  title: '我的复盘',
  desc: '总盈亏、胜率、平均 R、最大回撤、最近 10 笔交易，不展示 IS 四分解技术表格。',
  empty: '暂无可复盘的交易记录。',
  total: '累计净盈亏（¥）',
  winRate: '胜率',
  avgR: '平均 R',
  maxDD: '最大回撤',
  trades: '交易笔数',
  colCode: '代码',
  colEntry: '开仓',
  colExit: '平仓',
  colDir: '方向',
  colR: 'R 倍数',
  colPnl: '盈亏',
  colStatus: '状态',
};

export const MONITOR = {
  title: '候选与持仓监控',
  desc: '左侧候选股（未持仓）为条件命中事实；右侧持仓股为持仓事实，不给加减仓建议。',
  candTitle: '候选股（未持仓）',
  posTitle: '持仓股（已买入）',
  colCode: '代码',
  colName: '名称',
  colTrigger: '触发条件',
  colPrice: '现价',
  colCost: '成本',
  colPnl: '浮动盈亏',
  colAdvice: '建议',
};

export const TRADE = {
  title: '交易记录',
  desc: '每一笔都记录「什么时候买、买了多少、为什么买；什么时候卖、卖了多少、为什么卖」。',
  colId: '编号',
  colCode: '代码',
  colAction: '动作',
  colDate: '日期',
  colPrice: '成交价',
  colQty: '数量',
  colAmt: '金额',
  colBasis: '为什么这么做',
  colStatus: '状态',
};

export const QUANT = {
  title: '策略验证（后台）',
  desc: '验证选股方法靠不靠谱。普通用户只看三态结论；专业指标收在专业视图里。',
  hint: '当前状态：验证闸口（gate1）未放行，因此没有任何一个因子被判定为「可用」。',
};

export const S14 = {
  title: 'S14 自动模拟成交',
  desc: '系统线第二批：触发一次盘后只读计算，并自动生成模拟成交（落在独立模拟库，仅作研究参考占位）。',
  boundary: '本页只触发模拟成交自动生成，不展示任何方向判断、达标结论或有效性指标；不写生产库。',
  runButton: '触发一次自动运行',
  running: '运行中…',
  nCodes: '参与标的数',
  term: '调仓期',
  runId: '运行标识',
  threeState: '模拟成交三态（研究参考）',
  filled: '成交（真实行情 entry/exit）',
  holding: '持仓（仅 entry，数据边界内）',
  abandoned: '放弃（无复权收盘价）',
  source: '数据落库',
  colStatus: '验证状态',
  empty: '尚未运行。点击上方按钮触发一次自动模拟。',
  runsTitle: '已生成模拟运行留证',
};

export const FOOTER = '盘后单管线 · 手动模式 · 仅供研究参考';

// ========== R-D (DS-DEV-030 续令②) 空态引导文案（统一收录，禁 mock） ==========
export const EMPTY_GUIDE = {
  notSynced: '暂无数据 · 可点击「同步数据」同步后查看',
  comingSoon: '功能就绪中',
  noSource: '暂无数据源',
  noWatchlist: '暂无自选股 · 在标的池或标的全景中添加',
};
