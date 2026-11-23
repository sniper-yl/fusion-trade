# 派单 · DS-DE-078 · UI 接入数据包（数据工程）

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。

【派单】
任务：产出 FusionTrader 前端/UI 接入生产库的「数据接入包」——只读视图/查询规范文档 + 可复跑示例脚本，使 UI 可直接读取验证所需数据
线别：系统线
承接角色：数据工程
依据：产品设计规范 V2.1（UI/看板功能条目 DT-/BT-/SG-/TR-/RV-/AT-/GD-/FM-）；`00-任务闭环索引.md` §一「当前真正在办的事」；用户 2026-11-18 16:55 指令
范围边界：
- **允许**：读生产库 `data/fusiontrader.db`（只读 `mode=ro`）；编写 `docs/ui_data_access.md`；编写示例查询脚本 `scripts/ui_data_access_example.py`；创建只读 SQL 视图（仅在 slim/副本库，**不得写生产库**）
- **禁止**：修改 `src/`；修改任何业务表结构或数据；修改 `data_source_registry`；修改 `universe_snapshot` / `factor_validation_results` 等业务表；写生产库；判 gate / admission；触碰样本外数据（OOS 2026-11-06 封存区）
验收口径：
1. `docs/ui_data_access.md` 覆盖 UI 验证开发所需的全部数据面：表名 / 关键字段 / 采样查询 / 分页索引建议 / 只读账号建议 / 禁用字段清单
2. 示例脚本 `scripts/ui_data_access_example.py` 在项目解释器下实跑通过，输出可直接被前端解析的 JSON
3. 三个必答字段齐：数据口径声明（本轮是否动清洗/填充逻辑 → 否，仅读）/ 指标来源声明（是否动指标计算 → 否）/ 未成交记录（不涉及）
4. 禁用字段清单逐条可核（来自 `data_source_registry` notes 中的「禁写」「禁用」「L23 前视」标记）
禁止事项：**不得因「方便 UI」而放宽任何准入口径**——UI 只展示，不改判；凡 `admission: pending` / `rejected` 的数据或因子，文档必须如实标注「不可用」，不得写成「可用」；不得把分钟线（5m，未入库）列入可用数据面
优先级 / 期限：P2（UI 验证开发前置），本周内
【业界参考 + 本项目处置】：**【适配】**。业界成熟做法＝数据仓库只读视图 + Data Access Layer 规范文档（如 Supabase 只读角色 / REST 只读端点 / 数仓 `GRANT SELECT` 模式）。本项目适配理由：①单机 SQLite 无 RBAC，只能靠 `mode=ro` URI + 文档约束，不能照搬云数据库角色体系；②单一主数据源，所有 UI 数据必须指向 `data/fusiontrader.db` 同一份库，禁止另建副本；③手动执行、无服务端代理层，故交付「文档 + 可复跑脚本」而非 API 网关。**禁用【原创】档**（业界有对应实现）。