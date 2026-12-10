#!/usr/bin/env python3
"""从 PDF 书签树解析各级标题的准确页码（不依赖外部库）。"""
import re
import sys

PDF = sys.argv[1] if len(sys.argv) > 1 else "玛纳斯河流域水文自动测报系统课程设计报告.pdf"
raw = open(PDF, "rb").read()

# ---------- 提取所有顶层对象：N 0 obj ... endobj
objs = {}
for m in re.finditer(rb"(\d+)\s+0\s+obj(.*?)endobj", raw, re.S):
    objs[int(m.group(1))] = m.group(2)


def get_dict(num):
    """返回对象体中第一个字典的文本（括号配对）"""
    body = objs.get(num)
    if body is None:
        return None
    s = body
    i = s.find(b"<<")
    if i < 0:
        return None
    depth, j = 0, i
    while j < len(s) - 1:
        if s[j:j + 2] == b"<<":
            depth += 1; j += 2; continue
        if s[j:j + 2] == b">>":
            depth -= 1; j += 2
            if depth == 0:
                return s[i:j].decode("latin-1")
            continue
        j += 1
    return None


def ref(d, key):
    m = re.search(r"/" + key + r"\s+(\d+)\s+0\s+R", d)
    return int(m.group(1)) if m else None


def pdf_text(d, key="Title"):
    """读取 /Title（支持字面量与十六进制 UTF-16）"""
    m = re.search(r"/" + key + r"\s*<([0-9A-Fa-f\s]+)>", d)
    if m:
        hx = re.sub(r"\s", "", m.group(1))
        try:
            b = bytes.fromhex(hx)
            if b.startswith(b"\xfe\xff"):
                return b[2:].decode("utf-16-be", "ignore")
            return b.decode("utf-16-be", "ignore") if len(hx) % 4 == 0 else b.decode("latin-1", "ignore")
        except Exception:
            return ""
    m = re.search(r"/" + key + r"\s*\((.*?)\)\s*/", d, re.S)
    if not m:
        m = re.search(r"/" + key + r"\s*\((.*?)\)\s*$", d, re.S)
    if m:
        s = m.group(1)
        s = s.replace("\\(", "(").replace("\\)", ")").replace("\\\\", "\\")
        try:
            return s.encode("latin-1").decode("utf-8")
        except Exception:
            return s
    return ""


# ---------- 页对象顺序
catalog_num = None
for m in re.finditer(rb"trailer(.*?)startxref", raw, re.S):
    d = m.group(1).decode("latin-1")
    catalog_num = ref(d, "Root")
if catalog_num is None:
    for n, b in objs.items():
        d = get_dict(n)
        if d and re.search(r"/Type\s*/Catalog", d):
            catalog_num = n
            break

cat = get_dict(catalog_num)
pages_num = ref(cat, "Pages")

page_order = []


def walk_pages(num):
    d = get_dict(num)
    if d is None:
        return
    if re.search(r"/Type\s*/Page(?!s)", d) and "/Kids" not in d:
        page_order.append(num)
        return
    km = re.search(r"/Kids\s*\[(.*?)\]", d, re.S)
    if km:
        for r in re.finditer(r"(\d+)\s+0\s+R", km.group(1)):
            walk_pages(int(r.group(1)))


walk_pages(pages_num)
page_index = {n: i + 1 for i, n in enumerate(page_order)}


# ---------- 书签树
outlines_num = ref(cat, "Outlines")
out_root = get_dict(outlines_num)

results = []


def item_page(num):
    d = get_dict(num)
    if d is None:
        return None
    # /A << /S /GoTo /D [ ... ] >>
    m = re.search(r"/D\s*\[\s*(\d+)\s+0\s+R", d)
    if m:
        return page_index.get(int(m.group(1)))
    m = re.search(r"/Dest\s*\[\s*(\d+)\s+0\s+R", d)
    if m:
        return page_index.get(int(m.group(1)))
    return None


def walk(num, level):
    while num:
        d = get_dict(num)
        if d is None:
            return
        title = pdf_text(d).strip()
        pg = item_page(num)
        if title:
            results.append((level, title, pg))
        child = ref(d, "First")
        if child:
            walk(child, level + 1)
        num = ref(d, "Next")


first = ref(out_root, "First")
walk(first, 1)

print(f"共 {len(page_order)} 页，书签 {len(results)} 条\n")
for lv, t, p in results:
    if lv <= 2:
        print(f"{'  ' * (lv - 1)}{t}\t{p}")
