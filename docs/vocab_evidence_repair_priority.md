# 词汇证据修复优先级（Vocab Evidence Repair Priority）

> 性质：**只读规划**，本阶段**不改数据、不 commit**。
> 数据源：上一轮 `docs/data_quality_gap_report.md` 实测计数 + `data/vocab_exam_priority_repair_pilot.json`（既有 23 词修复提案）。
> 字段含义见前文：frequency↔evidence."frequency"；writing_value↔evidence."writing_collocation"；exam_usage↔dict 完整性；trigger_word↔grammar-anchor 触发词 cluster 证据；thin TP↔TP 被词覆盖数。

---

## 1. 优先级总表

| priority | 内容 | 数量 | 处置主线 |
|----------|------|------|----------|
| **P0** | exam_usage 不完整 | 21（其中 11 超出 23 词修复范围） | 必须修复（核心乘子，部分可继承 + 部分需专家标） |
| **P1** | writing_value 缺失 | 50（**40 超出 23 词修复范围**） | 可继承（cluster/level 继承，无 schema 变更） |
| **P2** | trigger cluster repair（grammar-anchor 触发词无 cluster 证据） | 23 | 可继承（anchor_cluster 代理 + TP 继承） |
| **P3** | thin TP（≤1 词覆盖） | 31（零词覆盖 29） | 保持 unknown，需专家判定是否真缺 |

> 注：frequency 缺失 10 已被既有 23 词修复 100% 覆盖，不计入 P0–P3（已闭环）。

---

## 2. 三类问题回答

### 2.1 哪些可自动继承？（无需人工、套用 repair_pilot 继承法即可）
| 缺口 | 数量 | 继承来源 | 说明 |
|------|------|----------|------|
| P1 writing_value 缺失 | **40**（超出 23 词部分） | cluster 主题 / `level` / `writing_collocation` | `repair_pilot` 已证 `writing_value: productive` 继承法，可批量回填，无 schema 变更 |
| P2 trigger cluster repair | **23** | 映射 TP 的 anchor_cluster 代理 + frequency/writing_value 继承 | 语法锚点本非词汇 cluster，用 `anchor_cluster`（g001–g006）作代理证据即可，**不新建词汇 cluster** |
| P0 exam_usage 的 `grammar_fill`/`reading`/`writing` 三子字段 | 视逐词缺失情况（约 21 词中的多数） | 映射 TP 的 `exam_usage` | TP 节点已含这三项，可直接继承 |

**结论**：P1(40) + P2(23) + P0 中 3/4 子字段 ≈ **80+ 项可全自动继承**。

### 2.2 哪些必须 expert review？（专家/教研判定，不能自动决定）
| 缺口 | 数量 | 为什么必须专家 |
|------|------|----------------|
| P0 exam_usage 的 **`cloze`** 子字段 | 21 词中缺失 cloze 者 | 映射 TP 的 `exam_usage` **不含 cloze**，需教研判定完形填空权重（不能继承，只能标） |
| P3 thin TP（零词覆盖 29） | 29 | 须专家逐 TP 判定：纯语法识别型（如 TP001 五大句型）→ 保持 unknown；确属词汇型却零覆盖 → 才补词。**自动判定会污染模型** |
| 继承法参数一致性 | 全局 | `writing_value="productive"` 取值、frequency 继承的「TP→A 级」映射、继承后 band 重算，需专家签字抽检 |

**结论**：**P0 的 cloze + 全部 P3 + 继承参数** 必须 expert review，三者合计约 **30–50 项判定点**。

### 2.3 哪些禁止修？（红线，任何情况下不动）
| 禁修项 | 理由 |
|--------|------|
| **纯语法 TP 的 thin（保持 unknown）** | 强行塞词汇词会污染优先级模型，违反「evidence 真实来源」原则 |
| **任何 schema 变更** | `repair_pilot` 明确 **NO schema change / NO formula change**；继承法靠代理字段，不扩表 |
| **用新建词汇 cluster 填补 trigger_word** | 语法锚点（if/when/which…）不是词汇词，禁止造词汇 cluster，只能用 `anchor_cluster` 代理 |
| **用猜测值填 exam_usage 缺失字段** | 缺失字段必须「继承自 TP」或「专家标注」，禁止拍脑袋赋权重 |
| **commit** | 当前阶段为只读规划，且全局冻结纪律禁止未授权提交 |

---

## 3. 建议执行顺序（待授权后）
1. **P0 可继承部分先跑**：继承 `grammar_fill/reading/writing` 三项（自动）。
2. **P1 + P2 批量继承**：套 `repair_pilot` 法生成第二批 patch（覆盖 40 writing_value + 23 trigger）。
3. **P0 的 cloze + P3 交 expert review**：专家标注 cloze 权重、裁定 29 个零词 TP 归属。
4. **红线守门**：全程不碰 schema、不新建词汇 cluster、不猜测填值、不 commit。

> 本文件为规划文档，未改动 `unified_kg` / `vocab_exam_priority_pilot` / `knowledge_graph` / `contracts` 等任何文件。
