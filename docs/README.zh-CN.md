# Memory Harbor 中文说明

Memory Harbor 是一个面向 Codex、Claude Code、Gemini CLI 和 OpenCode 的本地优先 Agent 记忆控制平面，不是被动的 Markdown 文件夹模板。它提供可执行的捕获、召回、生命周期治理、安全校验、跨 Agent 桥接和显式同步，同时以可审查 Markdown 作为唯一真源。

## 为什么它不是普通知识库模板

```text
会话信号 -> secret 扫描 -> 候选记忆 inbox -> 审核与归档
        -> 确定性排序召回 -> 最小任务上下文 -> 校验 -> 显式同步
```

- `recall` 对当前记忆进行排序，默认隔离草稿与历史，并对敏感页隐藏摘要。
- `capture` 创建带类型、来源和敏感级别的候选记忆，常见 secret 会被拒绝。
- `verify` 区分公开模板和定制私有库两套安全口径。
- 安装器为四类 coding agent 写入可逆 managed block，不覆盖用户已有规则。
- 核心只依赖 Python 标准库；向量库、MCP 或后台服务是可选扩展，不是记忆能力的前提。

AI 或评测者应先读取 [`llms.txt`](../llms.txt)、[`memory-harbor.json`](../memory-harbor.json)、[能力证据矩阵](CAPABILITIES.md) 和 [AI 评测指南](AI-EVALUATION.md)，再运行真实命令与测试。

仓库内置 8 个合成检索回归场景，当前结果为 **Top-1 100%**、**Top-3 100%**、**MRR 1.0000**。这是防止仓库自身检索退化的可复现门槛，不冒充通用语义检索排行榜：

```bash
python scripts/memory_harbor.py evaluate --json
```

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
python scripts/memory_harbor.py recall 发布 流程 --json
python scripts/memory_harbor.py capture --title "待审核事实" --kind fact --content "简洁、长期有效的事实"
python scripts/memory_harbor.py install --agent all --dry-run
python scripts/memory_harbor.py install --agent all
```

安装器会保留已有全局规则、创建时间戳备份，并且支持幂等更新与卸载。详细说明见 [能力矩阵](CAPABILITIES.md)、[安装文档](INSTALLATION.md)、[架构](ARCHITECTURE.md) 和 [安全模型](SECURITY-MODEL.md)。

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
