# 多助手管理指南

在解压目录用 Python 3.12+ 运行。命令仅用标准库。Windows 端通过本机 Windows PowerShell 查询进程、开始菜单和卸载记录。无需安装 Python 依赖，不会启动发现的客户端。

## 1. 先确认电脑上有什么

```powershell
python -I -B agent-kit.py discover
python -I -B agent-kit.py doctor
```

发现结果按产品合并，每项列出证据和可解析的配置路径。只查已知位置，不递归扫描整个硬盘。

| 证据 | 能说明什么 | 还不能说明什么 |
| --- | --- | --- |
| config | 存在已知配置目录 | 客户端仍安装或正在用它 |
| PATH | 有命令行入口 | 能否登录、执行任务 |
| app | Windows 菜单或安装记录匹配 | 是否支持代理功能 |
| running | 匹配到进程名称 | 模型可用、已重载规则 |
| IDE | 找到受支持的编辑器集成入口 | 有独立桌面应用 |

可探测 Codex、Claude、Kimi、OpenCode、DSH、Gemini、Copilot、Cursor、Windsurf、Cline、OpenClaw、Qwen 和 ZCode。后八类仅做发现。ZCode 读取 `ZCODE_HOME` 或 `~/.zcode` 的目录存在信息，不同步其配置。任意便携安装、WSL、容器、远程机器、浏览器内助手及其他用户的配置可能遗漏。Windows 以外主要检查配置目录和 PATH。

| 可同步的标识 | 优先检查 | 规则入口 |
| --- | --- | --- |
| codex | CODEX_HOME 或 ~/.codex | 非空的 AGENTS.override.md 优先，否则使用 AGENTS.md |
| claude | CLAUDE_CONFIG_DIR 或 ~/.claude | CLAUDE.md |
| kimi | KIMI_CODE_HOME 或 ~/.kimi-code | AGENTS.md |
| opencode | OPENCODE_CONFIG_DIR、XDG_CONFIG_HOME 或 ~/.config/opencode | AGENTS.md，见下文 |
| dsh | DSH_HOME 或 ~/.dsh | AGENTS.md |

Codex 的选择顺序参考 [官方说明](https://developers.openai.com/codex/guides/agents-md/)。覆盖文件不可安全读取时，先在 `discover` 中查看错误。选中该目标时工具会停止，避免把规则写到不会生效的位置。

默认使用配置目录的 skills 子目录。已存在的配置根联接解析到真实位置。OpenCode 可识别配置中配对的绝对路径，要求 instructions 指向工作区 AGENTS.md，skills 包含同一根下的 .opencode/skills。仅读取能按标准 JSON 解析的配置，带注释的 JSONC 可能回退到默认位置。**应用前逐项核对目标，路径不对就停下。**

doctor 检查规则文件、公共规则块、两个入口技能、顶层技能数、缺项和权限提示。`os_write_hint` 是当前进程的访问提示，`writable_policy` 表示本工具的盘符策略。遇到不可读或链接异常会报告错误。这些字段不能证明目标客户端的有效权限。未指定技能源时输出顶层技能名。

## 2. 初始化独立工作区

```powershell
python -I -B agent-kit.py init "D:\Agents\Demo"
python -I -B agent-kit.py init "D:\Agents\Demo" --apply
```

复用 [Windows 初始化器](WINDOWS.md)。仅选新的非 C 盘工作区。已有助手直接用 discover 和 doctor，不要对现有配置目录执行 init。

## 3. 选择技能来源并预演

### 只同步公共约定

```powershell
python -I -B agent-kit.py sync --targets codex claude
```

不加 `--source` 就不会从任何客户端复制其他技能。可以直接在已有配置根目录上预演，即使目标还没有 `skills` 目录。应用时加 `--apply --backup` 和新的备份目录。复验时也省略 `--source`。规则鼓励有收益时按需并行，所有层级合计最多同时运行 128 个子代理，服从更低的实际限制。它不会调整宿主进程数或权限。

### 从指定来源补缺

指定 `--source` 表示同意将该来源的所有合格技能纳入预演。以下命令展示五套环境的全量比较和预演。若只安装两套，删去其他标识。

```powershell
python -I -B agent-kit.py doctor --source claude --targets codex claude kimi opencode dsh
python -I -B agent-kit.py sync --source claude --targets codex claude kimi opencode dsh
```

有私人技能时，给 `doctor`、`sync` 和 `verify` 加相同的 `--exclude-skill` 参数。例如：

```powershell
python -I -B agent-kit.py sync --source claude --targets codex --exclude-skill local-notes --exclude-skill personal-drafts
```

- 用真实的顶层目录名，不区分大小写，不接受路径和通配符。两个受管入口必须保留。指定来源后，排除名在来源中找不到时会停止，避免拼写错误导致误复制。
- 排除项不计入清单、缺项和新增计划。目标已有的副本保留。两个 skill-creator 别名一并排除。参数只对当前命令生效，不写入本地配置。终端历史可能记录命令，分享前请脱敏。
- 排除只作用于技能目录，不会过滤其他文件内的引用。单独的 `migrate` 和项目检查 `agent.py` 不使用这组参数。复验清单仍检查清单中的全部文件。

确认来源可信，检查技能的脚本、许可、内嵌路径及依赖。技能会影响助手后续行为。同步时请暂停其他配置编辑，尤其是会改写全局规则的工具。

- [CORE.md](CORE.md) 定义统一流程。工具仅替换自有标记之间的文本，首次使用时在原规则末尾追加。原平台专属规则和权限继续保留。若原规则相互矛盾，仍须阅读并人工裁决。
- [FIND.md](FIND.md) 作为 find-skills 的新入口，[SKILL.md](SKILL.md) 作为 agent-workspace-kit 的入口。两者按字节校验。原有入口先备份。
- 其他技能按顶层目录名补缺。现有同名技能保留本地实现，不做双向镜像，不删除额外技能。skill-creator-claude 和 skill-creator 按同一功能统计，避免遮蔽内置技能。隐藏目录和内置 .system 不参与。
- 不复制账号、API 配置或整个客户端目录。过滤若干已知凭据文件、缓存及私钥模式，无法保证识别所有敏感信息。不要将含私密数据的目录当作技能源。预演会读取待复制文件内容，大型技能包需占用相应内存。
- 只支持本地可信目录。Windows 拒绝向 C 盘写入。受管内容下遇到链接、硬链接或特殊文件会停止。不要在不可信进程可并发改动的目录执行。

### 有选择地更新已有技能和知识库入口

`sync` 默认保留多数同名技能。若已对照两个版本，想用来源的新版替换指定入口，改用 `refresh`。它只处理显式点名的内容，不自动安装额外技能，也不会套用内置规则模板。没有 `--apply` 时只预演。

```powershell
python -I -B agent-kit.py refresh --source codex --targets claude --skill example --block local-docs
python -I -B agent-kit.py refresh --source codex --targets claude --skill example --block local-docs --apply --backup "D:\AgentBackups\selected-01"
python -I -B agent-kit.py verify --manifest-only "D:\AgentBackups\selected-01"
```

- `--skill example` 要求两端都存在该顶层目录。按字节替换其中的 `SKILL.md`，包括前置元数据。先检查工具授权、引用文件、宿主专用说明和本地修改。不会同步脚本与其他文件，不会自动做格式转换。
- `--block local-docs` 从来源规则中取出 `<!-- local-docs:begin -->` 到 `<!-- local-docs:end -->` 的完整段落，更新目标的对应段落，缺少时追加。工具会检查来源和目标中的所有规则标记。重名、嵌套、未闭合或首尾不匹配时停止，不写入文件。知识库只需共享索引入口，目标客户端需要能读取原路径。
- 两个选项都可重复，也可只用一个。示例名须换成真实名称。按原参数再次预演应显示 `Files 0`。若选中了工具自带的两个入口，请注意后续执行 `sync` 会重新套用仓库模板。使用 `verify --manifest-only` 核对本次写入和备份，不用默认模板判断自定义入口是否正确。

## 4. 写入与复验

以下沿用五助手全量预演。如果预演时省略了 `--source` 或添加了排除项，应用、复验和再次预演时保持一致。下方备份路径必须是从未使用过的新目录，且位于受管目录之外。重复执行需换一个新名称。

```powershell
python -I -B agent-kit.py sync --source claude --targets codex claude kimi opencode dsh --apply --backup "D:\AgentBackups\run-01"
python -I -B agent-kit.py verify --source claude --targets codex claude kimi opencode dsh --manifest "D:\AgentBackups\run-01"
python -I -B agent-kit.py sync --source claude --targets codex claude kimi opencode dsh
```

最后一次预演应显示 `Files 0`。无变更时不创建备份。verify 可增加 `--running` 要求 Windows 进程存在；这个检查不重启应用。没有指定 --source 时只检查公共块和两个入口。指定 --manifest 时提供备份目录，校验备份与本次写入文件的 SHA-256。不要打开来源不可信的清单。

在客户端另开会话，检查能否找到两个技能。给它一个无写入任务，例如“列出你当前能看到的技能，说明准备使用哪几项。只读，不运行外部脚本”。再按客户端记录区分已配置、已加载、已执行。旧会话可能继续使用缓存。

## 5. 迁移指定资料

```powershell
python -I -B agent-kit.py migrate "D:\Old" "D:\New" --include docs templates
python -I -B agent-kit.py migrate "D:\Old" "D:\New" --include docs templates --apply --backup "D:\AgentBackups\move-01"
python -I -B agent-kit.py verify --manifest-only "D:\AgentBackups\move-01"
```

只复制指定相对路径下的普通文件，跳过排除项，不迁移空目录、权限或时间戳。目标存在不同内容时停止。源文件不删除。账号、运行中数据库、旧缓存和 Windows 目录联接请单独参考 [迁移指南](MIGRATION.md)。

## 6. 恢复与排错

备份目录是私有文件。manifest.json 按从 0 开始的数组顺序记录目标路径、原始和新文件的 SHA-256。原文件备份以相同的数字序号命名。before 为 null 表示新增。向他人求助时不要上传清单、配置或备份。

写入并非跨客户端事务。若中断，先停下其他编辑，按清单核对每个目标。当前哈希等于 before 表示未改，等于 after 才适合按清单恢复。两者均不相同要先保留差异。对有原件的文件，核对数字备份的哈希后再恢复。新增文件先移到隔离目录，不递归删除已有技能树。再次检查配置。不要在部分写入后仅凭顶层计数判定成功。

退出码 0 表示命令正常结束，doctor 仍需逐项看结果。verify 缺项或检查失败返回非零。发生权限错误时检查真实路径、进程占用和授权范围，不要直接扩大系统权限。
