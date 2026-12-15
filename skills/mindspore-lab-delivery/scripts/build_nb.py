# -*- coding: utf-8 -*-
"""把「cell 源模块」组装成 .ipynb，并做语法 + 结构校验。

为什么这样写：手写 ipynb JSON 容易错缩进/转义；把每格写成 Python 字符串再生成，
就能在生成前对每个 code cell 单独 compile()，错误立刻暴露。

cell 源模块格式（如 nb_exp1.py）：
    CELLS = []
    def md(text): CELLS.append(("markdown", text.strip("\n")))
    def code(text): CELLS.append(("code", text.strip("\n")))

    md(r'''# 标题
    ...''')
    code(r'''print("hi")''')

注意：cell 里常有 `\"\"\"docstring\"\"\"`，所以外层定界符要用 r'''...'''，不要用 r\"\"\"...\"\"\"。

用法:
    python build_nb.py nb_exp1.py -o out/ -n exp1_实验名.ipynb
    python build_nb.py nb_exp1.py -o out/ -n exp1.ipynb --also-run   # 生成后顺便跑 --check
"""
import argparse
import importlib.util
import json
import os
import sys


def load_cells(path):
    spec = importlib.util.spec_from_file_location("nbmod", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.CELLS


def check_syntax(cells):
    bad = []
    for i, (kind, src) in enumerate(cells):
        if kind != "code":
            continue
        body = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("%"))
        try:
            compile(body, "<cell %d>" % i, "exec")
        except SyntaxError as e:
            bad.append("cell %d: %s (line %s)" % (i, e.msg, e.lineno))
    return bad


def to_nb(cells, kernel="python3", display="MindSpore"):
    out = []
    for i, (kind, src) in enumerate(cells):
        c = {"id": "cell-%02d" % i, "cell_type": kind, "metadata": {},
             "source": src.splitlines(keepends=True)}
        if kind == "code":
            c["execution_count"] = None
            c["outputs"] = []
        out.append(c)
    return {"cells": out,
            "metadata": {"kernelspec": {"display_name": display, "language": "python", "name": kernel},
                         "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 5}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("module", help="cell 源模块 .py")
    ap.add_argument("-o", "--outdir", default=".")
    ap.add_argument("-n", "--name", default=None, help="输出 ipynb 文件名")
    args = ap.parse_args()

    cells = load_cells(args.module)
    bad = check_syntax(cells)
    if bad:
        print("[FAIL] 语法问题：")
        for b in bad:
            print("  -", b)
        return 1

    nb = to_nb(cells)
    os.makedirs(args.outdir, exist_ok=True)
    name = args.name or (os.path.splitext(os.path.basename(args.module))[0] + ".ipynb")
    path = os.path.join(args.outdir, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
        f.write("\n")
    n_code = sum(1 for k, _ in cells if k == "code")
    print("[OK] %s: %d cells (%d code) -> %s" % (os.path.basename(args.module), len(cells), n_code, path))

    try:
        import nbformat
        nbformat.validate(nbformat.read(path, as_version=4))
        print("[VALID] nbformat 校验通过")
    except ImportError:
        print("(未安装 nbformat，跳过结构校验：pip install nbformat)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
