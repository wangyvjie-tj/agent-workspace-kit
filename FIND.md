---
name: find-skills
description: At the start of every turn, inventory available local skills and tools, then select execution depth before acting.
---

# 本地技能发现与调度

每轮先核对宿主暴露的完整技能清单。可见范围内每项都进入 ACTIVE，再指定唯一状态。

- EXECUTE：读完整技能，按任务执行相应工作流。用户明确点名的技能优先执行。
- SUPPORT：只查与当前问题有关的约束、示例或参考。
- HOLD：本轮纳入清单但不运行，不能把未执行的脚本描述为已运行。

核对 EXECUTE + SUPPORT + HOLD = ACTIVE。将宿主工具和磁盘目录分开记录，插件、内部技能、嵌套技能避免重复计数。缺少发现接口时只报告可核实的范围，不虚构加载状态。按需调用 agent-workspace-kit，先查依据和验收条件，再做改动。

以本机权限和用户指令为准。只做本地发现。无合适技能且确需扩展时，先说明缺口、来源和安装影响，得到授权后再联网或安装。不得自动执行发现的脚本、复制密钥或改变其他客户端。
