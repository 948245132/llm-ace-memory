**中文 (当前)** · [English](./FORGETTING_POLICY_EN.md) · [返回 README](./../README.md) · [架构规范](./ARCHITECTURE_CN.md)

# 遗忘机制与记忆衰减规范（Forgetting & Active Decay Policy）

> **核心原则：结构化遗忘 ≠ 物理删除（[RD-Forget, `arXiv:2609.10263`](https://arxiv.org/abs/2609.10263)），主动清理合并 > 无限追加（[Filesystem-Based Memory, `arXiv:2607.26637`](https://arxiv.org/abs/2607.26637)）。**

在长期运行的 LLM Agent 系统中，**「记住一切」往往比「记不住」更危险**。当过期规则、历史调试草稿和已完结里程碑不断堆积进 Prompt，系统会迅速遭遇 **上下文腐烂（Context Rot）**、**新旧规则冲突** 与 **Token 成本失控**。

本规范定义了 `llm-ace-memory` 的 **四层差异化遗忘模型**、**触发阈值**、**零 Token 屏蔽协议（RD-Forget）** 以及 **历史唤醒与回滚恢复机制**。

---

## 一、遗忘架构全景流程

```mermaid
flowchart TD
    IN["新信息 / 任务产出进入系统"] --> Q0{"是否属于核心红线 (L0 Core)?"}
    Q0 -- "是" --> K0["L0 永不遗忘 (decay = 0.0 / 仅人工可改)"]
    Q0 -- "否" --> Q1{"属于哪一层记忆?"}

    Q1 -- "L1 任务草稿纸" --> S1{"任务已关闭 或 超时 > 72h?"}
    S1 -- "否" --> KEEP1["保留在 scratchpad.json"]
    S1 -- "是" --> PRUNE1["物理清理 (短期工作内存释放)"]

    Q1 -- "L2 活跃前沿" --> S2{"active_state.md > 4500 字符?"}
    S2 -- "否" --> KEEP2["留在 L2 热区"]
    S2 -- "是" --> SNAP2["生成滚动回滚快照"] --> COLD2["旧节原文迁入 99_cold/milestones_archive.md (热区降为 0 Token)"]

    Q1 -- "L3 ACE Playbook" --> S3{"判定演化事件"}
    S3 -- "同域重复 ADD (Jaccard >= 0.45)" --> DEDUP["丢弃重复行 -> 原规则 helpful + 1"]
    S3 -- "同域冗余 MERGE (四重护栏通过)" --> MERGE["旧规则标 merged_into -> 移入冷区"]
    S3 -- "harmful >= 3 且 harmful > helpful" --> RETIRE["自动标 retired_harmful -> 移入冷区"]
    S3 -- "人工/Curator 显式 RETIRE" --> RETIRE2["标 retired -> 移入冷区"]

    COLD2 --> MASK["99_cold/ 默认 0 Token 屏蔽 (RD-Forget)"]
    MERGE --> MASK
    RETIRE --> MASK
    RETIRE2 --> MASK

    MASK -. "按需历史溯源: pack --mode history" .-> RECALL["在 UNTRUSTED_ARCHIVE_DATA 围栏内解封"]
```

---

## 二、四层差异化遗忘矩阵

| 记忆层级 | 对应存储文件 | 衰减策略 | 遗忘方式 | 默认 Prompt 占用 | 是否可溯源恢复 |
|---|---|---|---|---|---|
| **L0 Core（核心铁律）** | `10_core/core_rules.md`<br>`10_core/core_compact.json` | **`decay = 0.0`**（永不自动遗忘） | 严禁被 `slim`、`RETIRE` 或任何归档覆盖；仅允许人工显式修改 | 始终常驻（建议 ≤ 2.5K 字符） | Git 版本历史 |
| **L1 Scratchpad（任务草稿纸）** | `20_active/scratchpad.json` | **短时 TTL 衰减**（任务级） | 任务执行 `--close-task` 标记 `done` 后，或超过 `72h` 未更新时，在 `slim` / `post-task` 中直接清理 | 仅注入当前 `--task` | 已提炼规则进入 L3，过程草稿无需保留 |
| **L2 Active Frontier（活跃前沿）** | `20_active/active_state.md` | **硬容量天花板淘汰**（默认 `4500` 字符） | 超限时保留前 2 个核心节（当前焦点 + 最新基线），其余旧节先快照后**原文迁入** `99_cold/milestones_archive.md` | 严格 ≤ 4.5K 字符 | ✅ 100% 保留，可通过 `--mode history` 解封 |
| **L3 ACE Playbook（策略规则库）** | `30_rules/rules_compact.jsonl` | **实战优胜劣汰 + 语义折叠** | ① 重复 `ADD` 折叠为 `helpful+1`<br>② 冗余规则 `MERGE` 后旧条目转 `merged_into:<id>`<br>③ 误导规则 `harmful >= 3` 且 `> helpful` 自动转 `retired_harmful` | 仅注入 `active` 条目并按净战绩排序 | ✅ 100% 保留溯源，写入 `99_cold/superseded_rules.md` |
| **99_cold（冷归档区）** | `99_cold/milestones_archive.md`<br>`99_cold/superseded_rules.md` | **RD-Forget 静默屏蔽** | 永不物理删除，但在默认 `pack --mode task` 中彻底屏蔽 | **0 Token** | ✅ 按需唤醒（`--mode history` / `--include-superseded`） |

---

## 三、L3 ACE Playbook 的四种主动遗忘机制

### 1. 语义去重折叠（Deduplication Folding）
当任务后提议新增 `ADD` 规则时，合并器计算它与同域所有现役规则的词元 Jaccard 相似度：

$$\text{Jaccard}(A, B) = \frac{|T(A) \cap T(B)|}{|T(A) \cup T(B)|}$$

当 $\text{Jaccard} \ge 0.45$ 时，遗忘重复新增请求，转而给既有规则执行 `helpful += 1`、`hits += 1`。

### 2. 实战负反馈自动退役（Battle-Score Auto-Retirement）
任务装配按 **ACE 净战绩公式** 降序排列：

$$\text{NetScore} = \text{helpful} - 2 \times \text{harmful}$$

当规则满足 `harmful >= 3` 且 `harmful > helpful` 时，自动切换为 `retired_harmful`（默认 0 Token，移入 `99_cold/superseded_rules.md`）。也可随时手动打负分：

```bash
ace-mem vote <RULE_ID> --harmful
```

### 3. 四重护栏精炼合并（Guarded Merge Forgetting）
同域冗余规则必须同时通过 **同域交集 + 最低词重叠 (`>= 0.08`) + 反占位符 ID + 严格压缩长度** 四重护栏才会合并，旧规则标记为 `merged_into:<NEW_ID>` 退出热区。

### 4. 显式作废与 `[SUPERSEDED]` 拦截
通过 `RETIRE` 算子或在规则中标记 `[SUPERSEDED`，即可在默认 `pack --mode task` 中彻底静默过期经验。

---

## 四、按需唤醒、回滚安全网与调参

```bash
# 按需解封冷归档里程碑与退役/合并规则
ace-mem pack --mode history --query <keyword>

# 含冷归档与退役规则的零显存混合检索
ace-mem search <keyword> --include-superseded
```

- **滚动快照**：每次瘦身/合并前自动保存至 `<vault>/.ace_memory/backups/`（默认最多保留 `20` 份）。
- **复活误退役规则**：在 `rules_compact.jsonl` 中将 `"state":"retired_harmful"` 改回 `"state":"active"` 并重置 `"harmful":0`，再执行 `ace-mem vault-sync`。
- **关键配置项**（`ace_memory.config.json`）：`active_frontier_max_chars` (`4500`)、`scratchpad_stale_hours` (`72`)、`dedup_jaccard_threshold` (`0.45`)、`auto_retire_harmful_min` (`3`)、`max_rolling_backups` (`20`)。
