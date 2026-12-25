# Agent Workspace Kit

[English](README.en.md) · [下载最新版](https://github.com/wangyvjie-tj/agent-workspace-kit/releases/latest) · [多助手指南](FLEET.md) · [零安装提示词](PROMPT.md)

**换个 AI 助手，保留你的工作习惯。**

你在 Claude Code 里调好了技能，换到 Codex 又要配一遍。让助手只改文档，交付时却想知道还有哪些文件变了。Agent Workspace Kit 把这两个问题放在同一个本地工具包里。

| 你想知道 | 从这里开始 |
| --- | --- |
| 电脑里装了哪些 AI 助手？ | `discover` 汇总安装、进程和配置证据 |
| 想共用规则，保留各自的私人技能？ | `sync --targets codex claude` 只同步公共约定和两个工作流入口 |
| 哪个助手缺了常用技能？ | `doctor` 比较清单，`sync` 先预览再补齐 |
| 助手有没有改到约定范围之外？ | `agent.py --review` 对比前后文件，列出范围外变化 |
| 只有聊天窗口，没有终端？ | [复制任务模板](PROMPT.md)，先约定范围和验收方法 |

**Python 标准库 · 无需模型 API · 支持无 Git 项目 · 写入需显式确认**

### 按任务需要并行

遇到能独立推进的工作，例如核对文档、检查测试和审查改动，助手可主动分派子代理。整项任务各层合计最多同时运行 **128 个子代理**，平台或用户设定的上限更低时按较低值执行。主代理负责整合与验证，所有子代理沿用原任务权限。简单任务直接完成。

这条约定随 [公共规则](CORE.md)、[工作区模板](RULES.md)、[技能入口](SKILL.md) 和 [提示词](PROMPT.md) 分发。它不会更改宿主并发配置、启用持久模式或自动启动 128 个进程。

### 一次 Windows 实机同步

以下是一次实测的顶层技能入口数。各平台已有的同名技能保留自己的实现，统一公共规则和两个工作流入口。

| | Codex | Claude Code | Kimi Code | OpenCode | DSH NEXT |
| --- | ---: | ---: | ---: | ---: | ---: |
| 同步前 | 58 | 58 | 58 | 6 | 57 |
| 同步后 | 59 | 59 | 59 | 59 | 59 |

这次复验核对了 15,281 个文件，再次预演显示零变更。计数反映磁盘配置，实际加载情况需在客户端新会话里确认。

> 工具会读取指定目录，支持变更前后对比。它无法代替系统沙箱，也无法仅凭文件变动判断是谁修改的。

[技能入口](SKILL.md) · [Windows 工作区初始化](WINDOWS.md) · [迁移与回滚](MIGRATION.md)

## 我的电脑里有哪些 Agent？

在解压目录运行下面两条只读命令。使用 Python 3.12+，不需要管理员权限。没有本地终端时跳到下方提示词。

```powershell
python -I -B agent-kit.py discover
python -I -B agent-kit.py doctor
```

第一条列出安装、进程、命令和配置线索，第二条检查受支持助手的规则入口、技能清单及写入策略。路径可能包含用户名，请勿公开原始输出。

| 你想做什么 | 命令 | 默认行为 |
| --- | --- | --- |
| 找出本机助手 | discover | 按产品归并证据，区分进程和配置残留 |
| 看规则和技能缺什么 | doctor | 只读检查，支持指定技能源 |
| 新建 Windows 工作区 | init | 预览目录和规则 |
| 同步公共约定与技能 | sync | 选目标后预演。指定来源才补齐其他技能 |
| 更新已有技能或共享知识库入口 | [refresh](FLEET.md) | 按名称预演，仅替换选定的 SKILL.md 或规则段落 |
| 搬运普通资料 | migrate | 只复制明确选中的文件，保留原件 |
| 检查同步结果 | verify | 比较公共块、两个入口和技能缺项，可查进程与备份清单 |

### 让两套助手拥有同一套工作习惯

**只想统一工作方法，先用这一组命令。** 假设已发现 Codex 和 Claude Code。第一条只预演，第二条写入并备份，第三条复验。请换成自己有权限的新备份目录。首次使用可以只运行第一条。

```powershell
python -I -B agent-kit.py sync --targets codex claude
python -I -B agent-kit.py sync --targets codex claude --apply --backup "D:\AgentBackups\rules-01"
python -I -B agent-kit.py verify --targets codex claude --manifest "D:\AgentBackups\rules-01"
```

不加 `--source` 时，只更新公共规则块、`find-skills` 和 `agent-workspace-kit` 两个入口。两个入口的现有正文会先备份再替换。其他本地技能保持原样。仓库不附带示例电脑上的个人技能库。

**还想补齐技能时**，明确指定来源。以下示例从 Claude 的技能目录补缺，并排除名为 `local-notes` 的本地技能。请替换成真实的顶层目录名。可以重复使用 `--exclude-skill`，每次预演、应用和复验都带上相同的排除项。指定来源却省略排除项时，会考虑来源中所有符合条件的技能。

```powershell
python -I -B agent-kit.py sync --source claude --targets codex claude --exclude-skill local-notes
```

核对输出路径、已有文件和技能来源。确认后才加写入参数。备份位置应为独立的新目录。

```powershell
python -I -B agent-kit.py sync --source claude --targets codex claude --exclude-skill local-notes --apply --backup "D:\AgentBackups\first-run"
python -I -B agent-kit.py verify --source claude --targets codex claude --exclude-skill local-notes --manifest "D:\AgentBackups\first-run"
```

同步支持 Codex、Claude、Kimi、OpenCode 和 DSH。ZCode 目前仅支持只读发现。Codex 优先使用配置目录下非空的 `AGENTS.override.md`。工具保留各自规则，在末尾管理同一段 [公共约定](CORE.md)，统一 [find-skills](FIND.md) 与 [agent-workspace-kit](SKILL.md) 两个入口，补齐其他缺少的技能。它不覆盖其他同名技能、不改密钥或 MCP 配置、不重启客户端。请用新会话验证实际加载情况。

**[查看五助手示例、发现范围、权限检查、迁移与恢复步骤](FLEET.md)**

## 30 秒试用

把下面这段放在任务前面，然后告诉助手你要做什么。

> 先核对当前可用的技能和工具。有 `find-skills` 就用它核对本地清单，没有就检查你实际可用的能力。再读现有材料和测试，用一句话告诉我改进方向与要保留的行为。能并行且有收益时，按需主动分派子代理，各层合计并发不超过 128 个，遵守平台更低的上限和原授权，由主代理整合验证。只改我指定的范围，结束后给出实际变动、验证证据和未验证项。看不到的内容不要猜。

例如，你想让助手改善一个已有项目的首次使用体验。一个合适的开场是：

> 我会先用 `find-skills` 核对技能清单，再检查现有代码和测试。优先让已有项目也能直接使用，保留原来的启动方式。

只有本次会话真的提供该能力时，才应这样说。没有技能系统的助手可以直接核对用户提供的材料。简单问答无需汇报流程。

## 按使用方式接入

| 你在用什么 | 从哪里开始 |
| --- | --- |
| 网页聊天、手机助手 | 复制 [PROMPT.md](PROMPT.md)，填入任务、允许范围和验收方法 |
| 支持 SKILL.md 的客户端 | 阅读 [SKILL.md](SKILL.md)，按客户端要求放进名为 `agent-workspace-kit` 的技能目录 |
| 支持项目指令的助手 | 将 SKILL.md 正文合并到已有项目指令中，保留原有约束 |
| 本地编程或办公助手 | 用下方 `agent.py` 检查现有目录，无需迁移 |
| 自建 Agent、团队工具 | 读取 `--start --json`，将返回的 prompt 和任务边界传给执行者 |
| Windows 多助手用户 | 按 [Windows 指南](WINDOWS.md) 创建独立空间，Kimi 启动器是可选示例 |

### 每次任务的五步流程

| 阶段 | 助手要做的事 | 用户可以核对什么 |
| --- | --- | --- |
| 盘点能力 | 确认工具是否可用，区分本次执行、辅助参考、保留待用 | 有没有假装调用、擅自安装 |
| 阅读现状 | 检查实现和测试、原稿和来源、字段和样本 | 结论有没有依据 |
| 约定范围 | 说明改进目标、允许路径和必须保留的行为 | 有没有偏离要求 |
| 执行与复验 | 先记录基线，再做改动并复验 | 哪些文件变了，测试有没有跑 |
| 交付 | 说明结果、缺口和恢复方法 | 哪些结论仍需确认 |

## 本地工具

仅需 Python 3.10+ 标准库。下列命令在解压目录运行，以相邻的 `my-project` 为例。把路径换成自己的项目目录。Windows 也可用 `py -3`，macOS 和 Linux 常用 `python3`。

```sh
python -I -B agent.py ../my-project --start
python -I -B agent.py ../my-project --brief --allow docs --allow README.md
python -I -B agent.py ../my-project --review --allow docs --allow README.md
```

1. **盘点**。`--start` 只检查文件名和元数据，显示项目中的技能目录、常见规则入口、测试线索和可复制的开工说明。不会执行脚本、读取技能正文或测试代码。项目文件无法说明客户端实际加载了哪些工具，仍需在会话内核对。
2. **约定**。复制 `--brief` 输出，附上任务和验收方法。`--allow` 可重复，表示精确的相对路径及其子项，按大小写匹配。`.` 表示整个项目。不要用通配符。
3. **复核**。启动 `--review`，等到提示基线已就绪，再让助手动手。完成后回到原终端按 Enter。关闭终端会丢失内存基线。范围应与上一步保持一致。

例如，只允许改 `docs`。如果助手新增使用说明，但还有人改了依赖清单，你会看到类似结果：

```text
范围内 added "docs/start.md"
范围外 modified "package.json"
观察到 2 项文件变化，其中范围外 1 项。
```

先核实是谁做了改动。工具不会撤销文件，也无法判断变化来自哪个进程。

### 机器可读输出

```sh
python -I -B agent.py ../my-project --start --json
python -I -B agent.py ../my-project --json
```

第一条返回本地技能目录、候选测试数量、规则入口和开工提示。第二条只返回统计和常见规则入口。所有模式支持 `--json`。复核模式仍需通过标准输入确认，等待提示写往标准错误流。

| 退出码 | 含义 |
| --- | --- |
| 0 | 命令成功。复核时表示在已检查部分未观察到范围外变化 |
| 1 | 复核发现范围外文件变化 |
| 2 | 参数错误、扫描中断或未收到确认，不能视为通过 |

## 你需要知道的限制

- 本地工具只观察选中的目录。不会拦截写入、追踪外部操作、监控网络或强制执行提示词。它无法发现两次扫描之间发生后又恢复的变化，也不追踪空目录。
- 默认跳过 `.git`、`.hg`、`.svn`、`node_modules`、`.venv`、`__pycache__` 目录，以及链接、多硬链接文件和特殊文件。查看 `ignored` 和 `skipped` 计数。目录名大小写按原样比较。
- 复核用 SHA-256 在内存中比较普通文件。大于 64 MiB 的文件和部分敏感文件名仅比较大小、修改时间和模式，可能漏掉保留元数据的修改。敏感文件名是有限的启发式清单。工具可能读取其他私密文件，请只选择有权检查的本地项目。避免扫描云盘、网络盘或正在被不可信程序修改的目录。
- 脚本不会联网、持久化基线或输出文件正文，但路径、规则名和目录名也可能敏感。分享报告前请脱敏。
- 支持指令的助手才可能自动加载规则。客户端集成和操作系统隔离需分别验证。首次使用先拿一个小目录试跑。

## 开发与测试

```sh
python -B -W error -m unittest test_agent test_start test_flow
```

多助手管理模块另用 `python -B -W error -m unittest test_fleet test_guard test_discovery test_commands` 检查。通用测试包含真实子进程的两阶段对比。Windows 专用测试另见 [WINDOWS.md](WINDOWS.md)，需在非 C 盘普通目录运行。测试会在源码旁创建并清理临时目录。

欢迎提交适配经验。请附操作系统、客户端版本、最小复现、预期与实际结果。不要提交真实密钥、聊天记录或个人配置。
