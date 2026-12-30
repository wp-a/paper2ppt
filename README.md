# Paper2PPT

简体中文 | <a href="README.en.md">English</a>

<p>
  <img alt="version 0.1.0" src="https://img.shields.io/badge/version-0.1.0-2563eb">
  <img alt="MIT license" src="https://img.shields.io/badge/license-MIT-0f766e">
  <img alt="Agent Skills compatible" src="https://img.shields.io/badge/Agent%20Skills-compatible-7c3aed">
  <img alt="Codex and Claude Code" src="https://img.shields.io/badge/Codex%20%2B%20Claude%20Code-compatible-334155">
</p>

**把论文中的研究问题、方法和关键发现，组织成可编辑、可溯源、带讲稿的学术汇报 PPT。**

Paper2PPT 兼容 Codex 与 Claude Code，也提供桌面表单和兼容模型 API 的运行方式。围绕论文证据安排叙事，用流程图讲方法，用数据对比讲结果，用明确的研究边界收束结论。默认简体中文、总页数上限 12 页，可按听众、时长和论文复杂度调整。

## 效果展示

以下为本地改进流程生成的 **12 页文物热度预测论文汇报**，图片来自最终 PPTX 的实际渲染。统一的配色与文字层级贯穿研究问题、两阶段方法、主结果、消融实验和可解释性分析。

<img alt="新版实际输出总览，包含研究问题、方法流程、实验结果与研究边界等 12 页" src="examples/showcase/ikem/montage.png" width="100%">

| 方法流程 | 主结果与误差分析 |
| --- | --- |
| <img alt="两阶段方法流程，将领域知识迁移与图文对齐分开呈现" src="examples/showcase/ikem/slide-04.png" width="100%"> | <img alt="主结果页，包含指标、分类结果和误差解释" src="examples/showcase/ikem/slide-08.png" width="100%"> |

| 消融实验 | 可解释性与失败案例 |
| --- | --- |
| <img alt="消融实验页，分别对比知识注入与融合机制" src="examples/showcase/ikem/slide-10.png" width="100%"> | <img alt="可解释性页，保留正确识别与错误识别案例" src="examples/showcase/ikem/slide-11.png" width="100%"> |

[查看展示来源与验证范围](examples/showcase/ikem/README.md)。这是一次实际产出的展示，尚不能据此推断所有论文的生成效果或独立 A/B 评测结论。科学原图保留为图片，文本和示意元素的可编辑程度取决于所用制作工具。

## 快速开始

### 获取当前开发分支

```bash
git clone --branch feat/portable-paper-workflow https://github.com/Ameliai7/paper2ppt.git
cd paper2ppt
```

### 在 Agent 中使用

将完整 Skill 目录复制到客户端的技能目录。以下为 Codex 的 Bash / Git Bash 示例。

```bash
mkdir -p ~/.agents/skills
cp -R plugins/paper2ppt/skills/paper2ppt ~/.agents/skills/
```

Windows PowerShell 可使用以下命令。

```powershell
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse -Force plugins/paper2ppt/skills/paper2ppt "$HOME/.agents/skills/"
```

新建任务，附上论文并输入以下提示。

```text
使用 $paper2ppt 把这篇论文做成 15 分钟中文组会 PPT。
重点讲清研究问题、核心方法和主要发现，保留重要局限，总页数不超过 12 页。
```

### 使用桌面表单

需要 Python 3.10+。在仓库目录安装依赖后启动。

```bash
python -m pip install -r requirements.txt
python scripts/run_app.py gui
```

Windows 也可在安装依赖后双击 `launch.bat`。桌面表单可设置听众、时长、页数、页面语言与备注语言，以及补充材料和参考样式。

- **自动模型模式**使用用户指定的兼容模型接口，需要配置对应服务的模型与 API 密钥。
- **Agent 交接模式**可点击“准备给其他 Agent”，由已有助手完成证据分析和页面计划，再导入生成，无需额外配置模型 API 密钥。

[应用使用说明](references/application.md) · [安装指南](docs/installation.md) · [目标核对表](docs/goal-status.md)

## 当前改进

本开发分支基于 [wp-a/paper2ppt](https://github.com/wp-a/paper2ppt) 增量开发，保留原作者、MIT 许可与仓库历史。

- **叙事与内容取舍**围绕研究问题和发现安排页面，记录保留、舍弃与放入附录的理由。
- **方法与结果表达**支持可编辑文本、流程、表格和图表，增加证据与视觉表达的对齐检查。
- **结果阅读体验**检查图例、坐标轴、标签和局部排名的展示范围，强调指标口径与必要限定。
- **讲稿与证据追溯**默认将讲稿写入备注，记录原文摘录、页码、素材来源和运行配置。
- **使用方式**保留 Skill / 插件，并提供桌面表单、兼容模型 API 与 Agent 交接流程。

当前仍为开发版本。新版展示来自 Agent 制作流程，桌面渲染器的版式能力有自己的范围，不保证复现展示中的每种布局。多论文真实模型评测与完整独立 A/B 对照仍需补充。

## 为什么是 Paper2PPT

- **证据先于版式**：先建立 claim-to-source map，再决定叙事、页面和图表。
- **真实 PPTX**：主交付物是可编辑 `.pptx`，不是只有大纲、图片或 PDF。
- **结果可追溯**：结果页带来源标签和 speaker notes；提取的素材记录页码、图号、panel、裁剪与去向。
- **按论文类型组织**：发现/机制、临床/人群、方法/AI、资源/数据集、工程/材料、综述分别使用合适的证据弧线。
- **三层质量门**：分别执行 content QA、structural QA 和 visual QA，不用“文件能打开”代替科学内容与投影可读性检查。
- **双客户端同源**：根目录 `SKILL.md` 是唯一规范源，Codex 与 Claude Code 插件中的副本由脚本同步并由测试校验。

## 安装

### 直接 Skill：最简单

直接安装适合个人使用和本地试验。复制的是完整 Skill 目录，不是单独一个 `SKILL.md`。

**Codex**

安装目标：`~/.agents/skills/paper2ppt`

```bash
mkdir -p ~/.agents/skills
cp -R paper2ppt/plugins/paper2ppt/skills/paper2ppt ~/.agents/skills/
```

**Claude Code**

安装目标：`~/.claude/skills/paper2ppt`

```bash
mkdir -p ~/.claude/skills
cp -R paper2ppt/plugins/paper2ppt/skills/paper2ppt ~/.claude/skills/
```

**其他 Agent Skills 客户端**

```bash
cp -R paper2ppt/plugins/paper2ppt/skills/paper2ppt <AGENT_SKILLS_DIR>/paper2ppt
```

Agent Skills 规范定义 Skill 的文件格式，但不规定所有客户端共用一个安装目录；请把 `<AGENT_SKILLS_DIR>` 替换为目标客户端文档给出的路径。

### 插件：需要安装界面、版本与分发元数据

插件安装使用 `plugins/paper2ppt/`，它同时包含 `.codex-plugin` 和 `.claude-plugin` manifest。Codex 通过 marketplace 加入仓库后，在 `/plugins` 或桌面端 Plugins 页面安装；Claude Code 可从仓库 marketplace 安装：

```bash
codex plugin marketplace add Ameliai7/paper2ppt
codex plugin add paper2ppt@personal
claude plugin marketplace add Ameliai7/paper2ppt
claude plugin install paper2ppt@paper2ppt
```

Codex 也可在 `/plugins` 或桌面端 Plugins 页面选择 Paper2PPT；安装后新建任务。

直接 Skill 与插件二选一即可，避免同名 Skill 重复出现。完整的更新、卸载、项目级安装和本地插件测试见 <a href="docs/installation.md">安装指南</a>。

## 支持的输入

- 本地论文 PDF；
- 论文 URL、DOI、PMID、PMCID 或 arXiv 标识符；
- 文章正文、Markdown 或从 Word 提取的内容；
- 摘要 + results + figure legends；
- 结构化阅读笔记；
- 补充图表，以及可选的用户 PPTX 模板。

开始前会确认语言、听众、时长、细节级别和模板要求，并把来源充分性标为 `full-paper`、`partial-paper` 或 `notes-only`。部分来源不会被包装成“已完成全文核验”。

## 默认输出

```text
output/<paper-slug>/
├── presentation_zh.pptx
├── qa_report.md
├── evidence_map.json      # 有可索引的来源证据时生成
├── run_config.yaml        # 记录本次分享设置与来源指纹
├── asset_manifest.md       # 仅在提取了素材时生成
└── assets/                 # 仅在提取了素材时生成
```

只有用户明确要求时才额外生成 PDF、大纲、逐字稿或 figure plan。英文或其他语言使用 `presentation_<language-code>.pptx`。

## 工作流与质量门

1. **预检**：检查输入、输出路径、文本提取、PPTX 写入、讲稿和渲染能力。
2. **证据建模**：抽取问题、gap、设计、主张、证据、验证、局限和意义，并绑定到页码/章节/图表/panel。
3. **叙事规划**：按论文类型和汇报时长分配页面，每页只保留一个主要结论。
4. **制作**：生成可编辑 PPTX，结果页添加来源标签、讲稿和必要限定。
5. **content QA**：复核数字、单位、队列、方法、图表解释、因果措辞和未覆盖范围。
6. **structural QA**：重新打开 OOXML 包，检查 slide、media、relationship、speaker notes、边界和外部依赖。
7. **visual QA**：有渲染器时逐页渲染并检查重叠、裁切、字体、对比度、密度和投影可读性；发现问题后修订并重跑。

若内容或结构仍有关键错误，完成状态必须是 `blocked`。只有渲染器确实不可用、且内容与结构均通过时，才允许以 `structurally-verified-with-disclosure` 交付。

## 开放许可示例与下载

另保留原有的 CC BY 4.0 开放获取论文示例，包含 9 页可编辑中文 PPTX、逐页讲稿、素材清单与 QA 报告。此处下载对应原有示例，与首页新版 12 页展示分别管理。

[下载可编辑示例 PPTX](examples/output/paper2ppt-example-zh.pptx) · [查看 QA 报告](examples/output/qa_report.md) · [查看素材清单](examples/output/asset_manifest.md) · [论文与许可](examples/source/README.md)

<details>
<summary>查看原有开放许可示例预览</summary>

<img alt="原有 9 页开放许可示例总览" src="examples/showcase/overview.png" width="100%">

</details>

## 与常见方案的边界

| 方案 | 主要交付物 | 证据与讲稿 | 运行方式 |
| --- | --- | --- | --- |
| **Paper2PPT** | 可编辑 PPTX | 来源标签、speaker notes、素材清单、三层 QA | 在已有 Codex / Claude Code 会话内运行；不另需模型 API 密钥 |
| 只生成大纲的 outline-only Skills | Markdown/文本大纲 | 是否追溯与检查取决于具体实现 | 适合先审结构，不等于完成 PPTX |
| Beamer generators | TeX 源码，通常编译为 PDF | 引用能力取决于模板；后续编辑依赖 LaTeX/Beamer | 适合代码化排版，不是 PowerPoint 原生编辑工作流 |
| 要求 API 密钥的独立应用 | 各产品不同，常见为网页结果或导出文件 | 取决于具体产品 | 需要单独部署/账户，并向该应用配置模型 API key |

这张表比较的是交付物与运行边界，不代表所有同类工具都具有相同功能。

## 隐私与限制

- **隐私**：Paper2PPT 本身没有后端，也不收集论文；文件如何被处理取决于你运行的 Codex、Claude Code、连接器和第三方服务。处理未公开稿件前先确认组织政策，不要把敏感材料发送给未经批准的远程服务。
- **付费墙**：不会绕过访问控制。无法合法获取全文时会请求本地 PDF。
- **OCR**：普通文本提取失败且来源确为扫描件时才启用；OCR 结果可能误识别公式、符号、表格和图注，必须人工复核关键数据。
- **渲染器**：没有 LibreOffice、PowerPoint 或环境提供的可靠 renderer 时只能完成 structural QA，`qa_report.md` 会披露 visual QA 未执行。
- **部分来源**：`partial-paper` 与 `notes-only` 只能支持受限主张；不能声称全文方法、数字或局限已经核验。
- **模板与字体**：无效的可选模板会回退到中性学术版式；缺失字体可能在其他设备上发生替换。强制模板不可用时会停止而不是静默改版。
- **运行依赖**：Skill 会优先使用客户端已有工具；Python 回退路径需要允许安装并提供兼容的 PyMuPDF、Pillow 与 `python-pptx`。本仓库不是 PyPI 包，也不包含独立模型运行时。

## 开发与验证

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/sync_plugin.py --check
python scripts/validate_repo.py
python -m pytest -q
python scripts/inspect_pptx.py examples/output/paper2ppt-example-zh.pptx --require-notes
```

维护者流程见 <a href="docs/maintenance.md">docs/maintenance.md</a>，版本记录见 <a href="CHANGELOG.md">CHANGELOG.md</a>。

## License

<a href="LICENSE">MIT</a>。原有开放许可示例论文图像保持其原始 CC BY 4.0 许可与署名，详见 <a href="examples/output/asset_manifest.md">asset_manifest.md</a>。

新版展示的来源与素材许可范围另见 [展示说明](examples/showcase/ikem/README.md)。仓库 MIT 许可不自动覆盖第三方论文与图片。
