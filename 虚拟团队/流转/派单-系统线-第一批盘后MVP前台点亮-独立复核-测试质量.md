# 【派单】系统线 · 第一批盘后 MVP 前台点亮 · 独立复核（→ 测试/质量）

> PM 发单：2026-11-07 **13:17**；**线别：系统线**（`04-协议格式.md` §8.3 第 1 条显式标注）。
> 依据：#87 AD-026、#88 AD-027、#86 AD-024/AD-025、`派单-系统线-第一批盘后MVP前台点亮-开发.md` §六（要求本交付交测试/质量会话独立复核产出报告）、R11。
> **背景**：开发交付 `交付-系统线-第一批盘后MVP前台点亮-开发.md`（mtime **13:11**）已落盘并附 `data/mvp_evidence/` 全套证据。开发派单 §六 要求「交测试/质量会话独立复核，产出 `复核报告-*.md`」——该独立复核此前未单独执行，本派单补发。**本复核属系统线，不挂验证线任何前置、不引用因子准入结论。**
> **开工授权**：本单到达测试/质量会话并确认后生效；PM 不代写报告（R11 时序铁律）。

---

## 一、复核对象

- 交付：`虚拟团队/流转/交付-系统线-第一批盘后MVP前台点亮-开发.md`
- 证据：`data/mvp_evidence/`（01~08 JSON + `screenshots/` 5 份 png/txt）、`data/fusiontrader_sim.db`、`web/`（server.py + 构建产物）、`scripts/{mvp_smoke,mvp_screenshot,check_ui_copy}.py`

## 二、复核清单（独立核验，不采信交付自述）

| # | 复核项 | 独立核验方式（由复核方自建探针/启服务实测） |
|---|---|---|
| 1 | 生产库零改动 | 重算 `stock_daily` md5 应 = `54b3d511aac231a48763fe872dc6bd4c`；库 mtime 应仍 `01:18:03` / `786,059,264 B`；确认无 `-wal`/`-shm` 残留写入 |
| 2 | 模拟库独立 | 打开 `data/fusiontrader_sim.db`，确认 `trade_log.source='simulated'`、生产库 0 写入 |
| 3 | 服务可启动 / universe | 启服务 `GET /` → 200；`GET /api/universe` 应回 `distinct_included_total=3992`、`period_included=2735`、`rebalance_date=2026-10-30` |
| 4 | 盘后跑通 | `POST /api/postclose/run` → 200，`response` 含 `n_codes=30`/`n_factors=23`/`module_calls.internal_records=30`/`items[0].verification_status='未验证 · 仅供研究参考'` |
| 5 | 未验证标注 | 读 `08_ui_copy_audit.json`：`verdict.acceptance_4_label='PASS'`、`label_copy.status_tag_render_sites=11`、全局 caption 存在 |
| 6 | 界面边界 | `08` 中 `forbidden_hits_in_visible_copy=[]`（页面可见文案禁用词 0 命中）；`forbidden_hits_in_built_bundle` 仅第三方库内部字符串（非页面渲染） |
| 7 | 模拟成交/复盘 | `GET/POST /api/sim/trades` before=0 → after=1；`GET /api/review` 净盈亏 = 45.00 |

## 三、§8.1 三栏自检表（本单自填）

| 复核项 | ① 依据出处 | ② 证据现在从哪拿 | ③ 四问自检 | 做不到时如何合规收口 |
|---|---|---|---|---|
| 生产库零改动 | #87 AD-026 / 开发派单 §五-4 | `data/fusiontrader.db` + `scripts/db_fingerprint.py` | 跟 before/after 指纹比；证据在项目内；只读 | 指纹不一致 → STOP 上报，不造数 |
| 5 视图功能 | 开发派单 §三 | 启服务实测 + `mvp_evidence` | 跟接口响应比；跟库内数据比；非自证 | 功能不通 → 登记不虚构 |
| 未验证标注/边界 | 产品规范 §198/§399 + 用户长期界面偏好 | `08` json + 5 份 `*.txt` + 审计脚本 | 文案类无单位问题；跟禁用词表比；证据为页面本身 | 无法判定验证状态 → 一律默认打「未验证」 |

## 四、特别复核点（交付 2 处文档不严谨，须独立确认数字一致）

- 交付 §三-3 将 `03_postclose_run.json` 的 **`response` 内层字段**写成顶层；实际 JSON 顶层为 `http_status/request/elapsed_seconds/response`，数字（`run_id`/`n_codes=30`/`n_factors=23`/`internal_records=30`）均在 `response` 内且**正确**。复核方以 JSON 实际嵌套为准，确认响应字段值。
- 交付 §三-4 字段名与 `08` json 实际键不符（`verification4/verification6` → `verdict.acceptance_4_label`/`acceptance_6_boundary`；标签计数 → `label_copy.status_tag_render_sites=11` + `visible_copy_list`）。复核方以 JSON 实际 key 为准，确认 `verdict` 两验收均 PASS、禁用词可见文案 0 命中。
- 上述两处若 JSON 数字与交付文字实质一致，判「**只报不改**」，不打回（PM 审核已先核，结论一致）。

## 五、禁止

- PM 不代写报告（R11）；不引用策略线因子准入结论；不挂验证线前置；不替开发改交付文档（只报不改项由开发在交付末尾追加说明）。

## 六、交付与流转

- 产出：`虚拟团队/流转/复核报告-系统线-第一批盘后MVP前台点亮-测试质量.md`（创建时间须晚于本派单，R11 时序铁律）。
- 复核完成后交 PM 追加台账收口（#89 已预留位置）。
- 本单**不计轮、不改口径、不跑 gate、不唤醒守门人/开发**；与策略线 ④→⑤→⑥→⑦ 并行、互不阻塞。

---

- **依据链**：#87 AD-026、#88 AD-027、#86 AD-024/AD-025、`派单-系统线-第一批盘后MVP前台点亮-开发.md` §六、`04-协议格式.md` §1/§2/§8.1/§8.3、R1/R4/R7/R11。
