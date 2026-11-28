/** 第一批盘后 MVP 前台 · 全部用户可见文案集中于此，便于逐条核对界面信息边界。 */
export const UNVERIFIED = '未验证 · 仅供研究参考';

export const APP_TITLE = 'FusionTrader · 盘后研究工作台';
export const LINE_LABEL = '系统线 · 盘后单管线';

export const GLOBAL_CAPTION =
  '本页所有内容与数值均未经严格验证，不构成任何操作依据，仅供研究参考。';

export const TABS: { key: string; label: string; devOnly?: boolean }[] = [
  // 用户视角 9 大分区（按 InStock 左侧菜单顺序）
  { key: 'today', label: '今日建议' },
  { key: 'universe', label: '标的池' },
  { key: 'advice', label: '操作建议' },
  { key: 'position', label: '我的持仓' },
  { key: 'panorama', label: '标的全景' },
  { key: 'fundflow', label: '资金流/筹码' },
  { key: 'sectorfund', label: '板块/资金' },
  { key: 'watchlist', label: '自选股' },
  { key: 'review', label: '我的复盘' },
  // 开发者模式分区（Ctrl+Shift+D 切换显示）
  { key: 'dev_monitor', label: '候选与持仓监控', devOnly: true },
  { key: 'dev_trade', label: '交易记录', devOnly: true },
  { key: 'dev_quant', label: '策略验证', devOnly: true },
  { key: 'dev_s14', label: 'S14 自动模拟', devOnly: true },
  { key: 'dev_postclose', label: '盘后选股 / 盯盘', devOnly: true },
];

// ========== 用户视角 9 大分区 ==========

export const TODAY = {
  title: '今日建议',
  desc: '系统基于盘后数据给出的买入建议，仅供参考，不构成操作依据。',
  empty: '暂无今日建议，请点击「运行盘后计算」生成。',
  runButton: '运行盘后计算',
  term: '调仓期',
  colCode: '代码',
  colName: '名称',
  colSignal: '建议',
  colPrice: '建议价',
  colStop: '止损',
  colTarget: '目标',
  colReason: '理由',
  colStatus: '状态',
};

export const UNIVERSE = {
  title: '标的池',
  desc: '按市值区间 [30亿,200亿] 筛选的候选标的，可加入自选。',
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

// ========== 开发者模式分区（保留原有技术页文案） ==========

export const MONITOR = {
  title: '候选与持仓监控',
  desc: '左侧候选股（未持仓）只能观望/回避/等买点；右侧持仓股按规则给加仓/减仓/止损/持有。',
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

export const FOOTER = '盘后单管线 · 手动模式 · 仅供研究参考';