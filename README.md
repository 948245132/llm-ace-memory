# LLM Context & ACE Memory Management System (`llm-ace-memory`)

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero%20Stdlib%20Only-2ea44f)](./pyproject.toml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](./LICENSE)
[![Obsidian 2-Partition](https://img.shields.io/badge/Obsidian-2--Partition%20Vault-7C3AED?logo=obsidian&logoColor=white)](./vault_template)

> **面向 LLM 与多智能体协作的轻量级上下文工程 & 自演化记忆管理框架**  
> **四层记忆分层 × Obsidian 人机双区隔离 × 任务后按需 ACE 增量演化 × 结构化遗忘（RD-Forget）**  
> 纯 Python 3.9+ 标准库实现，零第三方依赖，零后台轮询，开箱即用。

[English README](./README_EN.md) · [详细架构规范](./docs/ARCHITECTURE.md) · [**遗忘机制与衰减规范**](./docs/FORGETTING_POLICY.md) · [Agent 接入模板](./templates/AGENTS_SNIPPET.md)

---

## 一、系统全景思维导图（Mind Map）

```mermaid
mindmap
  root(("LLM 上下文与 ACE 记忆管理系统"))
    P1["双区隔离 Obsidian 记忆库"]
      H1["01_Human_Gallery 人类视图区"]
        H1a["设计文档与需求规格"]
        H1b["可视化工具与工坊导航"]
        H1c["正文内联双链自动增强与断链校验"]
      A1["02_AI_MEMORY 机器视图区"]
        A1a["纯英文高密度表达 (可配置)"]
        A1b["固定 Schema JSON 与 JSONL 交换层"]
        A1c["跨模型无损交接 (云端与本地通用)"]
    P2["四层操作系统级记忆架构"]
      L0["L0 Core 核心铁律 (decay=0)"]
        L0a["core_rules.md 与 core_compact.json"]
        L0b["归档数据永不可覆盖核心铁律"]
      L1["L1 Task Scratchpad 任务草稿纸"]
        L1a["单文件 scratchpad.json 键值对"]
        L1b["自动记录本次注入的规则 ID"]
        L1c["任务结束或超 72h 自动清理"]
      L2["L2 Active Frontier 活跃前沿"]
        L2a["active_state.md 硬上限 4.5K 字符"]
        L2b["contracts.json 精确查表零幻觉"]
        L2c["超限旧节自动迁入冷归档并留快照"]
      L3["L3 ACE Playbook 与冷归档"]
        L3a["rules_compact.jsonl 原子策略条目"]
        L3b["实战计分 helpful 与 harmful"]
        L3c["99_cold 默认零 Token 屏蔽 (RD-Forget)"]
    P3["三路零显存上下文装配器"]
      R1["Route A - exact 精确查表"]
        R1a["直出 core_compact 与 contracts"]
      R2["Route B - task 任务装配"]
        R2a["按净战绩 helpful - 2*harmful 排序"]
        R2b["硬预算守卫拒绝静默截断"]
        R2c["UNTRUSTED_ARCHIVE_DATA 信任隔离围栏"]
      R3["Route C - history 历史解锁"]
        R3a["按需解封冷归档里程碑与退役规则"]
      R4["混合零显存检索"]
        R4a["精确子串匹配 + 内存 SQLite FTS5 Trigram"]
    P4["任务后按需 ACE 演化与结构化遗忘"]
      E1["零轮询按需触发 (post-task)"]
        E1a["任务结束时启动 告别后台空转"]
        E1b["Ollama 执行后立即卸载显存至 0 GB"]
      E2["Reflector + Curator 增量 Delta 机制"]
        E2a["只输出 ADD / VOTE / MERGE / RETIRE / PROMOTE"]
        E2b["严禁全文重写 Playbook 根治上下文坍缩"]
      E3["确定性 Grow-and-Refine 与遗忘护栏"]
        E3a["同域 Jaccard 去重 (重复 ADD 转 helpful+1)"]
        E3b["负战绩自动遗忘 (harmful >= 3 且高于 helpful)"]
        E3c["合并四重硬护栏 (同域 / 词重叠 / 反占位符 / 必须压缩)"]
        E3d["结构化遗忘 != 物理删除 (冷区可按需唤醒)"]
    P5["零依赖多后端适配"]
      B1["纯 Python 3.9+ 标准库零 pip 依赖"]
      B2["本地 Ollama 与任意 OpenAI 兼容接口"]
      B3["离线确定性模式 (--no-llm)"]
```

---

## 二、为什么需要这套架构？

在长期运行的 Agent / Coding Assistant 工程中，传统的「长上下文硬塞」或「Markdown 无限追加」很快会遇到四个核心痛点：

| 传统痛点 | 本架构的工程解法 |
|---|---|
| **无限追加导致上下文腐烂（Context Rot）** | 贯彻 **主动清理合并 > 无限追加**：L2 活跃前沿硬上限 `4.5K`，超限旧节自动迁入冷归档；L1 草稿纸任务结束即清理 |
| **总结重写导致上下文坍缩（Brevity Bias / Context Collapse）** | 落地 **ACE（ICLR 2026）增量 Delta 架构**：LLM 严禁全文重写 Playbook，只输出原子操作，由确定性 Python 合并器执行生长与精炼 |
| **错误/过期经验长期污染 Prompt** | 建立 **结构化遗忘机制（[详见遗忘文档](./docs/FORGETTING_POLICY.md)）**：`harmful >= 3` 自动退役至 `99_cold/`，平时 0 Token 屏蔽，按需 `--mode history` 唤醒 |
| **人机混写互相干扰 + 后台常驻吃显存** | Obsidian 物理切分为 **人类视图区** 与 **AI 纯英文记忆区**；**任务后按需触发**，跑完自动释放本地 Ollama 显存至 `0 GB` |

---

## 三、运行时与任务后 ACE 演化闭环

```mermaid
flowchart LR
    subgraph PRE["1. 任务前装配 (0 LLM 成本)"]
        PACK["ace-mem pack"]
        L0["L0 Core 核心铁律"]
        L2["L2 Active Frontier + Contracts"]
        L3["L3 ACE Playbook (按战绩排序)"]
        L0 --> PACK
        L2 --> PACK
        L3 --> PACK
    end

    subgraph RUN["2. 任务执行 (Generator)"]
        GEN["任意主干 LLM / Coding Agent"]
        L1["L1 Scratchpad 记录中间状态与注入规则 ID"]
        LOG["客观执行反馈 (单测/构建/报错日志)"]
        PACK --> GEN
        GEN <--> L1
        GEN --> LOG
    end

    subgraph POST["3. 任务后按需演化 (ace-mem post-task)"]
        S0["S0 确定性瘦身 (超限迁入 99_cold + 清理已完成草稿)"]
        RC["Reflector + Curator (仅输出 JSON Delta Ops)"]
        GR["Python Grow-and-Refine 合并器 (Jaccard 去重 / 自动退役 / 合并护栏)"]
        SYNC["Obsidian 双区同步 + 断链校验 + 释放显存 0 GB"]
        LOG --> S0
        L1 --> S0
        S0 --> RC
        RC --> GR
        GR --> SYNC
    end

    SYNC -. "下一轮更高战绩上下文" .-> L3
```

---

## 四、记忆演化与结构化遗忘状态机

> 完整的四层遗忘策略、衰减阈值、冷区唤醒与误忘恢复流程请阅读独立文档 👉 [**docs/FORGETTING_POLICY.md**](./docs/FORGETTING_POLICY.md)

```mermaid
stateDiagram-v2
    [*] --> Active : ADD (新经验条目 helpful=1)
    Active --> Active : VOTE helpful (+1) 或 重复 ADD 触发 Jaccard 去重 (+1)
    Active --> Active : PROMOTE (无项目专有词时升格为 global)
    Active --> MergedCold : MERGE (同域 + 重叠 + 压缩护栏通过 -> merged_into)
    Active --> RetiredCold : harmful >= 3 且 harmful > helpful (自动遗忘退役)
    Active --> RetiredCold : RETIRE (人工或 Curator 显式退役)
    MergedCold --> HistoryUnlock : pack --mode history (按需唤醒溯源)
    RetiredCold --> HistoryUnlock : pack --mode history (按需唤醒溯源)
```

---

## 五、仓库目录结构（纯净空架构）

```text
llm-ace-memory/
├── README.md                          # 中文主文档（含思维导图、闭环图与快速上手）
├── README_EN.md                       # English README
├── LICENSE                            # Apache-2.0 开源协议
├── pyproject.toml                     # 零依赖 Python 包配置（提供 ace-mem 命令）
├── .env.example                       # 环境变量配置模板（Ollama / OpenAI 兼容）
├── ace_memory.config.example.json     # 完整 JSON 配置模板（预算/域名/遗忘阈值/双链）
│
├── src/ace_memory/
│   ├── config.py                      # 统一配置加载器（CLI > Env > JSON > 默认值）
│   ├── llm_client.py                  # 零依赖 HTTP 客户端（支持 Ollama 显存卸载 & OpenAI 兼容）
│   ├── hub.py                         # 四层记忆存储 + 三路装配器 + 草稿纸 + 混合 FTS5 检索
│   ├── ace_engine.py                  # 任务后按需 ACE Reflector/Curator + Grow-and-Refine 合并器 + 瘦身
│   ├── vault_sync.py                  # Obsidian 双区同步 + 正文双链增强 + 断链/纯英文校验
│   └── cli.py                         # 统一命令行入口 `ace-mem`
│
├── vault_template/                    # 纯净空白的 Obsidian 双区模板骨架（零私有数据）
│   ├── .obsidian/graph.json           # 双簇图谱配色配置
│   ├── 01_Human_Gallery/              # 人类视图区（空模板）
│   └── 02_AI_MEMORY/                  # AI 纯英文工作记忆区（空模板）
│       ├── 00_AI_HUB.md
│       ├── 00_AI_INDEX.json
│       ├── 10_core/                   # L0 核心铁律（core_rules.md / core_compact.json）
│       ├── 20_active/                 # L1 草稿纸 + L2 活跃前沿 + 精确契约表
│       ├── 30_rules/                  # L3 ACE Playbook（rules_compact.jsonl / rules_index.md）
│       └── 99_cold/                   # RD-Forget 冷归档（里程碑 / 退役规则 / 演化日志）
│
├── templates/AGENTS_SNIPPET.md        # 可直接粘贴到 AGENTS.md / CLAUDE.md 的接入规范
├── docs/
│   ├── ARCHITECTURE.md                # 深度技术规范（Schema / Delta Ops / 护栏细则）
│   └── FORGETTING_POLICY.md           # 遗忘机制与记忆衰减规范（四层衰减 / RD-Forget / 回滚恢复）
└── tests/test_ace_memory.py           # 零外部依赖单元测试套件
```

---

## 六、5 分钟快速上手

### 1. 获取与运行（仅需 Python 3.9+，无需安装任何第三方库）

```bash
git clone https://github.com/948245132/llm-ace-memory.git
cd llm-ace-memory

# 方式 A：免安装直接运行
PYTHONPATH=src python3 -m ace_memory --help

# 方式 B：以可编辑模式安装全局 CLI 命令 `ace-mem`
pip install -e .
ace-mem --help
```

### 2. 初始化一个全新的空白双区 Obsidian 记忆库

```bash
ace-mem --vault ./my_vault init
```

直接用 Obsidian 打开 `./my_vault`，即可看到双簇分色的 `01_Human_Gallery/` 与 `02_AI_MEMORY/` 图谱视图。

### 3. 日常三步工作流（任务前 → 任务中 → 任务后）

```bash
# ① 任务前：按域装配上下文（按 ACE 战绩排序，并自动记录本次注入的规则 ID）
ace-mem --vault ./my_vault pack --domain backend --task T-101

#    Route A 精确查表（路径/端点/契约，零散文零幻觉）
ace-mem --vault ./my_vault pack --mode exact --query endpoints

#    Route C 按需唤醒冷归档历史里程碑与已遗忘/退役规则
ace-mem --vault ./my_vault pack --mode history --query migration

# ② 任务中：将临时推理与中间状态写入 L1 草稿纸（不污染 active_state.md）
ace-mem --vault ./my_vault scratch set T-101 finding "Added explicit 15s HTTP timeout"

# ③ 任务后：按需触发 ACE 演化闭环（瘦身 + 增量去重/投票/合并 + Obsidian 同步 + 显存卸载）
ace-mem --vault ./my_vault post-task \
  --task "fix-http-timeout" \
  --outcome pass \
  --domain backend \
  --note "Always pass explicit timeout=15 to outbound HTTP calls to avoid worker hangs." \
  --close-task T-101
```

> **离线确定性模式**：加上 `--no-llm` 即可在 0 API / 0 GPU 成本下完成 S0 瘦身、显式规则入库、Jaccard 去重、遗忘清理与 Obsidian 断链校验。

---

## 七、多 LLM 后端配置

```bash
cp ace_memory.config.example.json ace_memory.config.json
cp .env.example .env
```

| 后端模式 | `provider` | `base_url` 示例 | 特性 |
|---|---|---|---|
| **本地 Ollama（推荐低成本）** | `ollama` | `http://127.0.0.1:11434` | `pass` 用小模型、`fail` 自动升级强模型；跑完发送 `keep_alive: 0` 立即释放显存至 `0 GB` |
| **OpenAI 兼容接口** | `openai` | `https://api.openai.com/v1` / vLLM / LM Studio / DeepSeek / OpenRouter | 通过 `ACE_LLM_API_KEY` 读取密钥，JSON Mode 严格约束输出 |
| **纯确定性离线模式** | 任意 + `--no-llm` | 无需网络 | 完整保留四层记忆、三路装配、自动遗忘瘦身、手动投票与 Obsidian 同步 |

---

## 八、自动化测试

```bash
python3 -m unittest discover -s tests -v
```

已覆盖双区初始化、三路装配与硬预算拒绝截断、ACE 净战绩排序、Jaccard 去重转投票、有害规则自动退役遗忘、四重 `MERGE` 护栏、L2 活跃前沿超限冷归档、内存 SQLite FTS5 混合检索以及 Obsidian 正文双链防嵌套校验。

---

## 九、参考研究与理论基础

- **MemGPT** — 操作系统分层虚拟内存隐喻（Core / Working / Archive）
- **Working Memory & Scratchpad** — 任务级短期草稿纸隔离与按时回收
- **ACE (Agentic Context Engineering, ICLR 2026, `arXiv:2510.04618`)** — `Generator → Reflector → Curator` 增量 Delta 更新与 `Grow-and-Refine` 上下文演进，无需微调模型权重即可持续自我改进
- **RD-Forget / Memory-of-Memories (MoM)** — 结构化遗忘与零 Token 冷归档屏蔽，支持按需历史溯源
- **File-System Memory Lifecycle** — 完整文件系统记忆生命周期（Organize / Evolve / Sustain），主动清理合并优于无限追加

---

## License

[Apache License 2.0](./LICENSE)
