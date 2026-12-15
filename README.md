# Academic Workflow · 论文与科研工作流

从找文献、设计实验到写作、核数和答辩，只需一个 `academic-workflow` 入口。工作流按当前任务调用 33 个内部模块和共享资源，每篇论文各自保存材料和进度。

## 复制这一句话给你的 AI

```text
请从 https://github.com/shythe586-cloud/academic-workflow 按 README 把完整的 academic-workflow 安装到你当前客户端的用户级技能目录，保留已有版本，运行校验并告诉我安装位置、模块数量和如何开始使用。
```

适用于能联网下载文件、运行本地命令并支持 `SKILL.md` 的 AI 客户端。安装需要 Python 3.9 或更高版本，只用标准库。纯网页聊天无法直接写入你电脑的技能目录。

## 装好就能试

打开一个新对话，在 Codex 里输入 `$academic-workflow` 并说明任务。在 Claude Code 里可用 `/academic-workflow`。如果客户端尚未发现技能，请重启后再试。

> 用 academic-workflow 读我发来的论文，只核对摘要中的数字，逐条指出对应表格和不一致的地方，先别改原稿。

| 你在做什么 | 可以直接说 |
| --- | --- |
| 文献与选题 | 把这三篇论文的研究问题、数据和局限列成对照表，标出原文页码。 |
| 实验与审查 | 看看这份实验记录能支持哪些结论，区分已验证和待验证的部分。 |
| 写作与修改 | 接着上次的进度写讨论部分，保留未达标的结果。 |
| 绘图与排版 | 按学校模板检查图题、公式编号和分页，列出需要调整的地方。 |
| 答辩与回复 | 根据我的结果模拟评委追问，每次只问一个问题。 |

## 安装步骤（给 AI 或手动安装）

1. 在技能目录和论文项目之外选一个新的短路径，克隆仓库或下载并解压完整 ZIP。进入含 `install.py` 的目录。只复制 `SKILL.md` 会丢失指南、脚本与模板。
2. 按当前客户端选择**一项**，运行安装命令，再用同一命令加 `--check` 校验。系统使用 `python3` 或 `py -3` 时相应替换 `python`。

| 客户端 | 安装命令 | 用户级安装位置 |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `python install.py --target codex` | `~/.agents/skills/academic-workflow` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `python install.py --target claude` | `~/.claude/skills/academic-workflow` |
| 其他使用 `.agents/skills` 的客户端 | `python install.py --target agents` | `~/.agents/skills/academic-workflow` |
| 自定义位置 | `python install.py --skills-dir "<技能父目录>"` | 自动在该目录下创建 `academic-workflow` |

例如，在 Codex 中可以执行以下命令。

```sh
git clone --depth 1 https://github.com/shythe586-cloud/academic-workflow.git
cd academic-workflow
python install.py --target codex
python install.py --target codex --check
```

3. 看到 `Verified academic-workflow: 33 modules` 后，向用户报告实际路径和校验结果。安装副本可独立使用，无需保留下载目录。之后也可以在安装目录运行 `python install.py --check`，使用安装时相同的目标参数。

安装器按 [清单](manifest.json) 核对文件的 SHA-256 和模块入口。遇到同名目录只做检查，不覆盖本地改动。Codex 已有 `~/.codex/skills/academic-workflow` 或自定义 `CODEX_HOME` 下的旧版时优先检查旧版。版本不一致时，先保存旧目录到技能目录之外，再重新安装。Windows 若报路径过长，请用较短的下载路径。

## 哪些功能需要额外环境

安装包含 [工作流入口](SKILL.md)、专业指南、脚本、模板和绘图示例。项目材料、账号授权和外部软件由使用者提供。可先做阅读、写作和审查，用到具体工具时再配置。

- [文献管理](references/literature.md)连接本地 Zotero 时需要桌面端、相关 Python 包和用户授权。在线数据库和 Undermind 取决于客户端可用的服务。
- [科研绘图](references/figures.md)中的导出脚本使用 Node.js 和 `sharp`，从 HTML 导出还需要 Playwright 与 Chromium。
- [Word 排版](references/format.md)、PDF 翻译和[演示文稿](references/slides.md)按所选方法准备转换工具、字体或运行环境。文件校验只确认资源完整性。

第三方组件的原作者、许可证和改动见 [来源说明](THIRD_PARTY_NOTICES.md)。其中 `figures4papers` 参考示例适用 CC BY-NC 4.0，限非商业使用。
