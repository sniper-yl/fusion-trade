# 补件 §三-B 取证：DS-DEV-296/298（PM 主仓实盘，2026-12-12 PM-1318）

> 本文件由 PM 在 PM 主仓 `/home/super/workbuddy/fusion-trade` 实跑，逐条抄录原始输出。未采信执行方自述。

## B1 两目标文件相对 HEAD 的改动（`git diff --stat`）

```
$ git diff --stat HEAD -- web/src/api.ts web/src/components/WatchView.tsx web/src/components/DashboardView.tsx web/src/styles.css
 web/src/api.ts                       |  23 ++++++
 web/src/components/DashboardView.tsx | 132 +++++++++++++++++++++++++++++++----
 web/src/components/WatchView.tsx     |  70 ++++++++++++++-----
 3 files changed, 195 insertions(+), 30 deletions(-)

$ git diff --numstat HEAD -- web/src/api.ts
23	0	web/src/api.ts      ← 只新增、零删除

$ git diff HEAD -- web/src/api.ts | grep '^-' | wc -l
0                           ← 无任何删除行
```

`styles.css` 无差异（未改动）。`DashboardView.tsx`（+120/-12）不属本补件 §一-3 点名文件，按「dev 已回退」待复核，见 §B5。

## B2 `sectorQuad` 语义：与 DS-DEV-296 落点件逐行一致

```
$ grep -n 'sectorQuad' 虚拟团队/流转/代码-DS-DEV-296-297-298/web/src/api.ts web/src/api.ts
虚拟团队/流转/代码-DS-DEV-296-297-298/web/src/api.ts:157:  sectorQuad: () =>
web/src/api.ts:157:  sectorQuad: () =>

$ diff 虚拟团队/流转/代码-DS-DEV-296-297-298/web/src/api.ts web/src/api.ts | head
168a169,178
>   // DS-DEV-294：强势池（5m K线·非逐笔派生）/ 次新榜 / 板块资金流
>   strongPool: (limit = 50) => ...
>   newStocks: (limit = 30) => ...
>   sectorFlow: (limit = 20) => ...
```

结论：两文件唯一差异 = 当前 `api.ts` **多出 DS-DEV-294 段（strongPool/newStocks/sectorFlow）**；`sectorQuad` 块本身（含 `get<{…}>('/api/sector/quad')`）与 296 落点件**逐行相同**。整文件 `cmp` 不等 = 保留了 294，不是 296 内容不一致。DS-DEV-294 段仍在。

## B3 `WatchView.tsx`：字节一致 + 相对 HEAD 变化量

```
$ cmp -s web/src/components/WatchView.tsx 虚拟团队/流转/代码-DS-DEV-296-297-298/web/src/components/WatchView.tsx ; echo $?
0                          ← 与落点件字节一致

$ git diff --numstat HEAD -- web/src/components/WatchView.tsx
40	30	web/src/components/WatchView.tsx
```

## B4 编译：tsc

```
$ cd web && ./node_modules/.bin/tsc --noEmit -p tsconfig.json ; echo "exit=$?"
exit=0
```

## B5 DashboardView.tsx（范围外改动，待执行方确认）

```
$ git diff --numstat HEAD -- web/src/components/DashboardView.tsx
120	12	web/src/components/DashboardView.tsx
$ ls -la --time-style=+%m-%d_%H:%M web/src/components/DashboardView.tsx
-rw-rw-r-- 1 super super 52040 12-12_09:26 web/src/components/DashboardView.tsx
```

HEAD 该文件已含 DS-DEV-297 的 quad 接线（PM-1308 已复核通过）；工作区又出现 120 行新增改动，与「已回退」自述不符 → 记「执行方说回退、主仓实测未回退」，交执行方处置，PM 不动该文件。

## B6 落点核取（只读，零写入）

- `api.ts` → 落点件 168 行 + 294 段 10 行 = 当前 178 行侧对齐，差异仅在 294 段。
- 交付件首行自证：`交付-DS-DEV-296-D1-A行业轮动象限接真数据-开发.md:1: # 交付：DS-DEV-296 · D1-A 行业轮动象限接真数据`
- 本补件要求的合并交付件 `交付-DS-DEV-296-298-补件-目标代码落地主仓-开发.md` **至 PM-1318 核查时仍不存在**（`find 虚拟团队/流转 -maxdepth 1 -name '交付-DS-DEV-296-298-补件-*.md'` 无输出）。

## B7 判定

| §三-B 项 | 实测 | 结论 |
|---|---|---|
| B1 只增不改（禁覆盖 294） | api.ts 23/0，294 段在 | PASS |
| B2 `sectorQuad` 与落点件一致 | 逐行同 | PASS |
| B3 `WatchView` 与落点件字节一致 | cmp=0 | PASS |
| B4 tsc 通过 | exit=0 | PASS |
| B5 范围外文件未动 | DashboardView 有 120 行改动 | 待确认（不阻断验收判据，阻断交付件登记） |

代码面达标，**交付面缺件**（B6）→ 本单不评「交付完成」，按补件单 §五/§六 退回补齐交付件。
