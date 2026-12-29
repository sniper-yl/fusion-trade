#!/usr/bin/env python3
"""DS-DEV-086 · 原型结构抽取：每个 data-sub 面板的 h3 卡片标题 / data-key / 表格列。"""
import json
import re
import sys
from html.parser import HTMLParser

SRC = sys.argv[1] if len(sys.argv) > 1 else '../ui-prototype/advisor-20261206/fusiontrader-prototype-v8-advisor.html'
html = open(SRC, encoding='utf-8').read()

VOID = {'br', 'img', 'meta', 'input', 'link', 'hr'}

class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.sub = None          # 当前 data-sub key
        self.sub_depth = None
        self.in_h3 = False
        self.h3_buf = []
        self.in_th = False
        self.th_buf = []
        self.tbl = None
        self.tables = []
        self.pages = {}
        self.stack_attrs = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in VOID:
            self.depth += 1
        if 'data-sub' in a:
            self.sub = a['data-sub']
            self.sub_depth = self.depth
            self.pages[self.sub] = {'cards': [], 'keys': [], 'tables': []}
        if self.sub is None:
            return
        if tag == 'h3':
            self.in_h3 = True
            self.h3_buf = []
        if 'data-key' in a:
            self.pages[self.sub]['keys'].append(a['data-key'])
        if tag == 'table':
            self.tbl = []
        if tag == 'th' and self.tbl is not None:
            self.in_th = True
            self.th_buf = []

    def handle_endtag(self, tag):
        if self.sub is not None:
            if tag == 'h3' and self.in_h3:
                t = re.sub(r'\s+', ' ', ''.join(self.h3_buf)).strip()
                if t:
                    self.pages[self.sub]['cards'].append(t)
                self.in_h3 = False
            if tag == 'th' and self.in_th:
                self.tbl.append(re.sub(r'\s+', ' ', ''.join(self.th_buf)).strip())
                self.in_th = False
            if tag == 'table' and self.tbl is not None:
                self.pages[self.sub]['tables'].append(self.tbl)
                self.tbl = None
        if tag not in VOID:
            if self.sub_depth is not None and self.depth == self.sub_depth:
                self.sub = None
                self.sub_depth = None
            self.depth -= 1

    def handle_data(self, d):
        if self.in_h3:
            self.h3_buf.append(d)
        if self.in_th:
            self.th_buf.append(d)

p = P()
p.feed(html)
print(json.dumps(p.pages, ensure_ascii=False, indent=1))
