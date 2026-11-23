/** 第一批盘后 MVP 前台 · 全部用户可见文案集中于此，便于逐条核对界面信息边界。 */
export const UNVERIFIED = '未验证 · 仅供研究参考';

export const APP_TITLE = 'FusionTrader · 盘后研究工作台';
export const LINE_LABEL = '系统线 · 盘后单管线';

export const GLOBAL_CAPTION =
  '本页所有内容与数值均未经严格验证，不构成任何操作依据，仅供研究参考。';

export const TABS: { key: string; label: string }[] = [
  { key: 'universe', label: '成分股列表' },
  { key: 'postclose', label: '盘后选股 / 盯盘' },
  { key: 'advice', label: '操作建议（研究参考占位）' },
  { key: 'sim', label: '模拟成交回填' },
  { key: 'review', label: '复盘盈亏' },
  { key: 's14', label: 'S14 自动模拟' },
  { key: 'panorama', label: '标的全景' },
];

export const UNIVERSE = {
  title: '成分股列表',
  desc: '只读展示当前股票池成分。数据来自盘后快照，不含任何结论。',
  distinct: '股票池累计去重代码数',
  period: '本调仓期成分数',
  returned: '本页返回条数',
  term: '调仓期',
  search: '按代码检索',
  colCode: '代码',
  colMv: '筛期流通市值代理',
  colRule: '规则版本',
  colN: '截面样本数',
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
  title: '操作建议（研究参考占位）',
  desc: '占位区 · 本批不输出操作建议',
  body1: '本区当前不提供任何操作建议、方向判断或具体指令。',
  body2: '相关因子与信号尚未严格验证，页面保持留白；此处不展示任何结论性内容。',
  body3: '如需录入一次模拟成交用于复盘，请前往「模拟成交回填」。',
};

export const SIM = {
  title: '模拟成交回填',
  desc: '手动模式：仅回填已发生的模拟成交记录，记录落在独立模拟库，不自动下单。',
  colCode: '代码',
  signalDate: '信号日',
  entryDate: '开仓日',
  exitDate: '平仓日',
  entryPrice: '开仓价',
  exitPrice: '平仓价',
  quantity: '数量（股）',
  cost: '成本',
  plannedPrice: '计划价',
  actualPrice: '实际价',
  status: '执行状态',
  basis: '决策依据',
  submit: '回填一条模拟成交',
  listTitle: '已回填记录',
  colId: '编号',
  colSource: '来源',
  colNet: '单笔盈亏',
  colStatus: '验证状态',
  empty: '暂无模拟成交记录。',
  statuses: ['按提示执行', '改价改量', '未执行'],
};

export const REVIEW = {
  title: '复盘盈亏',
  desc: '盈亏基于独立模拟库中的手动回填记录；本页不展示比率型结论。',
  total: '累计净盈亏（¥）',
  trades: '已回填成交笔数',
  abandoned: '未成交记录笔数',
  curve: '累计净盈亏曲线',
  perTrade: '逐笔盈亏',
  gap: '执行落差分解（现有口径）',
  gapDelay: '延迟成本',
  gapExec: '执行成本',
  gapFixed: '固定成本',
  gapOpp: '机会成本',
  gapTotal: '合计',
  colId: '编号',
  colCode: '代码',
  colGross: '毛盈亏',
  colNet: '净盈亏',
  colCum: '累计净盈亏',
  colStatus: '验证状态',
  empty: '暂无可复盘的模拟成交记录。',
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

export const PANORAMA = {
  title: '标的全景',
  desc: '聚合行情、因子状态、事件、入选依据、执行入口五块信息；纯展示拼接，不造数。',
  boundary: '本页不输出 score/rank/信号方向/买卖指令；不展示 IC/门槛/通过率等研究结论。',
};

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

export const PNL = {
  title: '累计净盈亏',
  desc: '盈亏基于独立模拟库中的手动回填记录。',
};
