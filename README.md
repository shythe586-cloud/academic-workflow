# Academic Workflow · 论文与科研工作流

从精读文献、理论论证、调查和实验设计到写作、核数和答辩，只需一个 `academic-workflow` 入口。工作流按当前任务调用 38 个内部模块和共享资源，每篇论文各自保存材料和进度。

## 复制这一句话给你的 AI

```text
请从 https://github.com/shythe586-cloud/academic-workflow 按 README 把完整的 academic-workflow 安装到你当前客户端的用户级技能目录，保留已有版本，运行校验并告诉我安装位置、模块数量和如何开始使用。
```

安装器需要 Python 3.9 或更高版本，只用标准库。下载完整仓库后可离线安装。自动安装需要客户端能读取 `SKILL.md`、执行命令并写入目标目录。若只能在网页中对话，可手动提供相关指南和材料进行分析，本机文件和版本操作需要另行完成。

## 系统兼容性

| 环境 | 可用范围 | 验证情况与限制 |
| --- | --- | --- |
| Windows | 安装、指南、阶段检查、文件比较和本地版本恢复 | 已在 Windows 上验证安装、清单校验和离线回归测试。文件交换依赖 `ReplaceFileW`。 |
| Linux | 安装、指南和常规 Python 工具预计可用 | 本次未实机验证。写回与恢复需要系统库提供 `renameat2`，且文件系统支持交换。 |
| macOS | 安装、指南、阶段检查、快照和比较预计可用 | 本次未实机验证。`history.py` 尚未实现 macOS 的安全文件交换，不能用它发布工作副本或执行整份恢复。可交付独立副本或补丁。 |
| WSL、容器、远程主机 | 按实际执行命令的系统判断 | 技能和项目路径要对运行端可见。挂载目录的文件交换能力、桌面应用和字体需另行核实。 |

若文件交换不可用，请保留原稿并检查工作副本。应用程序能否运行、客户端能否加载技能、脚本能否操作目标文件，需要分别确认。安装校验只验证文件和模块入口。

## 如何判断模型和客户端是否够用

工作流不绑定模型品牌。尚未做跨模型基准测试，没有经验证的最低参数量或上下文长度。可按任务选择能力。

| 任务 | 模型需要做到 | 客户端需要提供 |
| --- | --- | --- |
| 段落润色、提纲、精读 | 理解中文指南与稿件语言，遵守修改范围，保留数字、引文和限定条件 | 能读取所需指南及文本，或由用户提供片段 |
| 多篇文献、理论论证、整稿复核 | 对照多处证据，区分原文、推论与反例，指出证据缺口。上下文有限时按章处理并回查总纲 | 跨文件读取或检索。联网检索、原文访问和独立评审各需对应工具与授权 |
| 自动改稿、统计、版面验收 | 稳定调用工具，解读输出，发现失败时停止写回，复核差异 | 文件读写与脚本执行。逐页验收还需文档渲染和读图能力，或人工复核 |

可以先用虚构材料试跑。给模型一段含数字、引用和限定条件的文字，请它只改一句并列出差异，再问一项材料没有提供的事实。若它改了无关内容或编造出处，宜先限于短段建议，逐项人工复核。

## 启用工作流

打开一个新对话，在 Codex 里输入 `$academic-workflow` 并说明任务。在 Claude Code 里可用 `/academic-workflow`。如果客户端尚未发现技能，请重启后再试。

可选择协作或委托独立完成。按项目规范和现有模板处理语言、配色、脚注、链接及交付格式。局部修改只处理受影响的内容，撤销前核对发布版本和后续手改。

[`/learn`](references/learn.md) 是工作流内的复盘指令，默认只读。改稿、记录项目要求和保存长期偏好分别按使用者授权执行。长期偏好放在个人设置中。公开维护时使用虚构案例，不提交稿件、总纲、历史快照、私有路径、账号配置或对话记录。

## 安装步骤（给 AI 或手动安装）

1. 在技能目录和论文项目之外选一个新的短路径，克隆仓库或下载并解压完整 ZIP。进入含 `install.py` 的目录。只复制 `SKILL.md` 会丢失指南、脚本与模板。
2. 按当前客户端选择**一项**，运行安装命令，再用同一命令加 `--check` 校验。系统使用 `python3` 或 `py -3` 时相应替换 `python`。

| 客户端 | 安装命令 | 用户级安装位置 |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `python install.py --target codex` | `~/.agents/skills/academic-workflow` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `python install.py --target claude` | `~/.claude/skills/academic-workflow` |
| 其他使用 `.agents/skills` 的客户端 | `python install.py --target agents` | `~/.agents/skills/academic-workflow` |
| 自定义位置 | `python install.py --skills-dir "<技能父目录>"` | 自动在该目录下创建 `academic-workflow` |

3. 看到 `Verified academic-workflow: 38 modules` 后，向用户报告实际路径和校验结果。安装副本可独立使用，无需保留下载目录。之后也可以在安装目录运行 `python install.py --check`，使用安装时相同的目标参数。

安装器按 [清单](manifest.json) 核对文件的 SHA-256 和模块入口。遇到同名目录只做检查，不覆盖本地改动。Codex 已有 `~/.codex/skills/academic-workflow` 或自定义 `CODEX_HOME` 下的旧版时优先检查旧版。版本不一致时，先保存旧目录到技能目录之外，再重新安装。Windows 若报路径过长，请用较短的下载路径。

## 哪些功能需要额外环境

安装包含 [工作流入口](SKILL.md)、专业指南、脚本和模板。项目材料、账号授权和外部软件由使用者提供。可先做阅读、写作和审查，用到具体工具时再配置。

- [文献管理](references/literature.md)连接本地 Zotero 时需要桌面端、`requests` 和用户授权。读取 PDF 需要 PyMuPDF，Windows 持久授权还需 `pywin32`。在线数据库和 Undermind 取决于客户端可用的服务。
- [科研绘图](references/figures.md)中的导出脚本使用 Node.js 和 `sharp`，从 HTML 导出还需要 Playwright 与 Chromium。
- [Word 排版](references/format.md)、PDF 翻译和[演示文稿](references/slides.md)按所选方法准备转换工具、字体或运行环境。文件校验只确认资源完整性。

第三方组件的原作者、许可证和改动见 [来源说明](THIRD_PARTY_NOTICES.md)。
