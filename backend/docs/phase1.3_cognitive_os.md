# BestBay Cognitive OS v1.0 — Phase 1.3 架构规格

> 状态：已采纳（固化版，先 spec 后实现）
> 上游：Phase 1.1（知识图谱 + 三维掌握度）、Phase 1.2（Expert Loop 闭环，已验收）
> 原则：**本阶段最大风险不是"代码跑不通"，而是"认知模型定义错误"。凡涉及"什么叫掌握 / 什么叫迁移 / 什么叫根因 / 什么叫该换领域"的定义，先在此文档固化，再写代码。**

---

## 0. 背景与两个必须证明的命题

Phase 1.2 已经证明了一个关键事实：

> **BestBay 可以不靠 LLM 做认知诊断**（符号知识 + 学生状态建模 → 比通用 AI 更早更准发现根因并改变路径）。

Phase 1.3 要证明第二个命题：

> **BestBay 可以不靠 LLM 做长期学习规划**（认知状态变化 → 教学路径变化 → 成绩提升 → 新认知状态，形成闭环）。

两者结合，才是区别于普通 AI tutor 的核心。

风险转移对比：

| 阶段 | 主要风险 | 修的内容 |
|------|----------|----------|
| Phase 1.2 | 工程问题 | import / event loop / recursion / state update |
| Phase 1.3 | 产品智能问题 | 掌握的定义 / 迁移的定义 / 根因的定义 / 何时换领域 |

认知模型一旦写进代码，再改成本显著上升。因此 Phase 1.3 **先固化本规格**，再进入实现。

---

## 1. 总体架构（Core Orchestrator）

最终数据流（API → 编排核心 → 响应）：

```
API
 │
 ▼
LearningOrchestrator                 ← core/orchestrator.py（新核心，取代 cascade_processor 的编排职责）
 │
 ├─ Evidence Collector               ← diagnosis_engine/evidence.py
 ├─ Diagnosis Engine                 ← diagnosis_engine/service.py（Bug + 根因）
 ├─ Memory (Learning Memory)         ← core/memory_projection.py
 ├─ Transfer Engine                 ← core/transfer.py
 ├─ Goal Engine                     ← core/goal.py（延后）
 └─ Learning Policy                 ← learning_policy/selector.py
 │
 ▼
Response (next_action + policy_decided event)
```

**与 `cascade_processor.py` 的关系：**
- `cascade_processor.py` 保留为 **deprecated adapter**（旧规则流程入口），不删除、不调用 Expert Loop 作为子流程。
- 新核心为 `core/orchestrator.py`，所有新调用走它。
- 物理上**不移动**既有的 `diagnosis_engine / student_model / knowledge_graph / learning_policy` 包——避免重改刚稳定的绝对/相对导入。待 Phase 1.3 跑稳后再考虑归并。

**目录结构：**

```
src/
 ├── cascade_processor.py          # deprecated adapter（保留）
 ├── core/                        # 新增编排层，包裹既有扁平包
 │    ├── orchestrator.py         # LearningOrchestrator
 │    ├── memory.py               # LearningMemory
 │    ├── transfer.py             # TransferEngine
 │    ├── goal.py                 # GoalEngine
 │    └── bus.py                  # EventBus（从 student_model.event_stream 提升）
 ├── diagnosis_engine/
 ├── student_model/
 ├── knowledge_graph/
 └── learning_policy/
```

---

## 2. Phase 1.3.0 — Domain Taxonomy（第一优先级 · 地基）

### 为什么是地基
Transfer Engine 的前提是"TP005 在 Grammar 会、在 Reading 不会"。但现有 `knowledge_graph.json` 的节点**只有 `layer`，没有 `domain` 字段**。Layer 3 是阅读、Layer 5 是写作只是隐式推导，不能当计算依据。必须先有显式域名体系。

### 节点 schema 升级

现状（不足）：
```json
{ "id": "TP005", "name": "非谓语", "layer": 2 }
```

升级后（canonical）：
```json
{
  "id": "TP005",
  "name": "非谓语",
  "domain": "grammar",
  "sub_domain": "verb_system",
  "skill_type": "recognition",
  "exam_usage": ["grammar_fill", "reading", "writing"],
  "transfer_targets": ["TP013", "WRITING_SENTENCE_COMPLEXITY"]
}
```

字段语义：
- `domain`：一级域（grammar / reading / writing / vocabulary）
- `sub_domain`：二级域（见下方域名树）
- `skill_type`：recognition / application / production 等（区分"识别"与"产出"，是迁移的关键维度）
- `exam_usage`：该知识点在哪些题型中出现（用于 Goal Engine 的 Exam Weight）
- `transfer_targets`：该知识可迁移到的下游节点/能力标识

### 域名树（canonical）

```
grammar
 ├── verb_system      (TP005/006/007/008, TP029/030/034/035/036…)
 ├── clause           (TP009/010/011/012, TP037/038/039/040)
 ├── modifier
 └── agreement        (TP003)

reading
 ├── sentence_parsing (TP013 长难句切分)
 ├── inference        (TP015 逻辑关系)
 ├── attitude         (TP014 指代)
 └── structure        (TP016 信息压缩)

writing
 ├── sentence_upgrade (TP021/022 高级句型/非谓语写作)
 ├── coherence        (TP024 连接词)
 ├── argument         (TP023 从句写作)
 └── expression

vocabulary
 ├── meaning          (TP017/020)
 ├── collocation      (TP018)
 └── word_family      (TP017/019)
```

> 注：既有 `knowledge_graph.json` 的 `layers` 描述已隐含部分域映射，迁移时以其为初值，再人工校准 `domain/sub_domain`。`WRITING_SENTENCE_COMPLEXITY` 之类为非 TP 的"能力标识"，需单独建能力注册表或在 `transfer_targets` 中允许混合类型。

### 验收
- 全部 40 个 TP 节点补齐 `domain/sub_domain/skill_type/exam_usage/transfer_targets`。
- 任一节点可回答：`属于哪个域？哪些题型用到它？可迁移到哪些下游？`

---

## 3. Phase 1.3.1 — Learning Memory Layer（Raw Memory 原则）

### 核心原则：Raw Memory 只存事件，派生数据由引擎计算
**transfer 是结果，不是事实。** 绝不把 `transfer:{grammar:0.8}` 直接挂在 TP 下存储。

正确做法：Memory 层只持久化**原始事件流**；`transfer_score`、`misconception` 置信度等全部由 Transfer / Diagnosis 引擎从事件派生。

### StudentModel 扩展

```python
@dataclass
class LearningMemory:
    # 每个 TP 的原始事件流（只追加，不更新）
    tp_events: Dict[str, List[MemoryEvent]] = field(default_factory=dict)
    # 每个 TP 的已确认误区（由 evidence 派生，带置信度）
    misconceptions: Dict[str, List[Misconception]] = field(default_factory=dict)
    # 全局领域能力向量（Goal Engine 输入，由掌握度+迁移派生，可缓存）
    domain_ability: Dict[str, float] = field(default_factory=dict)

@dataclass
class MemoryEvent:
    tp_id: str
    type: str            # wrong_answer / correct_answer / hint_used ...
    context: str         # grammar / reading / writing（事件发生的域）
    bug: Optional[str]   # BUG_SYN_001 / SENTENCE_PARSE_FAIL ...
    root: Optional[str]  # 根因 TP
    time: str            # ISO 日期

@dataclass
class Misconception:
    pattern: str         # "看到 ing 自动选 doing"
    confidence: float    # 0~1，每次确认事件上调（类贝叶斯）
```

既有的 `KnowledgeState`（mastery / confidence / stability / attempts …）**保持不变**，作为"事实性掌握度"的基础存储；`LearningMemory` 是它的互补层（过程性记忆 + 误区 + 领域能力）。

### misconception tracking
- 每次 `diagnose` 落一笔 `MemoryEvent`。
- 从 `evidence`（answer_pattern / history）抽取候选误区模式，命中 `misconception_library.json`（类比 `bug_library.json`，需新建）则更新对应 `Misconception.confidence`。
- 置信度更新用简单增量：确认 +α，反驳 −β，clamp 0~1。

### 验收（Workbuddy A）
> 给定某学生**过去 10 次错题事件**，系统能回答：
> **"这个学生过去 30 天最大的三个认知漏洞是什么？"**

即：能用 `tp_events` + `misconceptions` 聚合出 Top-3 根因（按出现频次 × 置信度排序），并给出每个漏洞的佐证事件。

---

## 4. Phase 1.3.2 — Transfer Engine

### 核心问题
不是"非谓语会不会"，而是**"非谓语知识是否成功迁移到目标域"**。

### 定义
```
Transfer Score(domainA → domainB)
= 正确迁移次数 / 该知识在目标域出现次数

加权细化（单次迁移质量）：
T = 0.5 × Accuracy + 0.3 × Speed + 0.2 × Stability
```

其中 Accuracy = 目标域作答正确率；Speed = 反应时达标度；Stability = 跨时间保持度（沿用 MasteryUpdater 的三维思路，但限定在"目标域上下文"内计算）。

### 输入 / 输出 schema

输入：
```json
{
  "knowledge": "TP005",
  "source_mastery": 0.85,
  "target_domain": "reading",
  "target_occurrences": 20,
  "correct_migrations": 7
}
```

输出：
```json
{
  "knowledge": "TP005",
  "source_mastery": 0.85,
  "target_domain": "reading",
  "transfer_score": 0.32,
  "diagnosis": "语法知识已掌握，但无法迁移到阅读",
  "action": "停止刷语法题，转入长难句训练"
}
```

### 数据依赖风险（必须标注）
Transfer 要成立，前提是 **Reading / Writing App 真的吐出带 TP 标签、带 `context` 域标识的事件**。当前只有 EventBus 骨架，没有真实多 App 事件流。
→ 本期用**合成跨域事件**做单测验证逻辑；真实效度待 Reading/Writing App 落地后验证。不要让它"假装有数据"。

### 验收（Workbuddy B）
> 输入：`TP005` grammar mastery=0.9，reading transfer=0.3
> 输出：**不要继续刷语法 → 进入 Reading Lab**

即：当源域掌握度高、目标域迁移分低时，策略从 `advance`（同域）切换为跨域 `reading_lab`，且不浪费时间在已掌握的语法题上。

---

## 5. Phase 1.3.3 — Goal Engine（延后）

### 依赖
`domain_ability` + `exam model`（能力→分数映射）+ `ROI` 模型。三者目前都尚未建立，是 Phase 1.3 中**最 speculative** 的一块，放最后做。

### 建议模型
```
Expected Gain
 = Gap                  (目标分 − 当前分，按域拆分)
 × Exam Weight          (该域在目标题型中的分值权重，来自 exam_usage)
 × Learning Efficiency  (单位时间可提升幅度，历史或经验值)
 / Time Cost            (达到目标所需预估时长)
```
系统选择 `Expected Gain` 最高的域/App 作为下一步。`reason` 字段必须可解释（你要的是"知道为什么换领域"）。

### 验收（待定）
> 学生：阅读 60%、写作 40%；但作文 +10 分只需 5 小时，阅读 +10 分需 20 小时。
> 系统应选中**写作**。

---

## 6. 验收标准汇总

| 阶段 | 负责 | 验收一句话 |
|------|------|------------|
| 1.3.0 | A | 40 个 TP 补齐 domain 体系；任意节点可答"域/题型/迁移目标" |
| 1.3.1 | A | 10 次错题事件 → 答出"过去 30 天最大三个认知漏洞" |
| 1.3.2 | B | grammar 0.9 / reading 0.3 → 停语法、进 Reading Lab |
| 1.3.3 | — | 延后；阅读60%/写作40% → 选写作（待模型建立） |
| 1.3.4 | 合并 | Orchestrator 串起 证据→诊断→记忆→迁移→策略→目标 |

---

## 7. 提分潜力（标注为假设，非承诺）

| 板块 | 假设提升 | 机制 |
|------|----------|------|
| 语法填空 | +3~6 | 根因回溯精准 |
| 阅读 | +8~15 | 主干识别 + 迁移训练 |
| 写作 | +5~10 | 迁移训练 |

> ⚠️ 这些是**待 A/B 实测验证的假设**，不是交付承诺。架构提供的是"机制"，真实疗效取决于教学法效度，需用真实学生数据回归验证。

---

## 8. 风险与开放问题

1. **domain 标注需人工校准**：layer→domain 初值可自动推导，但 `skill_type` / `transfer_targets` 需教研介入，否则迁移路径失真。
2. **misconception 库需建设**：类比 `bug_library.json`，需新建 `misconception_library.json` 并定义模式抽取规则。
3. **Transfer 真实效度依赖多 App 数据**：本期只能逻辑自洽 + 合成事件单测，真值待 App 生态落地。
4. **Goal 的 exam model 缺失**：能力→分数映射需要真实考纲权重，建议引入教研提供的分值表。
5. **跨域事件 `context` 规范**：所有 App 必须统一打 `context`（grammar/reading/writing），否则 Memory/Transfer 无法区分"同 TP 不同域"。

---

## 9. 任务分配（两个 Workbuddy）

**Workbuddy A — 基础认知层**
- 负责：Phase 1.3.0 + 1.3.1
- 交付：knowledge_graph domain 扩展 / LearningMemory schema / history event storage / misconception tracking
- 验收：见 §3、§6

**Workbuddy B — 智能决策层**
- 负责：Phase 1.3.2
- 交付：TransferEngine / transfer rules / synthetic test / reading-writing migration simulation
- 验收：见 §4、§6
- 暂缓：Goal Engine（易引入错误教育决策，放最后）

> Orchestrator（1.3.4）与 Goal Engine（1.3.3）待 A、B 完成、数据模型稳定后再行整合。
