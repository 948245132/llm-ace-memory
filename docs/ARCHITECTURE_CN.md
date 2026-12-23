**中文 (当前)** · [English](./ARCHITECTURE.md) · [返回 README](./../README.md) · [AI 部署手册](./../AI_BOOTSTRAP.md)

# 技术架构规范（Architecture Specification）

本文档定义 `llm-ace-memory` 的双区存储规范、四层记忆结构、ACE 增量 Delta 协议以及八重确定性防坍缩安全护栏。

---

## 一、Obsidian 人机双区隔离架构

整个记忆库严格划分为两个顶层目录，彻底杜绝人类设计稿与 AI 机器内存互相污染：

| 分区 | 面向受众 | 语言策略 | 维护者 | 用途 |
|---|---|---|---|---|
| `01_Human_Gallery/` | 人类开发者 | 可自由切换（`--lang zh` 或 `--lang en`） | 人类 + 可选 `vault-sync` 正文双链增强 | 设计文档、架构草图、可视化工具与工坊导航 |
| `02_AI_MEMORY/` | LLM 与 Agent | 默认纯英文（`ai_english_only: true`） | `ace-mem` CLI 与任务后 ACE 引擎自主维护 | 紧凑 JSON/JSONL 内存、硬上限活跃前沿、ACE Playbook 与冷归档 |

将 `02_AI_MEMORY/` 保持纯英文并采用固定 Schema JSON/JSONL，既能提升 Tokenizer 信息密度，也能在云端与本地异构模型切换时避免自由文本笔记的迁移掉点（参考 LinkedIn 模型升级迁移研究 [`arXiv:2609.05339`](https://arxiv.org/abs/2609.05339)）。

---

## 二、四层操作系统级记忆架构

| 层级 | 核心文件 | 衰减与生命周期 | 上下文预算策略 |
|---|---|---|---|
| **L0 Core** | `10_core/core_rules.md`、`10_core/core_compact.json` | `decay = 0.0`（永不自动归档或退役） | 始终置顶注入；任何归档/规则绝不可覆盖 L0 红线 |
| **L1 Scratchpad** | `20_active/scratchpad.json` | 任务级短期内存；关闭任务或超 `72h` 自动清理 | 按 `--task` 注入；`pack` 时自动记录 `_packed_rule_ids` |
| **L2 Active Frontier** | `20_active/active_state.md`、`20_active/contracts.json` | 严格硬上限 `4500` 字符；超限旧节自动原文迁入 `99_cold/milestones_archive.md` | `task`/`history` 必装；`contracts.json` 走 Route A 精确查表 |
| **L3 ACE Playbook + Cold** | `30_rules/rules_compact.jsonl`、`99_cold/*` | 仅通过 Delta Ops 原子演化；`99_cold/` 默认 0 Token 屏蔽（[RD-Forget, `arXiv:2609.10263`](https://arxiv.org/abs/2609.10263)） | 按 `(helpful - 2*harmful, hits, valid_from)` 降序装入 `<!-- UNTRUSTED_ARCHIVE_DATA -->` 围栏 |

---

## 三、ACE Playbook 条目 Schema（`rules_compact.jsonl`）

`02_AI_MEMORY/30_rules/rules_compact.jsonl` 中每一行是一条独立的原子 JSON 记录（借鉴 [ACE, ICLR 2026, `arXiv:2510.04618`](https://arxiv.org/abs/2510.04618)）：

```json
{
  "id": "ACE-backend-001",
  "section": "pitfall",
  "scope": "global",
  "domains": ["backend"],
  "state": "active",
  "helpful": 3,
  "harmful": 0,
  "hits": 4,
  "valid_from": "2026-01-15",
  "rule": "Always pass explicit timeout=15 to outbound HTTP requests to prevent worker hangs.",
  "ref": "ace:fix-http-timeout",
  "compacted_by": "qwen3:8b"
}
```

合法状态迁移：
- `active`：现役条目，参与 `pack --mode task`
- `partial-superseded`：现役但带部分替代提示
- `merged_into:<target_id>`：已合并至更精炼条目（默认 0 Token，保留血缘，借鉴 [MoM, `arXiv:2609.25054`](https://arxiv.org/abs/2609.25054)）
- `retired_harmful`：当 `harmful >= auto_retire_harmful_min` 且 `harmful > helpful` 时自动退役至冷区
- `retired`：由 Curator 或人工显式退役

---

## 四、ACE Delta Ops 增量更新协议

执行 `ace-mem post-task` 时，Reflector + Curator LLM **严禁全文重写 `rules_compact.jsonl`**，只允许输出紧凑 JSON 增量对象：

```json
{
  "root_cause": "Concrete single-sentence root cause with exact API or threshold.",
  "votes": [
    {"id": "ACE-backend-001", "tag": "helpful"}
  ],
  "delta_ops": [
    {
      "op": "ADD",
      "section": "pitfall",
      "scope": "global",
      "domains": ["backend"],
      "rule": "Concrete rule (24..210 chars) preserving exact API/threshold."
    },
    {
      "op": "MERGE",
      "source_ids": ["ACE-backend-001", "ACE-backend-004"],
      "merged_id": "Merged-HttpTimeouts",
      "section": "pitfall",
      "scope": "global",
      "merged_rule": "Shorter lossless combined rule."
    }
  ]
}
```

支持五种原子算子：`ADD`、`VOTE`、`MERGE`、`RETIRE`、`PROMOTE`。

---

## 五、八重确定性安全护栏（`apply_ace_deltas` & `pack_context`）

即使采用 7B–9B 轻量本地模型担任 Curator，所有落盘变更都必须通过 8 道纯 Python 确定性护栏：

1. **变更前自动快照**：每次瘦身/合并前写入 `.ace_memory/backups/`，并按 `max_rolling_backups` 滚动淘汰。
2. **同域 Jaccard 语义去重**：新增 `ADD` 若与同域现役规则词元相似度 `>= 0.45`，丢弃重复行并转化为原规则 `helpful + 1`。
3. **负战绩自动退役**：规则达到 `harmful >= 3` 且 `harmful > helpful` 时自动转入 `retired_harmful`（移入冷区，0 Token）。
4. **合并四重硬护栏**：硬同域交集 + 最低词重叠 (`>= 0.08`) + 拒绝占位符 ID（如 `Merged-Topic`）+ 必须严格缩短总字符数。
5. **项目专有词晋升隔离**：命中 `project_guard_terms` 的规则严禁晋升为 `scope: global`。
6. **机器区纯英文门禁**：`ai_english_only: true` 时拒绝含汉字文本进入 `02_AI_MEMORY/`。
7. **硬预算拒绝静默截断 + 权威隔离围栏**：必需上下文超 `--budget` 直接报错返回 `REQUIRED_CONTEXT_OVER_BUDGET`；归档内容强制包裹 `<!-- UNTRUSTED_ARCHIVE_DATA -->` 防止权威坍缩（[`arXiv:2608.01679`](https://arxiv.org/abs/2608.01679)）。
8. **防本地模型死循环与零空闲显存**：Ollama 请求强制设置 `num_predict` 与 `repeat_penalty`，跑完立刻发送 `keep_alive: 0` 释放至 `0 GB`。
