# 词汇证据修复安全审计（Vocab Evidence Repair Safety Review）

> **C = Guard / Auditor**。本文件为**只读安全边界审计**，不改 KG / schema / formula / patch。
> 审计对象：P1 40 writing_value 缺失词、P2 23 grammar-anchor、P0 21 exam_usage 不完整、P3 29 zero-word TP。
> 数据源：`data/vocab_exam_priority_pilot.json`、`data/vocab_exam_priority_repair_pilot.json`、`data/word_clusters_extended.json`、`backend/data/unified_kg.instance.v3.1.json`。

---

## 0. 安全边界总表（交付格式）

| item | count | action |
|------|-------|--------|
| writing_value safe | 40 | auto（继承 cluster 的 writing_collocation） |
| writing_value review | 0 | expert |
| writing_value forbidden | 0 | block |
| grammar-anchor | 23 | frequency only（writing_value=productive 禁止） |
| exam_usage | 21 | cloze block（其余 grammar_fill 可继承） |
| thin TP | 29 | review（保持 unknown，不塞词） |

---

## C1 — P1 writing_value 安全审计（40 词）

逐词四问：`word → cluster? → collocation? → TP mapping? → exam_usage?`

**实测结论：40/40 的 cluster 在 `word_clusters_extended.json` 中均含有非空的 `writing_collocation`。**

即：pilot 的 `evidence` 数组**未记录** `writing_collocation`，但**规范 cluster 数据源里该证据真实存在**。因此这 40 词是 **pilot 证据记录缺口，而非真实数据缺口**。

| 分类 | 判定条件 | 数量 | 动作 |
|------|----------|------|------|
| SAFE | 已有 writing_collocation（或同 cluster 有 productive evidence） | **40** | ✅ 自动继承 writing_value（源自 cluster 真实 collocation，非假设） |
| REVIEW | 有 TP 但无写作证据 | 0 | expert |
| FORBIDDEN | 纯语法 anchor 且无写作证据 | 0 | block / unknown |

**C 判定**：40 词全部 SAFE → 自动继承，无需 expert review，无需 `productive` 假设值。这是本轮最重要的审计发现——把「40 writing_value 缺失」从「必须修复」降级为「记录缺口，自动补齐」。

---

## C2 — P2 23 grammar-anchor 审计

对象：g001–g006 语法锚点触发词（repair_pilot 的 23 词）。

- **TP mapping 正常**：22 词映射 1 个 TP，1 词（**`when`**）双映射 `['TP004','TP009']`，anchor_cluster=`g004_anchor` —— 双映射属正常，非异常。
- **productive writing evidence = 0 / 23**：0 个 anchor 的 cluster 含 `writing_collocation`（语法锚点本非词汇词）。

**C 对 B 的约束回答：**

| 问题 | 答案 | 依据 |
|------|------|------|
| 是否允许 frequency inheritance？ | ✅ **可以** | TP 的考试重要性（exam importance）有明确依据，可继承 |
| 是否允许 writing_value=productive？ | ❌ **不允许** | 23 anchor 的 productive evidence=0；除非找到 collocation evidence，否则不得赋 `productive` |

**⚠️ 关键约束（C → B）**：priority repair 阶段**可以模拟** `writing_value=productive` 做优先级推演；但**生产 patch 不得把 pilot assumption 当作 evidence 写入**。生产数据只能继承「真实存在的证据」（frequency 来自 TP、collocation 来自 cluster），不得写入任何假设值。

---

## C3 — P0 exam_usage 审计（21 词）

逐字段检查 `exam_usage` 四子字段（`cloze/grammar_fill/reading/writing`）缺失情况：

| 子字段 | 缺失数 | 能否自动 | 来源 |
|--------|--------|----------|------|
| grammar_fill | 11 | ✅ 允许自动 | 从映射 TP 的 `exam_usage` 继承 |
| reading | 0 | — | 完整 |
| writing | 0 | — | 完整 |
| **cloze** | **10** | ❌ **禁止自动** | 考试结构字段，非知识迁移；无 TP 来源 |

**C 判定**：21 词中 `grammar_fill` 缺失的 11 个可由 TP 继承自动补齐；**`cloze` 缺失的 10 个禁止自动填充** → 标记 `needs_expert_review`。

```
cloze:
  needs_expert_review
```

理由：cloze（完形填空权重）是**考试结构属性**，不像 grammar_fill/reading/writing 那样可由「知识点掌握度」推导，必须由教研/专家判定。

---

## C4 — P3 thin TP 审计（29 zero-word TP）

对象：40 个 TP 中映射词汇词数 = 0 的 29 个。

抽样名称：`TP001 五大句型`、`TP002 谓语识别`、`TP006 被动语态`、`TP007 情态动词`、`TP008 虚拟语气`、`TP011 状语从句`、`TP012 插入结构`、`TP013 长难句切分`、`TP014 指代关系`、`TP015 逻辑关系`、`TP016 信息压缩`、`TP021 高级句型` ……

**C 判定：Keep unknown（保持 unknown），不要塞词。**

- 上述 TP 均为**纯规则节点 / 句型结构**类，其诊断不依赖「词汇词覆盖」，零词覆盖是**合理状态**而非缺口。
- **Candidate vocab TP**：仅当 TP 描述本身**明确要求词汇掌握**（如某写作/阅读考点需特定主题词）时，才进入 expert review 决定补词。
- 自动塞词会污染优先级模型（把语法型 TP 强绑词汇词），属红线。

---

## C 最终状态

- **角色**：C = Guard / Auditor（守门 + 审计），不写数据。
- **不改**：KG / schema / formula / patch。
- **只输出**：Safety boundary（本文件）。
- **对 B 的总约束**：生产 patch 只允许写入「真实证据继承值」（frequency←TP、collocation←cluster、grammar_fill←TP）；禁止写入任何 pilot assumption（writing_value=productive、cloze 猜测值）；thin TP 保持 unknown。

> 本文件为只读审计，未改动任何数据/契约文件，未 commit。
