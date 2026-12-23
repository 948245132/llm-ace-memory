# 遗忘机制与记忆衰减规范（Forgetting & Active Decay Policy）

> **核心原则：结构化遗忘 ≠ 物理删除（Structured Forgetting ≠ Deletion），主动清理合并 > 无限追加（Active Cleanup & Merge > Unbounded Append）。**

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

不同层级的记忆承担不同的工程职责，因此采用完全不同的衰减率与遗忘机制：

| 记忆层级 | 对应存储文件 | 衰减策略 | 遗忘方式 | 默认 Prompt 占用 | 是否可溯源恢复 |
|---|---|---|---|---|---|
| **L0 Core（核心铁律）** | `10_core/core_rules.md`<br>`10_core/core_compact.json` | **`decay = 0.0`**（永不自动遗忘） | 严禁被 `slim`、`RETIRE` 或任何归档覆盖；仅允许人工显式修改 | 始终常驻（建议 ≤ 2.5K 字符） | Git 版本历史 |
| **L1 Scratchpad（任务草稿纸）** | `20_active/scratchpad.json` | **短时 TTL 衰减**（任务级） | 任务执行 `--close-task` 标记 `done` 后，或超过 `72h` 未更新时，在 `slim` / `post-task` 中直接清理 | 仅注入当前 `--task` | 已提炼规则进入 L3，过程草稿无需保留 |
| **L2 Active Frontier（活跃前沿）** | `20_active/active_state.md` | **硬容量天花板淘汰**（默认 `4500` 字符） | 超限时保留前 2 个核心节（当前焦点 + 最新基线），其余旧节先快照后**原文迁入** `99_cold/milestones_archive.md` | 严格 ≤ 4.5K 字符 | ✅ 100% 保留，可通过 `--mode history` 解封 |
| **L3 ACE Playbook（策略规则库）** | `30_rules/rules_compact.jsonl` | **实战优胜劣汰 + 语义折叠** | ① 重复 `ADD` 折叠为 `helpful+1`<br>② 冗余规则 `MERGE` 后旧条目转 `merged_into:<id>`<br>③ 误导规则 `harmful >= 3` 且 `> helpful` 自动转 `retired_harmful` | 仅注入 `active` 条目并按净战绩排序 | ✅ 100% 保留溯源，写入 `99_cold/superseded_rules.md` |
| **99_cold（冷归档区）** | `99_cold/milestones_archive.md`<br>`99_cold/superseded_rules.md` | **RD-Forget 静默屏蔽** | 永不物理删除，但在默认 `pack --mode task` 中彻底屏蔽 | **0 Token** | ✅ 按需唤醒（`--mode history` / `--include-superseded`） |

---

## 三、L3 ACE Playbook 的四种主动遗忘机制

为了根治传统 LLM 记忆中常见的 **规则爆炸（Bloat）** 与 **全文重写坍缩（Context Collapse）**，L3 层从不一次性重写整个规则库，而是通过四种原子遗忘机制让 Playbook 保持高信噪比：

### 1. 语义去重折叠（Deduplication Folding）
当任务后 `Reflector + Curator` 提议新增一条 `ADD` 规则时，确定性合并器 `apply_ace_deltas()` 会计算它与同域所有现役规则的词元 **Jaccard 相似度**：

$$\text{Jaccard}(A, B) = \frac{|T(A) \cap T(B)|}{|T(A) \cup T(B)|}$$

- 当 $\text{Jaccard} \ge 0.45$（默认 `dedup_jaccard_threshold`）时，系统**遗忘这条重复文本的新增请求**，转而给命中的既有规则执行 `helpful += 1`、`hits += 1`。
- **效果**：高频有效的经验排名越来越靠前，而规则总数不会无意义膨胀。

### 2. 实战负反馈自动退役（Battle-Score Auto-Retirement）
每条规则在任务装配时按 **ACE 净战绩公式** 降序排列：

$$\text{NetScore} = \text{helpful} - 2 \times \text{harmful}$$

有害反馈权重是正向反馈的 **2 倍**（一条错误经验造成的返工代价远大于一条好经验的收益）。一旦某条规则满足：

$$\text{harmful} \ge 3 \quad \text{且} \quad \text{harmful} > \text{helpful}$$

系统会立即将其状态切换为 `retired_harmful`：
- 不再参与默认 `pack --mode task`（Prompt 占用降为 **0 Token**）；
- 自动投影至 `99_cold/superseded_rules.md` 留档审计；
- 同样支持通过 CLI 手动打负分加速淘汰：
  ```bash
  ace-mem vote <RULE_ID> --harmful
  ```

### 3. 四重护栏精炼合并（Guarded Merge Forgetting）
当同领域出现多条碎片化、高度重叠的规则时，Curator 可提交 `MERGE` Delta Op。只有**同时通过四道确定性 Python 护栏**才会执行合并遗忘：
1. **硬同域交集**：源规则必须至少共享 1 个相同 `domain`；
2. **最低词重叠度**：源规则间词元重叠 `Jaccard >= 0.08`（防止小模型把毫不相干的规则乱合）；
3. **反占位符拦截**：拒绝 `Merged-Topic`、`Merged-Rule` 等模板占位 ID；
4. **严格长度压缩**：合并后规则字符数必须严格小于源规则长度之和。

合并成功后，旧规则标记为 `state: "merged_into:<NEW_ID>"` 退出热区，新规则继承全部 `helpful / harmful / hits` 累计战绩与 `merged_from` 血缘列表。

### 4. 显式作废与代际替换（Explicit `RETIRE` / `[SUPERSEDED]`）
当技术栈升级、接口重构导致某条历史经验彻底失效时：
- 通过 `RETIRE` Delta Op 将其标记为 `retired`；
- 或在规则文本中检测到 `[SUPERSEDED` 标记时，`pack --mode task` 也会自动过滤跳过，防止旧规范与新规范在上下文中“打架”。

---

## 四、冷归档保护、按需唤醒与滚动回滚

### 1. RD-Forget：遗忘但永不失忆
默认情况下，所有进入 `99_cold/` 的历史里程碑与退役/合并规则消耗 **0 Token**。当排查历史回归、审计架构演变原因时，随时可以按需唤醒：

```bash
# 按需解封冷归档里程碑与退役/合并规则（附带 UNTRUSTED_ARCHIVE_DATA 围栏）
ace-mem pack --mode history --query <keyword>

# 跨全库（含已退役规则与冷归档）零显存混合检索
ace-mem search <keyword> --include-superseded
```

### 2. 防误忘安全网：滚动回滚快照（Rolling Backups）
每次 `slim`、`explicit_note` 或 `ace_delta` 发生写入前，引擎都会自动在 `<vault>/.ace_memory/backups/` 生成时间戳快照目录。同时为了防止备份目录本身成为新的「无限追加」垃圾场，系统强制执行滚动上限（默认 `max_rolling_backups = 20`），超出后自动淘汰最旧快照。

### 3. 如何复活一条被误退役的规则
如果某条规则因偶发环境故障被误判为 `retired_harmful`，只需：
1. 在 `02_AI_MEMORY/30_rules/rules_compact.jsonl` 中找到对应 `id`；
2. 将 `"state":"retired_harmful"` 改回 `"state":"active"` 并重置 `"harmful":0`；
3. 运行 `ace-mem vault-sync` 刷新索引与 Obsidian 视图即可立即恢复。

---

## 五、遗忘策略参数调优清单

所有遗忘阈值均可在 `ace_memory.config.json` 中自由配置，无需修改源码：

```json
{
  "budgets": {
    "default_pack_chars": 16000,
    "active_frontier_max_chars": 4500,
    "scratchpad_stale_hours": 72,
    "max_rolling_backups": 20
  },
  "ace": {
    "dedup_jaccard_threshold": 0.45,
    "merge_min_jaccard": 0.08,
    "auto_retire_harmful_min": 3
  }
}
```

| 场景偏好 | 推荐调参建议 |
|---|---|
| **快速迭代 / 原型探索期**（规则变化快） | 调低 `scratchpad_stale_hours` 至 `24`，保持 `auto_retire_harmful_min = 2` 加速淘汰旧坑 |
| **长期稳定大型工程**（高严谨性） | 保持 `active_frontier_max_chars = 4500`，提高 `auto_retire_harmful_min = 3~4`，防止偶发波动误退役 |
| **小上下文窗口本地模型**（8K~16K） | 将 `default_pack_chars` 降至 `10000~12000`，`active_frontier_max_chars` 降至 `3000` |
