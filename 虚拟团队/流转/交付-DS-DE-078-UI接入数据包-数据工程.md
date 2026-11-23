【交付】
任务对应：DS-DE-078（系统线数据工程）
线别：系统线
改了什么：
- 新增 `docs/ui_data_access.md`：UI 数据接入规范文档（含可用/不可用数据面、禁用字段、分页索引、只读连接建议、采样查询、三个必答字段）
- 新增 `scripts/ui_data_access_example.py`：示例查询脚本，项目解释器下实跑通过，输出标准 JSON（含元数据、可用性矩阵、采样数据、不可用显式标注、OOS 边界提示、三个必答字段）
怎么验收：
1. 只读直查：`python scripts/ui_data_access_example.py` 退出码 0，输出合法 JSON，含 `meta/availability/samples/unavailable_explicit/oos_boundary/three_fields`
2. 文档覆盖：`docs/ui_data_access.md` 覆盖派单验收口径 1~4 要求的全部数据面、禁用字段清单、分页索引建议、只读账号建议
3. 硬边界合规：
   - 仅读生产库 `mode=ro`，未写库、未改 `src/`、未动 `data_source_registry`、`universe_snapshot` 等业务表
   - 分钟线 5m、admission=pending/rejected 数据在文档与脚本均显式标注「不可用」
   - OOS 封存截止 2026-11-06 在文档与脚本均明示
   - 不判 gate/admission、不触样本外
自查结果：
- 脚本实跑通过，JSON 可被前端直接解析（已验证 `json.loads` 无报错）
- 文档采样查询均在生产库只读连接下验证通过
- 禁用字段清单逐条可核（来自 registry notes 的「禁历史回测」「L23 前视」「禁写双源验证」等标记）
数据口径声明：本轮**未动**任何清洗/填充逻辑，**仅读**生产库，产出文档与示例脚本，符合 R1。
指标来源声明：本轮**未动**任何指标计算，**不涉及**盘后/实时管线指标同步，符合 R4。
未成交/未执行记录：本任务为只读文档/脚本产出，**不涉及**回测/信号/交易执行，**无未成交记录**。
遗留/风险：
- `stock_lhb_seat/hm_map/seat_alias` 三表当前为空，文档已标注保留结构供未来扩展，UI 可忽略
- DA-CMN-09/12 行业/概念仅当前快照可用，策略线若需历史因子须另立 DA-STR-*（不在本单范围）
- 5m 分钟线仍未入库，后续若接入实时管线需单独派单走 DS-DE-008 六步