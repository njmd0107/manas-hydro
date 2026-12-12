#!/usr/bin/env python3
"""从 PDF 书签提取 标题→页码，写入 toc_pages.json"""
import re, json, sys

PDF = sys.argv[1]
raw = open(PDF, "rb").read()
objs = {}
for m in re.finditer(rb"(\d+)\s+0\s+obj(.*?)endobj", raw, re.S):
    objs[int(m.group(1))] = m.group(2)

def gd(n):
    b = objs.get(n)
    if b is None: return None
    i = b.find(b"<<"); 
    if i < 0: return None
    d, j = 0, i
    while j < len(b) - 1:
        if b[j:j+2] == b"<<": d += 1; j += 2; continue
        if b[j:j+2] == b">>":
            d -= 1; j += 2
            if d == 0: return b[i:j].decode("latin-1")
            continue
        j += 1
    return None

def rf(d, k):
    m = re.search(r"/" + k + r"\s+(\d+)\s+0\s+R", d)
    return int(m.group(1)) if m else None

def tt(d):
    m = re.search(r"/Title\s*<([0-9A-Fa-f\s]+)>", d)
    if m:
        b = bytes.fromhex(re.sub(r"\s", "", m.group(1)))
        return b[2:].decode("utf-16-be", "ignore") if b.startswith(b"\xfe\xff") else b.decode("utf-16-be", "ignore")
    m = re.search(r"/Title\s*\((.*?)\)\s*/", d, re.S)
    return m.group(1) if m else ""

cat = None
for n in objs:
    d = gd(n)
    if d and re.search(r"/Type\s*/Catalog", d): cat = n; break
cd = gd(cat)
order = []
def walk(n):
    d = gd(n)
    if d is None: return
    if re.search(r"/Type\s*/Page(?!s)", d) and "/Kids" not in d:
        order.append(n); return
    km = re.search(r"/Kids\s*\[(.*?)\]", d, re.S)
    if km:
        for r in re.finditer(r"(\d+)\s+0\s+R", km.group(1)):
            walk(int(r.group(1)))
walk(rf(cd, "Pages"))
order = list(dict.fromkeys(order))          # 去掉重复
idx = {n: i + 1 for i, n in enumerate(order)}

out = {}
def it(n):
    while n:
        d = gd(n)
        if d is None: return
        t = tt(d).strip()
        m = re.search(r"/D\s*\[\s*(\d+)\s+0\s+R", d) or re.search(r"/Dest\s*\[\s*(\d+)\s+0\s+R", d)
        if t and t not in out:
            out[t] = idx.get(int(m.group(1))) if m else None
        c = rf(d, "First")
        if c: it(c)
        n = rf(d, "Next")
it(rf(gd(rf(cd, "Outlines")), "First"))
# 页码以"摘要"所在物理页为第 1 页，封面不计入
base = out.get("摘　要") or 1
off = base - 1
out = {k: (v - off if v else v) for k, v in out.items()}
json.dump(out, open("toc_pages.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"提取 {len(out)} 条，共 {len(order)} 页，页码偏移 {off}（封面不计）")
