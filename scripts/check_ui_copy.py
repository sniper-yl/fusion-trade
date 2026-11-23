"""系统线第一批盘后 MVP · 界面文案与信息边界审计（可复跑）。

审计对象 = 用户可见文案的**唯一来源**：
  * web/src/copy.ts（集中文案）
  * web/src/App.tsx 中的中文字面量
  * 各接口响应中**页面实际渲染的字段值**
输出：data/mvp_evidence/08_ui_copy_audit.json
"""
import json
import os
import re

OUT = "data/mvp_evidence/08_ui_copy_audit.json"

# 派单 §三 验收 6 + §五 2：页面不得出现的结论 / 运维 / 指令类文案
FORBIDDEN_CN = [
    "IC值", "IC 值", "RankIC", "ICIR", "门槛", "通过率", "walk-forward", "Walk-Forward",
    "胜率", "告警", "降级", "数据源通断", "推荐", "评分", "排名", "买入", "卖出",
    "建议仓位", "买卖指令", "置信度", "信号类型", "目标价", "止损", "加仓", "减仓",
    "运维", "样本外", "准入通过", "门槛判定", "门檻",
]
FORBIDDEN_EN = [r"\bIC\b", r"\bRankIC\b", r"\bICIR\b", r"admitted", r"passed",
                r"gates", r"Bonferroni", r"walk[-_]forward", r"signal_type",
                r"position_suggestion", r"confidence"]


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def cn_literals(text):
    """抽取源码中的中文字符串字面量（单/双引号或模板字符串）。"""
    out = set()
    for m in re.finditer(r"(['\"`])((?:(?!\1).)*)\1", text, re.S):
        s = m.group(2)
        if re.search(r"[\u4e00-\u9fff]", s):
            out.add(s.strip())
    return sorted(out)


def scan(text, where):
    hits = []
    for w in FORBIDDEN_CN:
        if w in text:
            hits.append({"where": where, "token": w, "kind": "cn"})
    for pat in FORBIDDEN_EN:
        if re.search(pat, text, re.I):
            hits.append({"where": where, "token": pat, "kind": "regex"})
    return hits


def visible_api_values():
    """从留证响应中只取页面实际渲染的字段值。"""
    vals = []
    ev = "data/mvp_evidence"
    for fn, pick in [
        ("02_universe.json", lambda d: [str(x) for x in [
            d["response"]["rebalance_date"], d["response"]["rule_version"],
            *[i["code"] for i in d["response"]["items"]]]]),
        ("03_postclose_run.json", lambda d: [str(x) for x in [
            d["response"]["run_id"], d["response"]["asof"], d["response"]["weights_mode"],
            *d["response"]["factor_names"],
            *[i["code"] for i in d["response"]["items"]]]]),
        ("04_watch.json", lambda d: [str(x) for x in [
            d["code"], d["response"]["price_basis"]]]),
        ("06_review.json", lambda d: [str(x) for x in [
            *[t["code"] for t in d["response"]["per_trade"]]]]),
    ]:
        p = os.path.join(ev, fn)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                vals.extend(pick(json.load(f)))
    return vals


def main():
    copy_src = read("web/src/copy.ts")
    app_src = read("web/src/App.tsx")
    copy_literals = cn_literals(copy_src)
    app_literals = cn_literals(app_src)
    api_literals = visible_api_values()

    hits = []
    hits += scan("\n".join(copy_literals), "web/src/copy.ts")
    hits += scan("\n".join(app_literals), "web/src/App.tsx")
    hits += scan("\n".join(api_literals), "接口响应中页面渲染字段值")

    # 渲染后页面可见文本（比源码更贴近用户实际所见）
    rendered = {}
    shot_dir = "data/mvp_evidence/screenshots"
    if os.path.isdir(shot_dir):
        for fn in sorted(os.listdir(shot_dir)):
            if fn.endswith(".txt"):
                p = os.path.join(shot_dir, fn)
                rendered[fn] = read(p)
                hits += scan(rendered[fn], p)

    tag_count = app_src.count("<StatusTag")
    unverified_in_copy = "未验证 · 仅供研究参考" in copy_src
    dom_scan = []
    for root, _, files in os.walk("web/dist/assets"):
        for fn in files:
            if fn.endswith(".js"):
                p = os.path.join(root, fn)
                dom_scan += scan(read(p), p)

    result = {
        "line": "系统线 · 盘后单管线",
        "forbidden_cn": FORBIDDEN_CN,
        "forbidden_en_regex": FORBIDDEN_EN,
        "label_copy": {
            "text": "未验证 · 仅供研究参考",
            "in_copy_ts": unverified_in_copy,
            "status_tag_render_sites": tag_count,
            "global_caption":
                "本页所有内容与数值均未经严格验证，不构成任何操作依据，仅供研究参考。",
        },
        "visible_copy_list": {
            "web/src/copy.ts": copy_literals,
            "web/src/App.tsx": app_literals,
            "api_rendered_values": api_literals,
            "rendered_page_text_files": sorted(rendered),
            "rendered_label_count": {k: v.count("未验证 · 仅供研究参考") for k, v in rendered.items()},
        },
        "forbidden_hits_in_visible_copy": hits,
        "forbidden_hits_in_built_bundle": dom_scan,
        "verdict": {
            "acceptance_4_label": "PASS" if (unverified_in_copy and tag_count >= 5 and not hits) else "CHECK",
            "acceptance_6_boundary": "PASS" if not hits else "CHECK",
            "note": "构建产物命中项仅作参考（第三方组件内部文案）；页面可见文案以 copy.ts + App.tsx 为准",
        },
    }
    os.makedirs("data/mvp_evidence", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("saved:", OUT)
    print("可见文案条数 copy.ts=%d App.tsx=%d 接口渲染值=%d" %
          (len(copy_literals), len(app_literals), len(api_literals)))
    print("标签文案:", result["label_copy"]["text"], "| 渲染点:", tag_count)
    print("可见文案禁用词命中:", len(hits), hits[:8])
    print("构建产物禁用词命中:", len(dom_scan), dom_scan[:8])
    print("验收4:", result["verdict"]["acceptance_4_label"],
          "| 验收6:", result["verdict"]["acceptance_6_boundary"])


if __name__ == "__main__":
    main()
