# 词汇证据 Patch Apply 协议（vocab_evidence_patch_apply_protocol_v2）

> **角色**：D = Data Executor（未来执行方）/ A = Checkpoint Owner（协议定稿方）
> **适用对象**：`data/vocab_evidence_patch_safe_v2.json`（冻结草稿 R1，scope_freeze=true）
> **本协议性质**：**未来 apply 的操作规程**，当前 patch 处于只读冻结态，**未批准、未执行、未 commit**。
> **严守约束**：❌ 不改 KG schema ❌ 不改 value 公式 ❌ 不改 selector/contracts ❌ 不接 runtime ❌ 不 commit（除非 freeze-owner 显式批准）。

---

## 0. 现状快照（写于协议顶部，apply 前必须复核对齐）

来自对 patch 与 KG 的实跑校验（`data/_verify_patch_v2b.py` / `_diff_p0_kg.py`）：

| 校验项 | 结果 |
|---|---|
| `meta.constraints` | `kg_written/schema_changed/formula_changed/runtime_wired/committed` 全为 **false** |
| 顶层键 | `meta / p1_productive_evidence / p0_exam_usage / p2_frequency_inheritance / frozen`（无意外键） |
| P0 条目 | 40 条，`action=inherit` / `source=mapped_tp`，`exam_usage` 仅含 `grammar_fill/reading/writing`，**0 条含 cloze** |
| P0 vs KG（safe 键） | 35 条与 KG 完全一致（no-op）；**5 条仅差在 KG 多一个 `cloze` 键**（即 TP017/018/019/020/025），safe 键数值本身无差异 |
| P1 条目 | 102 词，`patch.productive_evidence.action=restore` / `source=collocation`，**102/102 后台 cluster 的 `writing_collocation` 非空** |
| P1 ∩ frozen-23 锚点 | **交集为空**（0） |
| p2_frequency_inheritance | `status=deferred`（频率回填边界未决，禁止执行） |
| frozen 隔离块 | `cloze_needs_expert_review`(5 TP) + `thin_tp_unknown`(12 TP)，均 read-only |

> ⚠️ **最关键结论**：P0 对当前 KG 是 **no-op 当且仅当 apply 使用「合并（merge）语义」**。若使用「整体覆盖（overwrite）语义」，会**删除 5 个 cloze TP 的 `cloze` 键（数据丢失）**。本协议强制 merge-only。

---

## 1. Apply 前检查（Pre-Apply Checklist）

apply 启动前，**逐项**确认，任一不满足则**中止**并回报 freeze-owner：

- [ ] **C0 — 批准态**：收到 freeze-owner 显式书面批准（当前为只读冻结 R1，默认禁止 apply）。
- [ ] **C1 — draft 态校验**：`meta.constraints` 五项全 false；`p2.status=deferred`；顶层键无意外。
- [ ] **C2 — apply 模式锁**：执行引擎配置为 **merge-only（增量合并，绝不整体覆盖）**，并对 `cloze` 键设置写保护（禁止任何写入/删除）。
- [ ] **C3 — 范围锁定**：P1 执行范围 = **canonical 102 词**，不回退到旧 C 稿的 40/10 计数（`count_discrepancy_note` 已透明记录）。
- [ ] **C4 — cloze 隔离确认**：`frozen.cloze_needs_expert_review` 的 5 TP（TP017/018/019/020/025）**不进入任何自动 apply**，仅走专家复核（见 §4 禁止事项）。
- [ ] **C5 — thin 隔离确认**：`frozen.thin_tp_unknown` 的 12 TP 缺失值保持 **UNKNOWN**，不推断塞词。
- [ ] **C6 — p2 边界**：`p2_frequency_inheritance` 仍为 `deferred`；**F1 边界决策未定稿前不得执行 P2**。
- [ ] **C7 — 备份**：apply 前对 `backend/data/knowledge_graph.json` 与 `data/word_clusters_extended.json` 做快照备份（可回滚）。
- [ ] **C8 — selector 前置**：GoalSelector 已确认 **combine `mastery_gap` 与 `EV_norm`**（E 的 F2 / Task 5 强制条件），否则 grammar 全去优先级。

---

## 2. Apply 顺序（Order of Operations）

未来批准后，**严格按以下顺序**执行。P2 与 frozen 在 R1 阶段**不写**。

```
步骤 1: P1 — restore productive_evidence（102 词，词节点层）
   ├─ 动作: 对每个 p1 词，从其后台 cluster 的 writing_collocation 恢复 productive_evidence
   ├─ 语义: action=restore（非 assign/create），仅挂接既有证据，写入 source=collocation / confidence=1.0 元数据
   ├─ 不触碰: 23 锚点词（交集为空）、cloze、frequency
   └─ 校验: 恢复后词节点无新增 synthetic 数值

步骤 2: P0 — inherit exam_usage（40 TP，TP 节点层）
   ├─ 动作: 对每 TP，将 patch.exam_usage 的 grammar_fill/reading/writing 以 **merge** 方式并入
   ├─ 语义: action=inherit（继承真实 TP 证据）；仅写入 patch 携带的 safe 键
   ├─ 写保护: cloze 键 **只读**，patch 未携带则保持 KG 原值不动（不删除、不新增）
   ├─ 结果: 35 条 safe 值已相等→no-op；5 条(cloze TP)仅补 safe 键，cloze 保持不变
   └─ 校验: 0 个 safe 键数值被改变；0 个 cloze 键被删除

步骤 3: P2 — frequency_inheritance  ⛔ 跳过（deferred）
   └─ 禁止执行，直到 F1 边界决策定稿

步骤 4: frozen — 锚点 / cloze / thin  ⛔ 跳过（read-only）
   └─ frozen 块为只读隔离记录，永远不写入 KG
```

**顺序安全性论证**：
- P1（词节点 `productive_evidence`）与 P0（TP 节点 `exam_usage`）作用于**不同节点层、不同字段**，互不冲突。
- P1 的 102 词与 frozen-23 锚点**交集为空**，P1 不会触碰被冻结的锚点。
- P0 的 5 cloze TP 与 frozen.cloze 隔离块**一一对应**，P0 仅补 safe 键、不碰 cloze，与冻结意图一致。
- P2 与 frozen 在 R1 阶段被显式排除，确保「频率回填边界未决」与「未知值不推断」两条红线不被突破。

---

## 3. Rollback 条件（何时回滚）

apply 过程中或 apply 后校验若触发以下**任一**条件，立即回滚到 C7 备份并报告：

| # | Rollback 触发条件 | 含义 |
|---|---|---|
| R1 | 新增任何 key / relation / node / cluster | schema 被污染（违反 ❌不改 schema） |
| R2 | 任一 safe 键（grammar_fill/reading/writing）数值被改变 | P0 意外覆盖了既有正确值 |
| R3 | 任一 `cloze` 键被删除或改写 | 整体覆盖语义导致数据丢失（违反 C2 写保护） |
| R4 | P2 在 F1 未定稿前被执行 | 频率回填越界 |
| R5 | frozen 块任何内容被写入 KG | 只读隔离被破坏 |
| R6 | thin 12 TP 缺失值被推断塞词 | 违反 F5（UNKNOWN 不推断） |
| R7 | canonical 范围回退到旧 40/10 计数 | 违反 F4（scope 漂移） |
| R8 | 公式 / selector / contracts / runtime 被改动 | 越界（违反全程约束） |

回滚动作：恢复 C7 备份 → 标记 patch 状态回 `scope_freeze` → 通知 A/G 复盘。

---

## 4. 禁止事项（Hard Prohibitions）

以下动作**在任何情况下**禁止，违反即视为安全事故：

- ❌ **禁止 overwrite 语义**：绝不允许「整体覆盖 TP 的 exam_usage」，必须 merge-only（否则删除 cloze 键）。
- ❌ **禁止写/删 cloze**：5 个 cloze TP 的 `cloze` 键只读；禁止自动填充 cloze（F3）。
- ❌ **禁止 infer thin**：12 个 thin TP 缺失值保持 UNKNOWN，禁止推断塞词（F5）。
- ❌ **禁止执行 P2**：`p2_frequency_inheritance` 在 F1 边界定稿前禁止运行（F1）。
- ❌ **禁止写 frozen**：frozen 块（23 锚点 / cloze / thin）只读，永不写入 KG。
- ❌ **禁止改 schema / 公式 / selector / contracts / runtime**：全程约束。
- ❌ **禁止自定 P1/P0 数量或证据**：以 canonical 102 / 40 为准（F4）。
- ❌ **禁止 commit（未经批准）**：apply 结果在 freeze-owner 复核通过前不得入库。
- ❌ **禁止 synthetic 证据**：P1 仅 `restore` 既有 cluster 证据，不发明数值。

---

## 5. 与上游闸门/决策的对应

| 本协议条款 | 上游源 | 条款 |
|---|---|---|
| §1 C3 / §4 scope | G safety gate F4 | canonical 102 P1 |
| §1 C2 / §3 R3 / §4 cloze | G safety gate F3 | cloze 5 TP 专家复核 |
| §1 C5 / §3 R6 / §4 thin | G safety gate F5 | thin 12 TP UNKNOWN |
| §1 C6 / §3 R4 / §4 P2 | G safety gate F1 | p2 边界先定稿 |
| §1 C8 / §3 R8 | G safety gate F2 / E Task 5 | selector 必须 combine mastery_gap |
| §0 no-op 结论 | D dryrun（exam_value_v2_apply_dryrun.json） | v2 bias_flips=0，P0 安全 |

---

**D = STANDBY**（协议已定稿，待 freeze-owner 批准后方可 apply）
