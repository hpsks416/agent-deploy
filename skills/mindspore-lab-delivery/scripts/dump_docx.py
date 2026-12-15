# -*- coding: utf-8 -*-
"""把 .docx 批量转成 .md 文本（纯标准库：zipfile + xml，不依赖 pandoc/Word）。

用法:
    python dump_docx.py <文件或目录> [更多文件或目录 ...] -o <输出目录>

规则:
  - 段落按原顺序输出；空段落折叠成一个空行
  - 表格转成 `| a | b |` 行，表头不加分隔线（方便人工阅读/再处理）
  - 目录递归；非 .docx 会跳过并提示（.doc 是 OLE 格式，用 doc-to-markdown skill 处理）
"""
import argparse
import os
import sys
import zipfile
from xml.etree import ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_to_text(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml")
    root = ET.fromstring(xml)
    body = root.find(W + "body")
    out = []

    def walk(el):
        for child in el:
            tag = child.tag
            if tag == W + "p":
                out.append("".join(t.text or "" for t in child.iter(W + "t")))
            elif tag == W + "tbl":
                for tr in child.findall(W + "tr"):
                    cells = ["".join(t.text or "" for t in tc.iter(W + "t"))
                             for tc in tr.findall(W + "tc")]
                    out.append("| " + " | ".join(c.strip() for c in cells) + " |")
            else:
                walk(child)

    walk(body)
    lines = []
    for ln in out:
        if ln.strip() == "":
            if lines and lines[-1] != "":
                lines.append("")
        else:
            lines.append(ln.rstrip())
    return "\n".join(lines)


def iter_docx(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, _dirs, files in os.walk(p):
                for f in sorted(files):
                    if f.lower().endswith((".docx", ".doc")) and not f.startswith("~$"):
                        yield os.path.join(root, f)
        elif os.path.isfile(p):
            yield p


def main():
    ap = argparse.ArgumentParser(description="docx -> md（纯标准库）")
    ap.add_argument("inputs", nargs="+", help="docx 文件或目录")
    ap.add_argument("-o", "--outdir", default=".", help="输出目录（默认当前目录）")
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    ok = skip = 0
    for path in iter_docx(args.inputs):
        if not path.lower().endswith(".docx"):
            print("[SKIP] 非 docx：%s（.doc 是 OLE 格式，请用 doc-to-markdown skill）" % path)
            skip += 1
            continue
        try:
            txt = docx_to_text(path)
        except Exception as e:  # noqa: BLE001
            print("[FAIL] %s: %s" % (path, e))
            skip += 1
            continue
        stem = os.path.splitext(os.path.basename(path))[0]
        dst = os.path.join(args.outdir, stem + ".md")
        with open(dst, "w", encoding="utf-8") as f:
            f.write(txt)
        print("[OK] %s -> %s (%d chars)" % (os.path.basename(path), dst, len(txt)))
        ok += 1
    print("\n完成：%d 成功，%d 跳过" % (ok, skip))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
