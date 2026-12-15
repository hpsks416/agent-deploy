---
name: mindspore-lab-delivery
description: 把 MindSpore/ModelArts 课程实验交付成「能跑的 ipynb + docx 报告」：手册 docx→md、讲解式 notebook、本机 MindSpore CPU 后端实跑校验、python-docx 出报告。含 2.7 坑位清单（ops.invert≠求逆、grad 返回 tuple、dataset_sink_mode 挂死、GRAPH_MODE 需真实 .py）。Use when 要交 MindSpore/昇腾课程实验，或要证明某个 notebook 真能跑。
---

# MindSpore 课程实验交付

把一份实验手册做成学生能直接交的东西：**讲解式 notebook（能跑）+ 实测数据 + 报告**。
本 skill 不是执行器——**执行 notebook 用 nbclient/nbconvert，读 docx 用 doc-to-markdown**；
自写的是「交付编排 + MindSpore 坑位清单 + 报告模板」，这三样没有现成轮子覆盖。

## 何时用

- 要交 MindSpore / 昇腾 / ModelArts 课程实验（notebook + 报告），尤其是"实验 2-6 任选一项"这类批量交付。
- 手上有别人写的 notebook / 代码，要先证明它能跑再交。
- 需要把实测数字写成中文 docx 报告（表格 + 中文图注 + 排版）。

## 何时不用

- 只是问 MindSpore API 怎么用（用 dsh-doc / 官方文档）。
- 只需要把 docx 读成文本（用 `doc-to-markdown`）。
- 只要执行 notebook 不要报告（`jupyter nbconvert --to notebook --execute --inplace`）。

## 四步流程

### 1. 手册 → md 备查

```bash
# docx 手册批量转文本（stdlib zipfile+xml，不装 pandoc，表格保留成 | a | b |）
python scripts/dump_docx.py <手册目录或文件> <输出目录>
```

要点：**先把 5~6 份手册都转成 md 读一遍**再动手——能一次看清"实验 2-6 里哪个最省算力"、哪份手册的代码有坑。
（若只需读一份大文档，直接用 `doc-to-markdown` skill，不必用这里的脚本。）

### 2. 写讲解式 notebook

结构固定成七段，学生按顺序 Shift+Enter 就能跑完：

1. 封面 md：实验编号、镜像、**运行须知**（`dataset_sink_mode=False`、逐格跑、预计耗时）
2. 环境格：`context.set_context(mode=...)` + `set_device`，固定种子，print 版本
3. 原理 md + 数据格
4. 主路径代码格（每格只讲一件事）
5. 结果 md：把要抄进报告的数字**加粗点名**
6. 思考题格：**每组思考题都要有能跑的代码，不能只写文字**（老师要看输出）
7. 小结 md：一张"结果速查表" + 提交清单

写 notebook 时用"cell 源模块 → 生成 ipynb"的方式（见 `scripts/build_nb.py`），别手写 JSON：
代码格单独 `compile()` 做语法校验，再用 `nbformat.validate()` 校验结构。

### 3. 本机实跑校验（关键一步，别跳过）

云端实例一小时自动停、报错就得重开，**先在本机把 API 坑撞掉**：

```bash
# 装同版本 MindSpore（Win/py3.11 有 win_amd64 轮子；慢就换国内镜像）
python -m venv .venv-ms && .venv-ms/Scripts/pip install -i https://pypi.tuna.tsinghua.edu.cn/simple mindspore==2.7.0 numpy matplotlib nbformat
# 执行（Ascend→CPU 只需替换 device_target；昇腾与 CPU 执行同一份 float32 计算）
jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=1800 exp1.ipynb
```

- 没有 jupyter 时：把每个 code cell 先落成真实 `.py` 文件再 `exec(compile(src, path, "exec"), globals)`——
  **GRAPH_MODE 的 MindSpore 拒绝执行没有文件名的临时源码**（报 `can not compile temporary source code in terminal`）。
- 验证拿到真实数字后，**把 notebook 里 md 格中引用的数值改成本机实测值**，否则 md 与输出会打架。
- 报告里的数字只取这次实跑的结果，并在报告开头写明运行环境（后端 + 版本）。

### 4. 出报告 docx

```bash
python scripts/docx_report.py --help     # 中文排版助手（字体/表头/图注/代码块）
```

- 中文 docx 必须显式设 `w:eastAsia` 字体（否则 Word 里回退成别的字体、行距也乱）。
- 数值集中在脚本顶部的 `R = dict(...)`，跑完只改这里重新生成——**不要手改 docx**。
- 用 `--check` 模式回读：段落数 / 表格数 / 图片数 / 是否有残留 `**` 之类 markdown 记号。
- 报告结构：封面信息表 → 每个实验（目的/环境/原理/过程/结果表/图/思考题/小结）→ 遇到的问题 → 附录复现步骤。

## MindSpore 2.7 坑位清单（都是实测撞过的）

| 坑 | 现象 | 正解 |
|---|---|---|
| `dataset_sink_mode=True` | 训练**挂死**，不报错（课程镜像缺 GetNext 算子） | 全部 `model.train(..., dataset_sink_mode=False)` |
| `ops.invert` | 报 `input must be INT16/INT32...` —— 它是**按位取反**，不是矩阵求逆 | 用 `Tensor.inverse()` 或 `ops.matrix_inverse()` |
| `mindspore.grad(f, (2,))` | tuple 形式 `grad_position` 返回 **tuple** 而非 Tensor，参与算术后报类型错 | `g = fn(...); g[0] if isinstance(g, tuple) else g`，或直接传 int |
| `context.set_context(device_target=...)` | 2.7 起 deprecation warning | `context.set_context(mode=...)` + `mindspore.set_device("Ascend")`；用 `try/except AttributeError` 兼容老镜像 |
| 自定义 Callback | 2.7 提示 `step_end` 将被 `on_train_step_end` 取代 | 两个方法都定义（2.7 只调新名、老版本只调旧名，不会重复计数） |
| `%matplotlib inline` / `plt.show()` | 在无头环境或 `.py` 里阻塞/无效 | 执行时把 `plt.show` 换成 `savefig`；`.py` 里设 `MPLBACKEND=Agg` |
| `float32` + 坐标量级 1e7 | 迭代在末位抖动，"收敛"判据永远不满足 | 这不是 bug，是精度下限；报告里把"算法误差"与"数值精度"分开讲，必要时用 `float64` 复核一次 |

## 交付口径（容易被扣分的地方）

- **诚实标注**：数值来自哪次运行、哪个后端，写在报告开头；md 里不要出现"预期"冒充"实测"。
- **两组路径/两种算法要能互证**：同数据同种子，差值写在表里（如"两路径差 |Δw|=0.006"）。
- **手册的坑要么修要么说明**：例如手册两次调 `get_data()` 拿到两份不同随机数据，就改成一份共用，并在报告"遇到的问题"里写清楚。
- **给学生的自查表**：每个指标一个合理区间（w 2.0±0.1、残差 RMS 5~8 m 之类），对不上先怀疑 kernel 脏状态。
- 报告里的图用**实跑生成的 PNG**，图注写"横轴/纵轴是什么、说明了什么"。

## 验收

`evals.yaml` 是可校验的成功标准（交付完整性、代码可跑、数值自洽、坑位是否处理）。改本 skill 后跑一遍。
