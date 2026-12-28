# 复核报告：DS-QA-361 · R11 独立复核 DS-DEV-315 文档自检远端核对修正

> 单号 DS-QA-361｜索引 #737｜被复核单 DS-DEV-315（#642）attempt 1｜基线 master `d93f942`
> 复核性质：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> 独立性声明：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均由复核方独立重跑或构造探针得到，附可复跑证据。

## 一、判据核对（C1–C9）

| 判据 | 内容 | 结论 | 证据 |
|---|---|---|---|
| C1 | 四件齐 + 实算矩阵（交付/patch/DONE/E1–E5 指纹与派单 §一 逐行一致） | **PASS** | E1：交付 4108/`80572ea9…`、patch 13449/`6c0cee91…`、DONE 251/`633a4889…`、E1 3582/`9a11eb58…`、E2 3816/`90d7469e…`、E3 967/`376820cc…`、E4 490/`8850b090…`、E5 561/`5a0bc454…`，与派单 §一 逐行一致 |
| C2 | patch 解出物 2 文件、clean HEAD apply 后逐字节一致、无 data/台账/索引/纲领 | **PASS** | E2：numstat 2 文件（`scripts/doc_maintenance_check.py` 110+/17−、`orchestrator/v1/tests/test_dev315_doc_remote_check.py` 132+/0−）；clean HEAD 独立树 check/apply rc=0；两文件 cmp 逐字节一致；无 data/台账/索引/纲领 |
| C3 | clean HEAD 独立树 apply rc=0、自跑 test_dev315_doc_remote_check.py 10 passed | **PASS** | E2+E3：apply rc=0；`test_dev315_doc_remote_check.py` 10 passed |
| C4 | 本机识别不走 ssh、无凭据标「未核对」不升状态、Gitea 镜像分支/HEAD 可读 | **PASS** | E4：真实 HOME 本机识别（super-VM == 远端目标）→ 直接本地核对 HEAD/状态，不走 ssh；空 HOME 无凭据 → 「Gitea 镜像状态：未核对（无只读凭据）」，总计仍 2 需处理/3 正常，未升 WARN/FAIL。E5：独立探针实读镜像分支 master / HEAD `b03b2c1e2195`（HTTP 200） |
| C5 | token 安全（仅读 GITEA_TOKEN 或 ~/.config/fusiontrade/gitea.env；零明文外泄） | **PASS** | E6：token 40 位，12 处产物（交付件/patch/DONE/E1–E5/报告/台账/索引/派单）+ git log 50 条全零命中 |
| C6 | 只读零写库、复核临时目录限 /tmp/qa361/、K-1 禁改域零命中 | **PASS** | E7：现网脚本零写文件/零写库调用（仅 subprocess git 只读 + read_text + urllib GET）；patch 仅白名单 2 文件；复核全程 /tmp/qa361/，K-1 禁改域零命中 |
| C7 | 全仓 pytest 无新增 FAILED（交付口径 651 passed/97 subtests/0 failed） | **PASS_WITH_CAVEAT** | E8：646 passed / 5 failed / 97 subtests。5 failed 全在 `test_zcode_adapters.py`（host 模式），根因「常驻宿主不可用（FT_ZCODE_MODE=host）」环境性；clean HEAD 基线同 5 failed，与本单 patch 零关联；测试总数 651 与交付口径一致 |
| C8 | 报告格式（首行 `# 复核报告：DS-QA-361`；Evidence Matrix 七列实值；结论三选一；产出会话声明） | **PASS** | 本报告首行、§二 七列实值、§五 结论、§四 产出会话声明 |
| C9 | 独立性（不采信交付件自述与 PM 粗评，自行复现后判） | **PASS** | 不采信交付件 §三/§四 自述与 PM-1696 粗评；全部结论来自本会话独立复跑 E1–E8 |

## 二、Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `md5sum` 复算 DS-DEV-315.1 全部 8 件 | 8 件指纹与派单 §一 逐行一致 | 虚拟团队/流转/_queue/outbox/DS-QA-361.1/E1-取件指纹复算.log | 1798477499 | 1033 | 9af72e57a63ec898a00d7e59512b2c00 |
| E2 | `git archive HEAD` + `git apply` + `cmp` | numstat 2 文件；check/apply rc=0；2 文件 CMP IDENTICAL | 虚拟团队/流转/_queue/outbox/DS-QA-361.1/E2-clean树apply与逐字节对拍.log | 1798477501 | 204 | b6ac9898222d86d635a6ef227cc31401 |
| E3 | clean 树 `pytest test_dev315_doc_remote_check.py -q` | 10 passed | 虚拟团队/流转/_queue/outbox/DS-QA-361.1/E3-clean树新测10例.log | 1798477506 | 99 | 26732d9c505aec8ab6f81e1a2fc84576 |
| E4 | 真实 HOME / 空 HOME 各跑 `--with-remote` | 本机识别走本地；空 HOME 标「未核对」不升状态 | 虚拟团队/流转/_queue/outbox/DS-QA-361.1/E4-本机识别与无凭据降级.log | 1798477508 | 4798 | fd3f9d938ac0b0dae39ff499416d53c6 |
| E5 | 独立探针 GET Gitea branches/master | HTTP 200；branch master；sha b03b2c1e2195 | 虚拟团队/流转/_queue/outbox/DS-QA-361.1/E5-镜像HEAD实读.log | 1798477508 | 42 | 7fb68dbad68c871ba30e8febf48d8257 |
| E6 | token 字面全产物扫描 | token 40 位；12 处产物 + git log 50 条零命中 | 虚拟团队/流转/_queue/outbox/DS-QA-361.1/E6-token扫描.log | 1798477514 | 28 | c3497c8a6d89c6728eae8b28c9309232 |
| E7 | 静态扫描写调用 + patch 路径域 | 零写文件/零写库；patch 仅白名单 2 文件 | 虚拟团队/流转/_queue/outbox/DS-QA-361.1/E7-只读静态检查与路径域.log | 1798477517 | 883 | d87776edfe752ccb28eae325e55174b3 |
| E8 | 全仓 `pytest orchestrator/v1/tests/ -q` | 646 passed / 5 failed / 97 subtests；5 失败为环境性 | 虚拟团队/流转/_queue/outbox/DS-QA-361.1/E8-全仓回归.log | 1798477595 | 5425 | 9ab24a903dea1d51da8406ac275222b8 |

## 三、三必答声明

- **数据口径声明**：本复核纯只读——未写库、未改码、未 commit、未碰 `data/`；全部复现基于 `git archive HEAD` 独立树（`/tmp/qa361/`）与只读 API，未改动被复核件与现网任何文件。
- **指标来源声明**：脚本仅 subprocess 只读 git 命令 + `Path.read_text` + `urllib GET`，无指标计算、无写库；本单不涉及因子/指标口径。
- **未成交·未执行记录声明**：本单为文档自检脚本复核，无交易/成交语义；唯一未执行项为全仓回归 5 个 host 模式用例（环境性失败，基线同样失败），已在 C7 记录。

## 四、独立性声明

- 产出会话：测试/质量（独立会话，claim pid-812262）。
- 本报告不采信 DS-DEV-315 交付件 §三/§四 自述与 PM-1696 粗评结论；C1–C9 全部由本会话独立复跑（E1–E8）得到，可复跑。

## 五、结论

**PASS_WITH_CAVEAT**（C7 环境性失败 5 例：`test_zcode_adapters.py` host 模式用例因当前环境无常驻宿主失败，clean HEAD 基线同样 5 failed，与本单 patch 零关联；其余 C1–C6、C8–C9 全 PASS。建议 PM 受理时知悉该环境性失败，不阻断本单结案。）
