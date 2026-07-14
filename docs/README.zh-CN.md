# Memory Harbor 中文说明

Memory Harbor 是一个面向 Codex、Claude Code、Gemini CLI 和 OpenCode 的本地优先 Markdown 记忆库。它用可审查的文件保存当前上下文、决策、进度、踩坑、项目状态和 runbook，不依赖数据库、向量服务或后台抓取进程。

## 复制给 Agent 安装

把下面这段交给具备终端与文件权限的 coding agent：

```text
请在这台机器上安装 Memory Harbor：https://github.com/qiontoo/memory-harbor

你可以在 ~/.memory-harbor 创建知识库，并且只能修改各 Agent 全局指令文件中 Memory Harbor 自己管理的标记块；不要请求管理员权限。

执行要求：
1. 修改前先读取仓库的 README.md、SECURITY.md 和 scripts/memory_harbor.py。
2. 如果 ~/.memory-harbor 不存在，优先用 `gh repo clone qiontoo/memory-harbor ~/.memory-harbor`，没有 GitHub CLI 时用 `git clone https://github.com/qiontoo/memory-harbor.git ~/.memory-harbor`。
3. 如果目标目录已经存在，先确认它确实是 Memory Harbor 仓库；禁止删除、覆盖、reset 无关目录或未提交修改。
4. 选择可用的 Python 3.9+，先运行 `python scripts/memory_harbor.py verify`。
5. 运行 `python scripts/memory_harbor.py install --agent all --dry-run` 预览，再运行不带 `--dry-run` 的命令安装。
6. 保留现有 AGENTS.md、CLAUDE.md、GEMINI.md 内容；只允许安装器维护 `memory-harbor:start` 到 `memory-harbor:end` 之间的块，并在修改已有文件前创建备份。
7. 安装后再次验证。禁止导入聊天原文、token、密码、cookie、账号导出、.env 或私钥。
8. 最终报告知识库路径、修改的指令文件、备份、验证结果和后续更新命令；若前提缺失或路径有歧义，在写入前停止并给出证据。
```

## 手动安装

```bash
git clone https://github.com/qiontoo/memory-harbor.git ~/.memory-harbor
cd ~/.memory-harbor
python scripts/memory_harbor.py verify
python scripts/memory_harbor.py install --agent all --dry-run
python scripts/memory_harbor.py install --agent all
```

安装器会保留已有全局规则、创建时间戳备份，并且支持幂等更新与卸载。详细说明见 [安装文档](INSTALLATION.md)、[架构](ARCHITECTURE.md) 和 [安全模型](SECURITY-MODEL.md)。

## 日常同步与更新

Memory Harbor 不会在后台自动上传。修改私有知识库后，显式运行经过校验的同步命令：

```powershell
.\sync.ps1 -Message "docs: update project memory"
```

macOS 或 Linux：

```bash
./sync.sh "docs: update project memory"
```

同步脚本会先校验、拉取并 rebase `origin/main`、创建提交，再推送；只想创建本地提交时使用 `-NoPush` 或 `--no-push`。个人知识库应始终使用私有仓库，公开的 Memory Harbor 只保存脱敏模板和合成示例。

拉取模板更新后，重新运行校验和安装即可刷新各 Agent 的托管指针：

```bash
git pull --ff-only
python scripts/memory_harbor.py verify
python scripts/memory_harbor.py install --agent all
```
