# -*- coding: utf-8 -*-
"""中文 docx 报告助手 + 回读自检（依赖 python-docx）。

两种用法：
  1) 当库用：from docx_report import Report
       r = Report(out_path)           # 建文档（已设好中文宋体/黑体、行距、页边距）
       r.h1 / r.h2 / r.h3 / r.p / r.bullet / r.table / r.figure / r.code
       r.save()
  2) 当命令行用：python docx_report.py --check 报告.docx
       回读段落数/表格数/图片数，并检查残留 markdown 记号（**、``、{{}}）等常见手误。

为什么需要：python-docx 默认字体没有设 w:eastAsia，中文会回退到别的字体、行距也乱；
表格/图注/代码块的样板代码每个报告都要重写一遍，集中在这里。
"""
import argparse
import os
import sys

try:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor
except ImportError:  # 依赖缺失时给明确提示，不要抛一坨 traceback
    sys.stderr.write(
        "需要 python-docx：\n"
        "    pip install python-docx\n"
        "或把已装好 docx 的目录加入 PYTHONPATH（例如 PYTHONPATH=D:\\libs\\docx_site）。\n")
    raise SystemExit(2)

BODY_FONT = "宋体"
HEAD_FONT = "黑体"
CODE_FONT = "Consolas"


class Report:
    def __init__(self, out_path, body_size=10.5):
        self.path = out_path
        self.doc = Document()
        self._setup(body_size)

    # ---------------------------------------------------------------- 基础
    def _cn(self, run, font, size=None, bold=None):
        run.font.name = font
        run.element.rPr.rFonts.set(qn("w:eastAsia"), font)
        if size:
            run.font.size = Pt(size)
        if bold is not None:
            run.bold = bold

    def _setup(self, body_size):
        st = self.doc.styles["Normal"]
        st.font.name = BODY_FONT
        st.font.size = Pt(body_size)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
        st.paragraph_format.line_spacing = 1.35
        st.paragraph_format.space_after = Pt(4)
        for name, size in (("Heading 1", 16), ("Heading 2", 13.5), ("Heading 3", 12)):
            s = self.doc.styles[name]
            s.font.name = HEAD_FONT
            s.element.rPr.rFonts.set(qn("w:eastAsia"), HEAD_FONT)
            s.font.size = Pt(size)
            s.font.bold = True
            s.font.color.rgb = RGBColor(0, 0, 0)
        sec = self.doc.sections[0]
        sec.top_margin = Cm(2.4)
        sec.bottom_margin = Cm(2.2)
        sec.left_margin = Cm(2.6)
        sec.right_margin = Cm(2.4)

    # ---------------------------------------------------------------- 文本
    def h1(self, text):
        return self.doc.add_heading(text, level=1)

    def h2(self, text):
        return self.doc.add_heading(text, level=2)

    def h3(self, text):
        return self.doc.add_heading(text, level=3)

    def p(self, text, bold=False, align=None, size=None):
        par = self.doc.add_paragraph()
        self._cn(par.add_run(text), BODY_FONT, size, bold)
        if align == "center":
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        return par

    def bullet(self, text):
        par = self.doc.add_paragraph(style="List Bullet")
        self._cn(par.add_run(text), BODY_FONT)
        return par

    def page_break(self):
        self.doc.add_page_break()

    # ---------------------------------------------------------------- 表格
    def table(self, headers, rows, caption=None):
        if caption:
            cap = self.doc.add_paragraph()
            self._cn(cap.add_run(caption), BODY_FONT, 9.5, True)
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(headers):
            cell = t.rows[0].cells[i]
            cell.text = ""
            par = cell.paragraphs[0]
            self._cn(par.add_run(str(h)), BODY_FONT, 9.5, True)
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for row in rows:
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = ""
                par = cells[i].paragraphs[0]
                self._cn(par.add_run(str(v)), BODY_FONT, 9.5)
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.doc.add_paragraph()
        return t

    # ---------------------------------------------------------------- 图
    def figure(self, path, caption, width_cm=13.5):
        if not os.path.exists(path):
            self.p("[缺图：%s]" % os.path.basename(path))
            return
        self.doc.add_picture(path, width=Cm(width_cm))
        self.doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap = self.doc.add_paragraph()
        self._cn(cap.add_run(caption), BODY_FONT, 9)
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # ---------------------------------------------------------------- 代码块
    def code(self, text, size=8.5):
        for line in text.split("\n"):
            par = self.doc.add_paragraph()
            self._cn(par.add_run(line if line else " "), CODE_FONT, size)
            par.paragraph_format.line_spacing = 1.0
            par.paragraph_format.space_after = Pt(0)
            par.paragraph_format.left_indent = Cm(0.6)

    def save(self):
        os.makedirs(os.path.dirname(os.path.abspath(self.path)) or ".", exist_ok=True)
        self.doc.save(self.path)
        print("saved:", self.path, os.path.getsize(self.path), "bytes")


# ---------------------------------------------------------------- 回读自检
def check(path, forbidden=("**", "{{", "}}", "```", "TODO")):
    d = Document(path)
    n_par = len(d.paragraphs)
    n_tbl = len(d.tables)
    n_pic = sum(1 for rel in d.part.rels.values() if "image" in rel.reltype)
    problems = []
    for i, p in enumerate(d.paragraphs):
        t = p.text
        for f in forbidden:
            if f in t:
                problems.append("段落 %d 含 %r：%s" % (i, f, t[:60]))
    for ti, t in enumerate(d.tables):
        for ri, row in enumerate(t.rows):
            for ci, cell in enumerate(row.cells):
                for f in forbidden:
                    if f in cell.text:
                        problems.append("表 %d 行 %d 列 %d 含 %r" % (ti, ri, ci, f))
    print("段落 %d / 表格 %d / 图片 %d" % (n_par, n_tbl, n_pic))
    if problems:
        print("发现 %d 处疑似残留记号：" % len(problems))
        for p in problems[:20]:
            print("  -", p)
        return 1
    print("未发现残留记号")
    return 0


def main():
    try:                                   # Windows 控制台默认 GBK，避免中文/符号打印崩溃
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="中文 docx 报告助手 / 回读自检")
    ap.add_argument("--check", metavar="DOCX", help="回读检查一个已生成的 docx")
    args = ap.parse_args()
    if args.check:
        return check(args.check)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
