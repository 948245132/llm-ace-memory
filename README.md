<div align="center">

# LLM Context & ACE Memory Management System (`llm-ace-memory`)

**中文 (当前)** · [**English**](./README_EN.md) · [**For AI Agents (`AGENTS.md`)**](./AGENTS.md)

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero%20Stdlib%20Only-2ea44f)](./pyproject.toml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](./LICENSE)
[![Obsidian 2-Partition](https://img.shields.io/badge/Obsidian-2--Partition%20Vault-7C3AED?logo=obsidian&logoColor=white)](./vault_template)

**面向 LLM 与多智能体协作的轻量级上下文工程 & 自演化记忆管理框架**  
四层记忆分层 × Obsidian 人机双区隔离 × 任务后按需 ACE 增量演化 × 结构化遗忘（RD-Forget）  
纯 Python 3.9+ 标准库，零第三方依赖，支持中英文一键切换。

[架构技术规范 (中文)](./docs/ARCHITECTURE_CN.md) · [Architecture (EN)](./docs/ARCHITECTURE.md) · [遗忘机制规范 (中文)](./docs/FORGETTING_POLICY.md) · [Forgetting Policy (EN)](./docs/FORGETTING_POLICY_EN.md) · [Agent 接入模板](./templates/AGENTS_SNIPPET.md)

</div>

---

## 💡 这个框架解决了什么问题？

在长期使用 LLM / Coding Agent 做复杂工程时，单纯靠「越塞越长的 Prompt」或「不断往 Markdown 里追加记录」很快会撞上四堵墙：

1. **无限追加导致上下文腐烂（Context Rot）**：状态文档越写越长，新旧规范互相打架，AI 开始无视核心红线、Token 延迟和费用一路飙升。  
   👉 **解法**：操作系统级 **四层记忆分层**（L0 核心铁律永不衰减 / L1 草稿纸任务结束即清 / L2 活跃前沿硬上限 `4.5K` 超限自动迁入冷区 / L3 策略库按战绩装配）。
2. **全文重写导致上下文坍缩（Brevity Bias & Context Collapse）**：直接让大模型“总结重写整份经验文档”，几次迭代后具体的 API 名称、数值阈值和踩坑细节会全部蒸发成空话。  
   👉 **解法**：落地 **ACE 增量 Delta 机制**，严禁 LLM 全文重写 Playbook，只输出原子增补/投票/合并指令，由确定性 Python 合并器完成生长与去重——**无需微调权重，小模型也能通过上下文演化持续变强**。
3. **错误经验反复误导，直接删除又彻底失忆**：过时或错误的规则留在热区会不断把 Agent 带偏；一刀切删除又无法回溯历史原因。  
   👉 **解法**：**结构化遗忘（RD-Forget）+ 实战计分淘汰**——规则按 `helpful - 2*harmful` 排序，`harmful >= 3` 自动退役至 `99_cold/`，平时 **0 Token 静默屏蔽**，需要查历史时 `--mode history` 一键唤醒。
4. **人机文档混写互相干扰 + 跨模型迁移掉点 + 后台空转吃显存**：人类想看图文并茂的设计文档，AI 需要低噪声、固定 Schema 的机器内存；同时后台定时轮询会长期白占本地显存。  
   👉 **解法**：**Obsidian 人机双区物理隔离** + **固定 Schema JSON/JSONL 跨模型无损交接** + **任务后按需触发（零轮询）**，本地 Ollama 跑完立刻卸载显存至 `0 GB`。

---

## 🚦 双入口导航：本仓库本身也分为「给人看」与「给 AI 看」

为了让这套方法论**真正做到开箱即用**，本仓库自身也严格遵守「人机分离」原则：

| 受众 | 入口文件 | 怎么用 |
|---|---|---|
| **👤 给人看（Human Zone）** | [README.md](./README.md) · [README_EN.md](./README_EN.md)<br>[docs/ARCHITECTURE_CN.md](./docs/ARCHITECTURE_CN.md) · [docs/FORGETTING_POLICY.md](./docs/FORGETTING_POLICY.md) | 人类开发者用来理解架构、思维导图、遗忘机制与论文映射 |
| **🤖 给 AI 看（AI Zone）** | [AGENTS.md](./AGENTS.md) · [CLAUDE.md](./CLAUDE.md)<br>[AI_BOOTSTRAP.md](./AI_BOOTSTRAP.md) · [llms.txt](./llms.txt) | **直接把仓库交给你的 AI，AI 读完立刻知道该干什么！** |

### ⚡ 一句话让你的 AI 自动接入本系统（复制到 Claude Code / Cursor / Codex / Antigravity）

```text
请先读取仓库 https://github.com/948245132/llm-ace-memory 中的 AGENTS.md 和 AI_BOOTSTRAP.md，然后按里面的步骤，帮我把这套四层记忆与 ACE 上下文管理系统部署并接入我当前的工作区项目（人类视图区请使用中文 `--lang zh`）。
```

> AI 读到 `AGENTS.md` 和 `AI_BOOTSTRAP.md` 后会自动：① 分析你的目标项目 → ② 初始化双区 Obsidian 记忆库 → ③ 生成 `ace_memory.config.json` 与初始铁律/活跃前沿/契约表 → ④ 把运行协议写入你项目的 `AGENTS.md`/`CLAUDE.md` → ⑤ 跑完双链与打包自检后用中文向你汇报。

---

## 一、系统全景思维导图（Mind Map）

```mermaid
mindmap
  root(("LLM 上下文与 ACE 记忆管理系统"))
    P0["仓库自身双入口 (人机分离)"]
      U1["Human Zone (中英双语)"]
        U1a["README 与架构/遗忘文档"]
      U2["AI Zone (纯英文零歧义)"]
        U2a["AGENTS.md / CLAUDE.md / llms.txt"]
        U2b["AI_BOOTSTRAP.md 一键部署 SOP"]
    P1["双区隔离 Obsidian 记忆库"]
      H1["01_Human_Gallery 人类视图区"]
        H1a["支持 --lang zh 与 --lang en 切换"]
        H1b["设计文档与可视化工具导航"]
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
      R2["Route B - task 按 helpful - 2*harmful 排序"]
      R3["Route C - history 按需解封冷归档"]
      R4["硬预算守卫 + 内存 SQLite FTS5 检索"]
    P4["任务后按需 ACE 演化与结构化遗忘"]
      E1["零轮询按需触发 (post-task)"]
        E1a["Ollama 执行后立即释放显存至 0 GB"]
      E2["Reflector + Curator 增量 Delta Ops"]
        E2a["严禁全文重写 Playbook 根治上下文坍缩"]
      E3["确定性 Grow-and-Refine 合并器"]
        E3a["同域 Jaccard 去重 (重复 ADD 转 helpful+1)"]
        E3b["负战绩自动遗忘 (harmful >= 3)"]
        E3c["合并四重硬护栏 + 滚动回滚快照"]
    P5["零依赖多后端适配"]
      B1["纯 Python 3.9+ 标准库"]
      B2["Ollama / OpenAI 兼容 / --no-llm 离线"]
```

---

## 二、运行时与任务后 ACE 演化闭环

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

## 三、记忆演化与结构化遗忘状态机

> 完整的四层差异化遗忘规则、冷区按需唤醒与误忘复活步骤见 👉 [**docs/FORGETTING_POLICY.md**](./docs/FORGETTING_POLICY.md)（[English](./docs/FORGETTING_POLICY_EN.md)）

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

## 四、借鉴论文与工程代码映射表（Research Foundations）

本框架的每一项核心机制均有明确的学术论文依据，并做了轻量化、零依赖的工程取舍：

| 论文 / 研究 | 作者与发表 | 核心思想 | 本仓库的具体实现位置 |
|---|---|---|---|
| **ACE**: *Agentic Context Engineering: Evolving Contexts for Self-Improving Language Models* | Qizheng Zhang, Changran Hu, James Y. Zou, Kunle Olukotun et al. (ICLR 2026, [`arXiv:2510.04618`](https://arxiv.org/abs/2510.04618)) | 冻结模型权重，用 `Generator → Reflector → Curator` 输出**增量 Delta** + `Grow-and-Refine` 演化 Playbook，根治 Brevity Bias 与 Context Collapse | `ace_engine.py` (`run_ace_reflect_curate`, `apply_ace_deltas`)、`hub.py` (`ace_battle_score`, `rules_compact.jsonl`) |
| **MemGPT**: *Towards LLMs as Operating Systems* | Charles Packer, Sarah Wooders, Ion Stoica, Joseph E. Gonzalez et al. ([`arXiv:2310.08560`](https://arxiv.org/abs/2310.08560)) | 将 LLM 上下文类比 OS 虚拟内存，划分为 Core / Working / Archive 分级治理 | `hub.py` 四层记忆体系（`10_core` / `20_active` / `30_rules` / `99_cold`） |
| **Filesystem-Based Memory**: *Organization, Evolution, and Sustainability* | Sizhe Zhou, Sheldon Yu, ..., Jiawei Han ([`arXiv:2607.26637`](https://arxiv.org/abs/2607.26637)) | 以文件系统目录树作为 Agent 长期记忆，研究完整生命周期（Organize / Evolve / Sustain），强调「主动清理合并」优于「无限追加」 | `ace_engine.py` (`slim_memory`, `cleanup_hygiene`, `post-task`)、`vault_sync.py` |
| **RD-Forget**: *What Should an Agent Forget? Separating What Is Stored from What Is Used* | Yuhang Li, Yuchen Li ([`arXiv:2609.10263`](https://arxiv.org/abs/2609.10263)) | 将「物理持久存储」与「运行时上下文准入」彻底分离：过期信息不物理删除，但在默认视图中 0 Token 屏蔽、历史查询时按需解封 | `hub.py` (`pack_context --mode history`)、`99_cold/` 默认屏蔽机制 |
| **MoM / P-Mem**: *Memory of Memory* | Bowen Qin, Yao Lu ([`arXiv:2609.25054`](https://arxiv.org/abs/2609.25054)) | 只暴露简洁的 Active Frontier（活跃前沿），被替代的旧状态以结构化血缘留存以支持 100% 纠错回滚 | `20_active/active_state.md`（≤4.5K 上限）、`merged_into` / `merged_from` 溯源与 `.ace_memory/backups/` 滚动快照 |
| **Memory Portability**: *Does Your Agent's Memory Survive a Model Upgrade?* | Ankit Goyal, Jaideep Ray (LinkedIn, [`arXiv:2609.05339`](https://arxiv.org/abs/2609.05339)) | 自由文本笔记在跨模型迁移时掉点严重，而固定 Schema 的结构化记忆可实现近乎零损耗的跨模型交接 | `02_AI_MEMORY/` 固定 Schema JSON/JSONL（`core_compact.json`, `contracts.json`, `rules_compact.jsonl`） |
| **Authority Collapse**: *When Memory Becomes Authority* | [`arXiv:2608.01679`](https://arxiv.org/abs/2608.01679) | 记忆整合若丢失来源边界会导致严重越权；归档记忆不能反向篡改高层红线 | `hub.py` 中的 `<!-- UNTRUSTED_ARCHIVE_DATA -->` 围栏、L0 Core 不可被覆盖与 RETIRE 保护 |
| **SCM**: *Self-Controlled Memory* & *Sleep-Consolidated Memory* | [`arXiv:2304.13343`](https://arxiv.org/abs/2304.13343) / [`arXiv:2604.20943`](https://arxiv.org/abs/2604.20943) | 按需三路分流检索 + 任务间隙离线整合与算法遗忘，降低在线推理开销 | `hub.py` 三路装配（`exact` / `task` / `history`）+ 任务后离线 `post-task` 整合 |
| **MemoryBank**: *Enhancing LLMs with Long-Term Memory* | Wanjun Zhong, Lianghong Guo et al. (AAAI 2024, [`arXiv:2305.10250`](https://arxiv.org/abs/2305.10250)) | 分层记忆留存与高频访问强化 | `rules_compact.jsonl` 的 `hits` 访问计数与战绩排序加权 |

> **致谢与延伸阅读**：本系统的记忆管理思路亦受开源教程 [Haozhe-Xing/agent_learning](https://github.com/Haozhe-Xing/agent_learning)（《从零开始学 AI Agent 开发》记忆系统与上下文工程章节）启发整理并落地。

---

## 五、仓库目录结构

```text
llm-ace-memory/
├── AGENTS.md                          # [给 AI 看] 通用 Agent 首读入口与 6 条硬红线
├── CLAUDE.md                          # [给 AI 看] Claude Code 自动加载入口
├── AI_BOOTSTRAP.md                    # [给 AI 看] AI 一键部署与接入任意项目的确定性 SOP
├── llms.txt                           # [给 AI 看] 面向大模型的仓库全景索引清单
│
├── README.md                          # [给人看] 中文主文档（含思维导图、闭环图与论文表）
├── README_EN.md                       # [给人看] English Full-Parity README
├── docs/
│   ├── ARCHITECTURE_CN.md             # [给人看] 详细技术架构规范（中文）
│   ├── ARCHITECTURE.md                # [给人看] Technical Architecture Spec (English)
│   ├── FORGETTING_POLICY.md           # [给人看] 遗忘机制与记忆衰减规范（中文）
│   └── FORGETTING_POLICY_EN.md        # [给人看] Forgetting & Active Decay Policy (English)
│
├── src/ace_memory/                    # 零依赖 Python 3.9+ 标准库核心引擎
│   ├── config.py                      # 统一配置加载器（CLI > Env > JSON > 默认值）
│   ├── llm_client.py                  # Ollama (含显存卸载) & OpenAI 兼容 HTTP 客户端
│   ├── hub.py                         # 四层记忆存储 + 三路装配器 + 草稿纸 + FTS5 混合检索
│   ├── ace_engine.py                  # 任务后按需 ACE Reflector/Curator + Grow-and-Refine 合并器
│   ├── vault_sync.py                  # Obsidian 双区同步 + 正文双链增强 + 断链/语言校验
│   └── cli.py                         # 统一命令行入口 `ace-mem`
│
├── vault_template/                    # 纯净空白的 Obsidian 双区模板骨架（零私有数据）
├── templates/AGENTS_SNIPPET.md        # 粘贴到目标项目 AGENTS.md 的标准运行协议
├── ace_memory.config.example.json     # 完整 JSON 配置模板
├── .env.example                       # 环境变量配置模板
├── .gitignore                         # 密钥/运行时记忆库/Obsidian 临时文件忽略清单
├── pyproject.toml                     # 零依赖包定义（提供 `ace-mem` 命令）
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

### 2. 初始化空白双区 Obsidian 记忆库（支持中英文切换）

```bash
# 人类视图区使用中文模板，AI 记忆区保持纯英文高密度存储
ace-mem --vault ./my_vault init --lang zh

# 或者人类视图区也使用英文模板
ace-mem --vault ./my_vault init --lang en
```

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

# ③ 任务后：按需触发 ACE 演化闭环（瘦身 + 增量去重/投票/合并 + Obsidian 同步 + 释放显存）
ace-mem --vault ./my_vault post-task \
  --task "fix-http-timeout" \
  --outcome pass \
  --domain backend \
  --note "Always pass explicit timeout=15 to outbound HTTP calls to avoid worker hangs." \
  --close-task T-101
```

> **离线确定性模式**：加上 `--no-llm` 即可在 0 API / 0 GPU 成本下完成 S0 瘦身、显式规则入库、Jaccard 去重、遗忘清理与 Obsidian 断链校验。

---

## 七、多 LLM 后端配置与测试

```bash
cp ace_memory.config.example.json ace_memory.config.json
cp .env.example .env
python3 -m unittest discover -s tests -v
```

| 后端模式 | `provider` | `base_url` 示例 | 特性 |
|---|---|---|---|
| **本地 Ollama（推荐低成本）** | `ollama` | `http://127.0.0.1:11434` | `pass` 用小模型、`fail` 自动升级强模型；跑完发送 `keep_alive: 0` 立即释放显存至 `0 GB` |
| **OpenAI 兼容接口** | `openai` | `https://api.openai.com/v1` / vLLM / LM Studio / DeepSeek / OpenRouter | 通过 `ACE_LLM_API_KEY` 读取密钥，JSON Mode 严格约束输出 |
| **纯确定性离线模式** | 任意 + `--no-llm` | 无需网络 | 完整保留四层记忆、三路装配、自动遗忘瘦身、手动投票与 Obsidian 同步 |

---

## 开源隐私检查

提交前按[隐私规范](./AGENTS.md#open-source-privacy)核对作者、提交者和签名行，使用公开署名与 GitHub noreply 邮箱。逐条检查待推送的提交、附件和截图，移除个人信息、主机名、本机路径及所有密钥和令牌。

真实 Vault 放在公开仓库外，或在初始化前确认整个目录已被目标项目忽略。只用模拟数据填写 `vault_template/`，让 `.env.example` 的密钥字段保持空白。分享 CLI 输出或向远程模型发送任务日志前先脱敏。发现泄露时暂停发布，立即撤销或轮换已暴露的凭证。

---

## License

[Apache License 2.0](./LICENSE)
