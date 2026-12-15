---
name: academic-workflow
description: 论文与科研任务。文献检索、Zotero、精读、论文 PDF 翻译、选题创新、开题、实验设计与审计、论文写作与续写、查进度、局部润色与回滚、科研绘图、论文 Word 排版、核数、盲审、审稿回复、答辩 PPT 与模拟答辩。支持已有论文的简短追问、研究计划、实验日志、数据声明和论文转专利。普通问答、通用办公或代码调试不触发。
---

先读[共同约定](references/core.md)。根据本轮动词、对象和交付物直接选下表一项，仅读对应文件。明确的多项任务才组合。沿用已有材料，不从头执行。短句“继续”优先接续未完的局部任务，再按进度表恢复。旧称 `$paper-edit`、`nature-writing` 等按对应功能理解，无需用户改口。

| 当前需求 | 直接进入 |
|---|---|
| 找文献、接管 Undermind、Zotero、共读精读、核引文 | [调研](references/literature.md) |
| 讨论研究问题、创新性、技术路线 | [构思](references/idea.md) |
| 实验规划、消融、结果分析、统计和实验审计 | [实验](references/experiment.md) |
| 大纲、起草新段落、分轮续写或只查进度 | [写作](references/write.md) |
| 修改已有内容、压缩润色、比较版本或撤销局部修改 | [修改](references/edit.md) |
| 绘制或替换科研图、同步图件和预览 | [绘图](references/figures.md) |
| 模板、Word 公式、编号、分页或导出 PDF | [排版](references/format.md) |
| 只查原文、数字核对、模拟评分、盲审、终审与验收 | [审查](references/review.md) |
| 答辩大纲、制作演示、讲稿或模拟答辩 | [答辩](references/slides.md) |

专项任务用 `python "<本技能目录>/scripts/resolve.py" 方法名` 定位随工作流安装的指南。项目只提供稿件、证据和要求，不需要安装专业技能。只执行用户要求的范围。

- 英文论文翻译为保留版式的中文 PDF 用 `nature-paper-trans`。只翻一段直接给译文，双语共读用 `nature-reader`。已有幻灯片截图还原为可编辑 PPT 用 `nature-image2ppt`。
- 开题或研究计划用 `nature-proposal-writer`（旧名 researchwrite），论文转专利用 `nature-paper-to-patent`，实验日志用 `nature-experiment-log`，批量文献发现用 `nature-literature-pipeline`。
- 数据和代码可用性声明用 `nature-data`，回复审稿人用 `nature-response`，岩石力学专业稿按适用期刊用 `nature-rockmech`。
- 明确要求把科研报告渲染成单文件 HTML 时使用 `render-html`，不额外生成演示文稿。
