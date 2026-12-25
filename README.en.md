# Agent Workspace Kit

[中文](README.md) · [Download the latest release](https://github.com/wangyvjie-tj/agent-workspace-kit/releases/latest) · [Task template](#copy-this-into-any-chat)

**Switch AI assistants without rebuilding your workflow.**

Discover local AI tools, share rules and missing skills across assistants, and check which files changed after a task. Works with existing folders, including projects without Git. Python standard library only. No model API key required.

| Question | Tool |
| --- | --- |
| Which assistants are on this machine? | `discover` groups evidence from known locations, apps and processes |
| What is missing on another assistant? | `doctor` compares skill inventories and `sync` previews changes |
| Did anything outside the agreed folder change? | `agent.py --review` compares local files before and after a task |

In one Windows run, Codex, Claude Code, Kimi Code, OpenCode and DSH NEXT went from 58, 58, 58, 6 and 57 top-level skill entries to 59 each. The manifest check verified 15,281 file writes and the next preview found zero changes. These counts measure files on disk. Confirm actual loading in a fresh client session.

## Parallel work

The shared instructions encourage delegation when independent tasks benefit from it. Across the entire task, run at most **128 subagents concurrently** and respect any lower user or host limit. All subagents inherit the original scope. The lead integrates and verifies their work. This policy does not change host settings, enable persistent sessions or launch workers by itself.

## Discover installed assistants

Run `python -I -B agent-kit.py discover` and `python -I -B agent-kit.py doctor` with Python 3.12+. These commands are read-only. A config directory alone does not prove installation. Windows includes process names, Start menu and uninstall entries. Other platforms rely mainly on known paths and PATH.

Start with `python -I -B agent-kit.py sync --targets codex claude`. This previews the common rule block and the two bundled workflow entries only. The kit does not bundle a personal skill library. Existing versions of the two entries are backed up before replacement on apply.

To also copy missing skills, specify a trusted source. For example, `python -I -B agent-kit.py sync --source claude --targets codex --exclude-skill local-notes` skips one top-level skill. Substitute a real directory name. Repeat the flag for each exclusion and use the same options for preview, apply, doctor and verify. With a source, a missing exclusion stops the command. Omitting the flag includes all eligible source skills. Exclusions leave existing copies intact.

ZCode supports discovery only. Codex prefers a nonempty `AGENTS.override.md` under its configured home. Review the resolved paths and trust the skill source before applying. Sync manages one shared rules section and two skill entries, preserving other same-name skills. The five write adapters cover Codex, Claude, Kimi, OpenCode and DSH. See [multi-agent management](FLEET.md) for explicit writes, backups, verification and recovery. No services are restarted.

## Refresh selected entries

Preview a specific update without reapplying the bundled templates. Replace the example names with an existing skill folder and a named rule block. Either option works on its own, and both can be repeated.

```sh
python -I -B agent-kit.py refresh --source codex --targets claude --skill example --block local-docs
```

`--skill` replaces the existing `SKILL.md` including its metadata. Review tool permissions and local changes first. Scripts and support files stay untouched. `--block` copies the section between `<!-- local-docs:begin -->` and `<!-- local-docs:end -->`, appending it if missing. The target needs read access to any referenced library. Duplicate, nested or unbalanced markers stop the update.

To apply, add `--apply --backup NEW_DIRECTORY` with a new absolute path outside the managed folders. Check the result with `python -I -B agent-kit.py verify --manifest-only NEW_DIRECTORY`. Repeating the original preview should show `Files 0`.

## Copy this into any chat

> Check which skills and tools are available in this session. Use find-skills for local discovery if available. Otherwise use the platform's own list and state any limits. Decide what to run, what to consult and what to leave unused. Read the existing work and its tests or sources. In one sentence, explain the intended improvement and what you will preserve. Delegate independent work when useful and allowed, with at most 128 concurrent subagents across all levels. Respect lower limits, keep permissions unchanged, and integrate and verify the results. Only change the agreed scope. Ask before deleting, installing, sending data or expanding access. Finish with actual changes, evidence, unverified items and recovery steps.
>
> Task: …  
> Allowed changes: …  
> Acceptance checks: …

For example, ask for a clearer installation guide, allow changes to docs and README.md, and require checking relative links. For a spreadsheet, request a new summary file and require the original row count to be verified.

## Optional local review

Run with Python 3.10+ from the extracted kit directory. Replace the example project path. The human-readable CLI currently uses Chinese. JSON field names are in English.

```sh
python -I -B agent.py ../my-project --start --json
python -I -B agent.py ../my-project --review --allow docs --allow README.md --json
```

The first command checks names and metadata for project instructions, SKILL.md directories and possible tests. It does not load skills or run tests. Check actual runtime capabilities inside the assistant.

For review, wait for the Enter prompt on stderr, run your task in another window, then press Enter in the original terminal. The baseline stays in memory. Each allowed path matches itself and its descendants, case sensitively. Use a dot for the whole project. Exit codes are 0 for success, 1 for observed out-of-scope changes and 2 for errors or cancellation.

This is a local comparison, not access enforcement. It cannot attribute changes, inspect other directories or catch changes reverted between scans. Links, special files and common dependency or VCS directories are skipped. Check skipped and ignored counts. Files larger than 64 MiB and selected sensitive filenames use metadata only. Other regular files are read locally for hashing. Paths can be private. Review reports before sharing.

The original [Windows setup](WINDOWS.md) and [migration guide](MIGRATION.md) are separate optional resources in Chinese. See the [main README](README.md) for tests and details.
