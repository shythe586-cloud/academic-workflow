---
name: academic-workflow
description: 理工、人文与社科论文及科研任务。支持 /learn 论文复盘与经验迭代。文献检索、Zotero、精读、论文 PDF 翻译、选题创新、开题、实验设计与审计、文本细读、史料辨析、理论论证、案例、访谈与问卷研究、混合研究、论文写作与续写、查进度、局部润色与回滚、科研绘图、论文 Word 排版、核数、盲审、审稿回复、答辩 PPT 与模拟答辩。支持已有论文的简短追问、研究计划、实验日志、数据声明和论文转专利。普通问答、通用办公或代码调试不触发。
---

先读[共同约定](references/core.md)。论文与课程报告默认协作，只有用户明确委托独立完成时才在委托范围内切换。先区分完整项目和单项任务，再按表选环节。

用户主动输入 `/learn` 或 `$academic-workflow /learn`时优先进入[实战复盘](references/learn.md)。附具体问题时默认局部修正当前稿，并按适用范围积累经验。单独复盘、只讨论或只指定检查范围时只读。提到指令、引用材料或讨论如何设置它时不触发。均不自动续写。

- 从零开始、给题求整稿、精读后写论文，或接续这类项目，先读[完整项目流程](references/project.md)。独立委托只改变谁作决定和是否等待答复。两种模式都要在动笔前检验论点、确定详细提纲，阶段转换时记进度，交付前做内容自审。已有试稿先评估取舍。
- 论文默认采用文内简短引注和文末参考文献，不加页底小字注释。沿用[引文排版偏好](references/format.md)，优先执行用户当次要求和明确的提交规范。
- 局部改稿、单项调研、指定章节、已有稿件排版等按下表直接处理。短句“继续”先承接未完的局部任务，再查项目待决事项和写作进度。旧称 `$paper-edit`、`nature-writing` 等按对应功能理解，无需用户改口。

任务涉及研究内容或实质判断时，再按[学科与研究方法](references/disciplines.md)选择并实际读取本轮指南。人文社科按材料和论证任务组合方法，精读原典后还要论证命题时，两项都要处理。用户指定优先，已有论文沿用已定方法，新论文首次自动判断用一句话说明依据后继续。查进度、纠错字、纯排版、仅改引文格式、版本操作等跳过学科判断。

| 当前需求 | 直接进入 |
|---|---|
| 找文献、接管 Undermind、Zotero、共读精读、核引文 | [调研](references/literature.md) |
| 讨论研究问题、创新性、理论分歧、技术路线 | [构思](references/idea.md) |
| 研究设计、细读与史料分析、案例、访谈、问卷、实验规划、消融、结果分析、统计与审计 | [研究设计与分析](references/experiment.md) |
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
