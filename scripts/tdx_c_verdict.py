# -*- coding: utf-8 -*-
"""C 档三值判定: 基于 probe_report.json 的可复算事实逐族裁决。"""
import json
from pathlib import Path

OUT = Path(r"D:/文档/WorkBuddy/FusionTrader/data/tdx_parsed/C_probe")
rep = json.loads((OUT / "probe_report.json").read_text(encoding="utf-8"))
by = {r["file"].replace("\\", "/"): r for r in rep["files"] if not r.get("status")}

V = {}
def setv(pat, verdict, why, method=None):
    ks = [k for k in by if k.endswith(pat)]
    for k in ks:
        V[k] = {"verdict": verdict, "basis": why, "method": method}

setv("sh.th2", "非数据(空缓存)", "非零字节 288/14,370,600=0.002%; 唯一非零值 float32=-0.0001(重复占位); 无日期串", "熵+字节分布+float解码")
setv("sz.th2", "非数据(空缓存)", "非零字节 192/12,708,048=0.0015%; 唯一非零值 float32=+0.0003(占位); 无日期串", "同上")
setv("bj.th2", "非数据(空缓存)", "非零字节 48/202,788=0.024%; 唯一非零值 float32=-0.0; 无日期串", "同上")
setv("sh.tcu", "待解", "头部可见 float32 价格量级(3689.91/3612.15/3660.49/3610.20/3649.18)与 u32 小整数(0x128a=4746, 0x255df=153055), 疑为指数/板块快照; 但记录长不可推(4,177,500 无 4~4096 公共因子), 字段边界未确证", "熵+float/u32 解码, 未做全量解析")
setv("sz.tcu", "待解", "同上族; 记录长不可推, 字段边界未确证", "同上")
setv("bj.tcu", "待解", "同上族; 体量小(58,950B)", "同上")
setv("sh.tfz", "非数据(全零)", "139,250 字节全为 0x00; 无可解内容", "字节分布")
setv("sz.tfz", "非数据(全零)", "123,140 字节全为 0x00", "字节分布")
setv("bj.tfz", "非数据(全零)", "1,965 字节全为 0x00", "字节分布")
setv("ds_stk.dat", "待解", "魔数 'TDX_DS\\0\\0' 自标识; 熵 2.544 非压缩非加密; 但无日期串、记录长不可推, 字段语义未公开", "魔数+熵")
setv("sbdiv.dat", "待解(高熵)", "熵 7.845 / 可打印 0.881, 近压缩或加密; 无容器头(zip/gzip/zlib 均否) → 疑私有压缩, 未破解", "熵+容器试验")
setv("sbcwdata.dat", "待解(高熵)", "熵 7.992, 同族私有压缩/加密, 未破解", "同上")
setv("hkcwdata.dat", "待解(高熵)", "熵 7.989, 同上", "同上")
setv("hkqxinfo.dat", "待解(高熵)", "熵 7.936, 同上", "同上")
setv("hkqxinfo2.dat", "待解(高熵)", "熵 7.918, 同上", "同上")
setv("tipinfo.dat", "可解(文本)", "可打印率 1.0, 头部 '0|000001' → 竖线分隔文本表; 交 B5 文本解析路径", "可打印率+头部")
setv("shsz.tdf", "可解(文本, 5字节)", "仅 5 字节, 内容非结构数据(取样值), 无解析价值", "体量")
setv("gbbq.map", "可解(文本)", "可打印率 1.0, 头部 '00000197' → 文本映射表", "可打印率")
setv("base.map", "可解(文本)", "可打印率 1.0, 8001 行 × 12 字节定长(代码6+类别3+空格) → 已在 A4 解析", "A4 已解")
setv("zhb.zip", "可解(压缩包)", "标准 zip(PK\\x03\\x04), 47 个成员(hkblock.dat/addedcode_bj.cfg/brkcomp.dat/...); 成员可解但属子族, 本单只登记清单", "zipfile 列举")
setv("shs.tnf", "非数据(服务器列表)", "头部 ASCII '101.42.2...' → IP 地址串, 服务器列表配置", "头部 ASCII")
setv("szs.tnf", "非数据(服务器列表)", "同上", "头部 ASCII")
setv("bjs.tnf", "非数据(服务器列表)", "同上", "头部 ASCII")
setv("tdxstat.cfg", "可解(文本)", "可打印率 1.0, 头部 '0|000001' → 竖线分隔统计表", "可打印率")
setv("tdxstat2.cfg", "可解(文本)", "同上", "可打印率")
setv("profile.dat", "待解", "'\\x00000001\\x00' + GBK 中文; 半结构化, 记录边界未确证(闸3 1/2)", "头部")
setv("relation.dat", "待解", "头部 u16 序列 '2,2,2,2...'; 关系表, 结构未确证(闸3 1/2)", "头部")
setv("infoharbor_block.dat", "待解", "pytdx.BlockReader 报 unpack 4 bytes; 头部 '#GN_' + GBK 中文; 可打印 1.0 → 可能为自定义文本块, 结构未确证", "BlockReader 失败+头部")
setv("spblock.dat", "待解", "同上, 头部 '#\\xc8\\xda\\xd7\\xc8'", "同上")
setv("code2name.ini", "可解(文本)", "GBK 逗号分隔 'AF,伯明翰,中...'", "可打印率")
setv("code2name_hk.ini", "可解(文本)", "同上", "同上")
setv("code2name_qq.ini", "可解(文本)", "同上", "同上")
setv("code2qhidx.ini", "可解(文本)", "头部 '# 期...' 注释行", "同上")
setv("code2targ.ini", "可解(文本)", "头部 'IF,回购...'", "同上")
setv("signals/datacfg.dat", "非数据(0字节)", "0 字节空文件", "体量")
setv("signals_sys_20001.dat", "可解(文本)", "可打印率 1.0, 头部 '0|000001' → 竖线分隔; 该族 17 文件约 209MB", "可打印率")

# 统配 gs_bak / BlockMap / cw zip
for k in list(by):
    if "/gs_bak/" in k or k.startswith("T0002/gs_bak"):
        V.setdefault(k, {"verdict": "待解", "basis": "备份快照二进制; 头部 u32=5 等; 结构未确证", "method": "头部"})
    if k.startswith("BlockMap/"):
        V.setdefault(k, {"verdict": "可解(压缩包)", "basis": "PK 头 → 标准 zip, 解压可得 XML/资源", "method": "zipfile"})
    if k.startswith("vipdoc/cw/gpcw"):
        V.setdefault(k, {"verdict": "可解(压缩包)", "basis": "PK 头 → zip; 与同名 .dat 配对", "method": "zipfile"})

rows = []
for k, v in sorted(V.items()):
    r = by.get(k, {})
    rows.append({"file": k, "bytes": r.get("bytes"), "verdict": v["verdict"],
                 "basis": v["basis"], "method": v["method"],
                 "entropy": r.get("entropy_64k"), "printable": r.get("printable_64k")})

(OUT / "c_verdicts.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
import collections
print(collections.Counter(r["verdict"] for r in rows))
for r in rows:
    print(f"{r['file']:40s} {str(r['bytes']):>12s} {r['verdict']}")
