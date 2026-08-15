# BestBay Vocabulary Learning MVP — Implementation Plan

> 分支：`r3-be`｜生成日期：2026-08-14｜原作者：交付总监齐活林（SoftwareCompany 团队 lead）  
> 修订：2026-08-15｜PM（software-product-manager）按 PO 评审结论就地修订 §1–§6，§0 探索保留。
>
> ⚠️ **事实源声明**：PO 指定「唯一事实源」为 `docs/vocabulary_mvp_spec.md`，但经全仓 Glob/Grep 确认该文件**不存在**。本计划暂以 PM 已落盘的 `docs/bestbay_mvp_prd.md`（BestBay MVP 简单 PRD）为基线，并复用本次 6 项只读探索的客观结论。
>
> 🟢 **PO 本次补充确认（写回基线）**：`vocabulary_highvalue.json` 的 **988 条 / 77 易混组** 即真实 MVP 内容资产（**非**「3500–4000 词已在系统」假设）；MVP initial corpus = **988 entries**，首轮产品验证用 curated subset **100–300 targets**。待 PO 提供专用 `vocabulary_mvp_spec.md` 后，需对其中的「施工基线 / 优先级 / 成功标准」做一次对齐（不再阻塞开工）。
>
> 🚫 **红线（来自 PO 指令，全程不可违反）**：不修改任何核心模块（orchestrator / goal_engine / student_model 核心）；不创建第二套 Student Model；不重新设计现有 error taxonomy；不注册 V2；不碰 Flutter / KG ontology；不写任何生产代码（本文仅计划文档，不含实现）。WAVE6 / North-Star 保持 FROZEN。



---

## 0. 探索结果（6 项只读核对，已交叉验证，🟢保留）

### 任务 1 — `vocabulary_highvalue.json` 可用性

- 实际路径：`D:/bestbay/data/kg/vocabulary_highvalue.json`（PO 给的 `backend/data/...` 不存在）。合法 JSON。
- 顶层为 `dict`：`_meta` + `words`。`words` 是 **988 条、以单词字符串为键**的 dict（`_meta.word_count=988, confusion_case_count=77`）。
- 每条字段：`word, pos, sense, collocation, level, exam_frequency, confusion_pair, family, source, form, recognition_cues`。
- **与假设不符**：`meaning` / `examples` 字段 **不存在**（释义实为 `sense`，但样例多为空）；`pos` 多为空串。
- 索引可行性：可用 `word` 作主键建 `word_id → 内容` 索引；`confusion_pair`（如 `affect/effect`）可聚合易混组。**风险**：同形异义词（homograph）会相互覆盖（pos 空，无法用 `word+pos` 去重）→ 建议 MVP 用 `word` 作主键，稳定 `error_id` 改用 `vocabulary_expert/cases.py` 的 `CONFUSION_CASES.error_id`。
- 🟡调整备注（规模定义）：PO 已确认 **988/77 为真实 MVP 内容资产**，上条「覆盖风险」结论保留，但**抛弃「3500–4000 词」假设**；MVP initial corpus = 988 entries，首轮产品验证用 curated subset **100–300 targets**（见 §4/§6/§7）。homograph 处理改为「保留全部 raw entries，建模 `word_id → senses[]`」，不再丢数据（见 §2.1 / §5 R2）。

### 任务 2 — 词汇训练动作 `training_actions.json`

- `D:/bestbay/data/kg/training_actions.json` 存在（180 条，冻结 KG 全局训练库，**vocab 已显式解耦**，ADR-001/008 冻结，不宜直接当词汇来源）。
- **真正可复用的词汇 TA 来源**：`backend/src/vocabulary_expert/cases.py` —— **80 个 `TA_VOCAB_*`**，每个 `CONFUSION_CASES` 绑定 `error_id(ERR_VOCAB_*)` + `ta_id(TA_VOCAB_*)` + 自带可生成练习题 `items[]`（stem/answer/wrong/distractors/difficulty/hint）。
- 结论：**80 个 `TA_VOCAB_*` 可直接复用**，无需重造训练动作。（🟢保留）

### 任务 3 — `evidence.py` 对词汇证据的支持

- 契约 `docs/schemas/evidence.schema.v1.json` 已为 vocab 设计（`domain` 含 `"vocab"`；`type` 含 `confusion_pair` / `error_description` / `remediation`；专设 `confusion_pair` 字段）。
- canonical 归一层 `backend/src/product_loop/evidence.py`：`normalize_evidence()` 已能产出 `confusion_pair` / `remediation`；`detect_signal_detection()` 对 `domain=="vocab"` 有专门易混词对探测（内置 `_CONFUSION_PAIRS` 词表，含 affect/effect、principal/principle 等）。
- 通用抽取层 `backend/src/diagnosis_engine/evidence.py`：`EvidenceExtractor.extract()` 仅产出 answer_pattern/history/time/hint/behavior 五类，不识别词汇混淆/释义/用法。
- **缺口**：`product_loop/evidence.py:_merge_extract_evidence`（line ~142-154）预留了「注册表 `entry['extract_evidence']`」钩子（注释写明「Vocab A2 落地后」），**当前 vocab 侧抽取未接线**。
- 结论：canonical 归一层 + schema **可直接复用**；需**新增** `vocabulary_expert` 的 `extract_evidence` 钩子（处理 confusion / meaning=WRONG_SENSE / usage=COLLOCATION|WORD_FORM）。🟡调整：该钩子**不再前置为 M3 先行基础设施**，改在 **Wave 2 M8（Diagnosis）** 阶段接线（Fast Pass 不依赖它，见 §2.3 / §5 R4）。

### 任务 4 — `rule_matcher` 诊断规则（词汇混淆）

- `backend/src/rule_matcher.py` 是通用引擎（`match_rules`/`evaluate_condition`），**不含任何词汇混淆规则**。
- **canonical 已有词汇混淆诊断**：`backend/src/error_mechanism_library/mechanisms.py` VOCAB 段（line 43-145）定义 6 个 `ERR_VOCAB_*`：`ERR_VOCAB_UNKNOWN_WORD`、`ERR_VOCAB_WRONG_SENSE`、`ERR_VOCAB_CONFUSION_PAIR`、`ERR_VOCAB_COLLOCATION_FAILURE`、`ERR_VOCAB_WORD_FORM_FAILURE`、`ERR_VOCAB_RECOGNITION_FAILURE`，每条带 `ta_id` 与 `evidence` 声明。
- deprecated `backend/src/main.py` 的 `MockKnowledgeBase` 含 4 组 Mock 混淆对（affect/effect、adapt/adopt、quite/quiet、lie/lay）——**弃用演示逻辑，不代表 canonical 诊断**。
- 结论：**无需从零新建词汇混淆 adapter**，复用 `mechanisms.py` VOCAB 段 + `cases.py` 的 `TA_VOCAB_*` 即可。（🟢保留。注：Wave 2 M8 才首次调用 `ERR_VOCAB_*`）

### 任务 5 — `misconception_memory` / `WordPriority` / `ForgetProbability` 接口

- `misconception_memory`：`backend/src/student_model/misconception.py` —— `MisconceptionMemory.record(bug_id, tp_id, timestamp)` / `top_issue()` / `describe_top_issue()`。领域无关，只认 `bug_id` 字符串。**用 `ERR_VOCAB_*` 作 `bug_id` 即可直接复用，无需修改。**
- `WordPriority` / `ForgetProbability`：`backend/src/learning_policy/learning_policy.py` 的模块级评分函数。`_word_priority(student, eid, today) = ExamFrequency × ForgetProbability × ErrorImpact`；`_score_for` 已按域分派：`if domain_of_error(eid)=="vocab": return _word_priority(...)`。
- **关键不兼容**：`domain_of_error`（在 `learning_policy/training_registry.py`，按 error_id 第二 token 判定）的 `_VOCAB_TOKENS={"WORD","COLLOC","POS","NOUN"}` **不含 `"VOCAB"`**；真实词汇错误 `ERR_VOCAB_*` 第二 token 是 `VOCAB` → 当前被判为 `"grammar"`，**走错公式**。`ERROR_TOPIC_MAP`（`knowledge_graph/error_topic_map.py`）也不含 `ERR_VOCAB_*`。
- 结论：公式已 vocab 感知，但路由不识别 `ERR_VOCAB_*`。**适配需改 `learning_policy`/`error_topic_map`（属 goal_engine 侧，受红线约束）→ MVP 不依赖它**；新建独立 **Candidate Selection Adapter**（极薄 policy，只从已有 `StudentModel` / `misconception_memory` 读状态，自己不定义掌握度字段），见 §2.5 / §5 R3。

### 任务 6 — `fast_pass` / `vocabulary_session` / `learning_event`

- 三者**均不存在于代码**（Glob+Grep 双重确认无文件）。
- `learning_event` 仅存在于契约 `backend/docs/event_contract_v1.md`（`LEARNING_EVENT` JSON：event/type/domain/tp_id/result/context），**尚无实现** → MVP 需新建 emit 逻辑。
- 结论：三者均为 MVP **新建内容**。（🟢保留，但模块名/职责按 Wave 重排，见 §2）

### 附加核对

- `backend/src/product_loop/registry_adapter.py`：`DOMAIN_REGISTRY` **不含 vocab**（vocab 走旧 KG/orchestrator 路径）；但 `PRODUCT_DOMAINS` 已含 `"vocab"`，统一被调度。
- 🔴删除：原「M7 vocab 入 DOMAIN_REGISTRY」整段已删除——`PRODUCT_DOMAINS` 已含 vocab、vocab 当前走旧 KG/orchestrator 路径，MVP 建在新建薄层 `vocabulary_mvp/` 上，不应为「架构完整」去碰 `registry_adapter`（会再次触发两世界导入问题）。未来若需接统一 runtime，单列 **Integration Task（Wave 3 之后）**，不在 MVP 阻塞路径（见 §3.2 / §4）。
- `backend/src/student_model/repository.py`：`StudentRepository.load(user_id)/save(model)` → `backend/data/users/{user_id}.json`，**可直接复用**。（🟢保留）
- `backend/src/product_loop/questions.py`：`load_domain_questions` 仅按 `question_id` 去重 + 打 `_domain`，**无 schema 校验**；`to_run_question` 无 vocab 专用校验。（🟡调整：校验不在 MVP 前置，改 Wave 2 M7 按需，见 §2.7）
- `backend/src/product_loop/next_best_task.py`：`next_best_task` = 域级优先级（`score_domain`）+ **域内按 used 索引顺序取题**（非题目级优先级）。（🟢保留，MVP 用独立 Candidate Selection Adapter 替代，见 §2.5）
- `backend/src/product_loop/product_loop.py`：`auto_session` 用题目自带的 `wrong_answer(item)`/`correct_answer(item)`（取自 item 的 `student_answer`/`correct_answer`）——**非 stub，是演示用固定答案**，需被真实 I/O 替换。（🟡调整：真实 I/O 拆成 Fast Pass 流与 Targeted Drill 流，见 §2.4）

---

## 📋 修订落点对照表（PO 复核用）

| 类别    | 落点                                             | 说明                                                                          |
| ----- | ---------------------------------------------- | --------------------------------------------------------------------------- |
| 🟢保留  | §0 探索、§1 复用表、§5 R1/R3/R5                       | 客观事实与复用映射未变                                                                 |
| 🔴删除  | 原 M7「vocab 入 DOMAIN_REGISTRY」整段（§3.2 注册描述一并移除） | 不碰 registry_adapter，改单列 Integration Task                                    |
| 🔴修复  | §2.3 Fast Pass / §2.4 session_io               | 移除 `ask(user_answer)`，Fast Pass 路径 `present_word→reveal→self_assess` 无作答无诊断 |
| 🟡调整1 | §2.4 session_io、§2.8 cli                       | 拆两条流：Fast Pass 无 user_answer；`ask()` 仅 Wave 2 M7 Targeted Drill             |
| 🟡调整2 | §2.5 selector→Candidate Selection Adapter      | 极薄 policy：`New+Due+Fuzzy/Unknown+Known confusion`，不定义掌握度，单一来源               |
| 🟡调整3 | §2.7 question_validator、§4                     | 降权：仅 Wave 2 M7 按需验证，不前置成基础设施                                                |
| 🟡调整4 | §2.1 content_index、§5 R2                       | homograph 保留全部 raw entries，建模 `word_id→senses[]`，不丢数据                       |
| 🟡调整5 | §0 任务1 备注、§4、§6、§7                             | 真实资产 988/77；initial corpus 988；首轮验证 100–300 subset                          |
| 🟡重排  | §2 / §3 / §4                                   | 施工顺序替换为 Wave 1(M0–M5) / Wave 2(M6–M10) / Wave 3                             |
| ✅新增   | §7 验收测试 #2                                     | Fast Pass Product Test（20 词无输入/无答题/无诊断，全产合法 LE）                             |

---

## 1. 可直接复用的模块（直接引用，不修改）【🟢保留】

| 模块              | 路径                                                                              | 复用方式                                                                                                        |
| --------------- | ------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| 高频词表            | `data/kg/vocabulary_highvalue.json`                                             | 只读索引 `word → 内容` + `confusion_pair` 聚合（🟡调整：保留全部 raw entries，建模 `word_id → senses[]`，见 §2.1）                |
| 词汇混淆案例+训练动作     | `backend/src/vocabulary_expert/cases.py`                                        | 80 个 `TA_VOCAB_*`、`CONFUSION_CASES`、`ERROR_LIBRARY`、`DOMAIN_TA_MAP` 直接 import（Wave 2 M9 复用）                 |
| 词汇诊断入口          | `backend/src/vocabulary_expert/expert.py`                                       | 复用现有 diagnose（Wave 2 M8 调用 `ERR_VOCAB_*`）                                                                   |
| 词汇混淆诊断机制        | `backend/src/error_mechanism_library/mechanisms.py`                             | VOCAB 段 6 个 `ERR_VOCAB_*`（含 `ERR_VOCAB_CONFUSION_PAIR`）直接用                                                  |
| 实例→canonical 映射 | `backend/src/error_mechanism_library/id_resolver.py`                            | `INSTANCE_TO_CANONICAL`（ERR_VOCAB_AFFECT_EFFECT→ERR_VOCAB_CONFUSION_PAIR）直接引用                               |
| 证据归一 + 契约       | `backend/src/product_loop/evidence.py` + `docs/schemas/evidence.schema.v1.json` | `normalize_evidence` / `detect_signal_detection` 已 vocab 感知，直接复用（Wave 2 M8 接线 extract_evidence 钩子）          |
| 学生误解记忆          | `backend/src/student_model/misconception.py`                                    | `MisconceptionMemory`，用 `ERR_VOCAB_*` 作 bug_id 直接复用（Candidate Selection Adapter 只读它）                        |
| 学生模型持久化         | `backend/src/student_model/repository.py`                                       | `StudentRepository.load/save` 直接接线（M4 落盘）                                                                   |
| 闭环运行            | `backend/src/product_loop/product_loop.py` + `questions.py`                     | `run_step` / `run_full_loop` / `load_domain_questions` / `to_run_question` 复用（Wave 2 M7 仅补 `ask` I/O 与按需校验） |
| 会话运行时           | `backend/src/core/runtime.py`（`Session`）                                        | 复用 `Session(user_id, repository)` 作为会话载体                                                                    |

---

## 2. 需要新建的模块（按 Wave 重排，路径建议 + 最小实现方案）【🟡重排 / 多数为 🟡调整】

> 全部为新文件，落在 `backend/src/vocabulary_mvp/`（新建包），不触碰核心模块。MVP 第一条产品价值 = **Fast Pass（背词→主动回忆→自评→记忆状态→续接）**，不是题库。

### 2.1 `backend/src/vocabulary_mvp/content_index.py`（M1）【🟡调整4：homograph senses[]】

- 职责：构建 `word_id → 词汇内容` 稳定索引，**保留全部 raw entries（含 homograph 多义），不丢数据**。
- 最小方案：`load_highvalue(path) -> Dict[str, VocabEntry]`；`VocabEntry` 字段取 `word/pos/sense/collocation/level/exam_frequency/confusion_pair/family`；主键用 `word`，`error_id` 来自 `cases.py.CONFUSION_CASES` 做二次映射；提供 `by_confusion_pair(pair) -> List[word]`。
- 🟡调整 homograph：loader **保留全部 raw entries**，建模 `word_id → senses[]`（同 `word` 多义并入 `senses` 列表，不再「warning 并保留首个」）；MVP 可 word-level 使用，但原始多义数据完整保留，供后续 fine-grained 使用。

### 2.2 `backend/src/vocabulary_mvp/vocabulary_session.py`（M2）【🟡调整：会话状态机，不含诊断】

- 职责：会话状态机（session state machine），编排「看词 → 回忆 → 翻面 → 自评 → 续接」流程。**不含任何诊断 / 证据 / 校验逻辑。**
- 最小方案：状态枚举 `SHOW_WORD → WAIT_RECALL → REVEAL → SELF_ASSESS → NEXT`；驱动 `present/reveal/self_assess`；记录每个词的自评结果（`known|fuzzy|unknown`）供 M4 落盘。Fast Pass 全程不读 `evidence`、不调 `ERR_VOCAB_*`、不依赖 diagnosis。

### 2.3 `backend/src/vocabulary_mvp/fast_pass.py`（M3）【🔴修复：锁定 Fast Pass 定义，无 user_answer】

- 职责：实现 **LOCKED Fast Pass** 路径。
- 最小方案：`present_word() → wait_for_reveal() → present_answer() → self_assess(known|fuzzy|unknown)`。
- 🔴硬约束（来自 PO / LOCKED Spec）：**Fast Pass 路径不得出现 `ask` / 校验 / 诊断**；无 `user_answer`；不读 `evidence`、不调 `ERR_VOCAB_*`、不依赖 `diagnosis`/`misconception_memory` 写入。用户只需「回忆→翻面→点选 known|fuzzy|unknown→下一个」。

### 2.4 `backend/src/vocabulary_mvp/session_io.py`（拆两条流）【🟡调整1：两条 I/O 流】

- 职责：真实用户面 I/O，替换 `auto_session` 的演示固定答案。
- **流 A — Fast Pass（M3，无 user_answer）**：`present_word()` / `wait_for_reveal()` / `present_answer()` / `collect_self_assess() -> known|fuzzy|unknown`（仅收集自评点击，无键盘文本作答）。
- **流 B — Targeted Drill（仅 Wave 2 M7 出现）**：`ask(item) -> user_answer` 从 stdin 读真实作答；`present_feedback(evidence)` 输出「你错在哪对易混词 + 定向训练」。
- 🟡明确：Fast Pass 流**不依赖 diagnosis / evidence**；`ask(user_answer)` 不在 MVP 首条产品路径出现。

### 2.5 `backend/src/vocabulary_mvp/candidate_selection_adapter.py`（M5，原 selector.py）【🟡调整2：改名 + 薄化，禁第二套 Student Model】

- 职责：极薄 MVP candidate policy（替代 `next_best_task` 域内顺序取题）。
- 🔴硬约束（来自 PO）：**不创建第二套 Student Model；已有 Student State 单一来源。** 只从已有 `StudentModel` / `MisconceptionMemory`（bug_id=`ERR_VOCAB_*`）读状态，**自己不定义任何掌握度 / EMA / mastery / priority 字段**。
- 最小方案：`select_today_set(model, index, n) -> List[word_id]`，按极薄 policy 挑 N 词：`New + Due + Fuzzy/Unknown + Known confusion`（新词 + 到期词 + 自评 fuzzy/unknown 词 + 已知易混对中的搭档词）；确定性、随已知状态变化。

### 2.6 `backend/src/vocabulary_mvp/learning_event_emitter.py` + `persistence.py`（M4）【🟢保留思路，重排到 Wave 1】

- 职责：按 `backend/docs/event_contract_v1.md` emit `LEARNING_EVENT`；把 `StudentRepository` 接入 live loop，替换 `_Session.save()` no-op；隔离 `data/users/` 测试污染。
- 最小方案：`emit(event_type, domain, tp_id, result, context)` 产出契约合法 JSON（不打点外部，仅落 `data/events/` 或返回 dict）；`save_session(model)` 调 `StudentRepository.save`；启动时 `load_or_init(user_id)`；测试产物迁到 `data/users/_fixtures/`（或加 `.gitignore`）。**每个 Fast Pass 自评都 emit 一条合法 LEARNING_EVENT**（满足 §7 验收 #2）。

### 2.7 `backend/src/vocabulary_mvp/question_validator.py`（降权，Wave 2 M7 按需）【🟡调整3：不再前置】

- 职责：仅当 **Wave 2 M7 Targeted Drill 需要题目时**，验证对应题目，失败则回退，不前置成基础设施。
- 最小方案：`validate_vocab_question(item) -> (ok, errors)` 校验 `mechanism/m5_mechanism/domain/question_type/stem/options/correct_answer` 自洽（correct_answer 在 options 内、不与 stem 矛盾）；`classify_bank(path) -> REAL|FIXTURE`，将非 vocab 的 `exam_like/*.json`（16 个破损夹具）标 `FIXTURE` 并排除出 MVP 题库。
- 🟡明确：MVP 第一条产品价值是 Fast Pass，**不是题库**；本校验不在 M1/M3 之前置，仅在 M7 真正出题时按需调用（满足 S3 不误用破损 fixture，但不在阻塞路径）。

### 2.8 `backend/src/vocabulary_mvp/cli.py`（集成入口）【🟡调整1】

- 职责：最小 CLI 串起「索引 → 会话 → Fast Pass → 落盘 → 候选选择」（Wave 1）；Wave 2 增量串起 Drill / Diagnosis / Reinforcement / Retrieval。
- 最小方案：子命令 `study --user <id> --n <k>`（Wave 1：跑 Fast Pass + 候选选择 + 落盘，无 `ask`）；`drill --user <id>`（Wave 2：Targeted Drill + Diagnosis + Reinforcement）。复用 `run_step`/`run_full_loop`，仅换 I/O 与选择器。不引入 Web 框架（除非 PO 选最简 Web）。

---

## 3. 需要 adapter 层的模块（接口设计，Wave 2+ 才接线）【🟡重排】

### 3.1 词汇证据抽取 adapter（任务3 缺口，Wave 2 M8）【🟡调整：不再 M3 先行】

- 落地位置：`backend/src/vocabulary_expert/extract_evidence.py`（新）+ 在 `product_loop/evidence.py:_merge_extract_evidence` 注册（**该文件预留的 sanctioned 扩展点，非核心重写**）。
- 接口设计（对齐 `_EXTRACT_FIELD_TO_TYPE`）：
  ```python
  def extract_evidence(question_type: str,
                       student_answer: str,
                       correct_answer: str,
                       context: dict) -> dict:
      """返回 schema 合法字段子集：
      - confusion_pair: str        # 如 'affect/effect'
      - answer_form: str           # 学生词形
      - expected_form: str         # 正确词形
      - signal_word: str           # 触发词
      仅当命中词汇信号时填充，否则返回 {}。"""
  ```
- 判定逻辑：用 `id_resolver.INSTANCE_TO_CANONICAL` 把实例词对映射到 `ERR_VOCAB_CONFUSION_PAIR`；`WRONG_SENSE` 走 `sense` 比对；`COLLOCATION`/`WORD_FORM` 走 `collocation`/`form` 比对。
- 🟡明确：本 adapter **仅在 Wave 2 M8（Diagnosis）接线**；Fast Pass（Wave 1）不依赖它。

### 3.2 vocab → 训练动作桥接 adapter（任务2/5，Wave 2 M9）【🔴删除 registry 注册描述】

- 落地位置：复用 `cases.py` 的 `DOMAIN_TA_MAP`（已 `{error_id: ta_id}`），无需新 adapter；MVP 训练阶段直接 `TA_VOCAB_*` → 生成 `items[]` 练习题。
- 🔴删除：原「在 `error_topic_map.py` 注册 `ERR_VOCAB_*→topic` + 在 `learning_policy/training_registry.py._VOCAB_TOKENS` 加 `"VOCAB"`」的描述**整段删除**（会触碰 goal_engine 侧、受红线约束，且原 M7 registry 已删）。若未来要接 `learning_policy.training_for_error`，**单列 Integration Task（Wave 3 之后）**，不在 MVP。

### 3.3 可解释层 adapter（P2，未来）

- 落地位置：`backend/src/vocabulary_mvp/explain.py`（新）。
- 接口：`explain_why(item, evidence) -> str`（为什么给我这道题）、`explain_mastery(model, word_id) -> str`（是否重掌握，基于已有状态）、`explain_next(model, word_id) -> str`（下次何时继续，最小间隔）。直接读 `StudentModel` + `evidence`，只读。

---

## 4. 工期估算（Wave 1–3，相对人天，单 agent）【🟡重排 / 🟡调整5 规模】

| Wave       | 阶段                   | 范围                                                                                    | 依赖    | 估时   |
| ---------- | -------------------- | ------------------------------------------------------------------------------------- | ----- | ---- |
| —          | M0                   | 现有数据接入（探索 + 基线 + asset 确认 988/77）                                                     | —     | 已完成  |
| **Wave 1** | M1                   | content_index（含 homograph `senses[]`）                                                 | —     | 0.5d |
| **Wave 1** | M2                   | vocabulary_session（会话状态机，不含诊断）                                                        | M1    | 0.5d |
| **Wave 1** | M3                   | fast_pass（present→reveal→self_assess，无 user_answer）                                   | M2    | 1d   |
| **Wave 1** | M4                   | learning_event + persistence（emit LEARNING_EVENT；StudentRepository 落盘）                | M3    | 1d   |
| **Wave 1** | M5                   | candidate_selection_adapter（薄：New+Due+Fuzzy/Unknown+Known confusion）                  | M1,M4 | 1d   |
| **Wave 2** | M6                   | weak_signal_trigger                                                                   | M4    | 1d   |
| **Wave 2** | M7                   | targeted_drill（此处才出现 `ask(user_answer)`）+ 按需 question_validator                       | M6    | 1d   |
| **Wave 2** | M8                   | diagnosis（此处才调 `ERR_VOCAB_*` + 接线 extract_evidence）                                   | M7    | 1.5d |
| **Wave 2** | M9                   | reinforcement（`TA_VOCAB_*`）                                                           | M8    | 1d   |
| **Wave 2** | M10                  | post-reinforcement retrieval                                                          | M9    | 0.5d |
| **Wave 3** | —                    | 考试迁移（以后）：Real Question Bank → Exam Practice → Evidence → Diagnosis → Vocabulary State | —     | 不排期  |
| **合计**     | **Vocab MVP 首条可跑路径** | **Wave 1 ≈ 4d；Wave 1+2 ≈ 9d**                                                         |       |      |

> 规模边界（🟡调整5）：MVP initial corpus = **988 entries**（真实资产）；首轮产品验证用 curated subset **100–300 targets**（CLI / 候选选择按 `--n` 或子集配置取数，不假设「3500–4000 词」）。  
> 可并行：Wave 1 内 M1 完成后 M2/M3/M5 可部分并行；Wave 2 串行（依赖诊断链路）。  
> 🔴已删：原 M7「vocab 入 DOMAIN_REGISTRY」不计入（改单列 Integration Task）。

---

## 5. 风险清单【🟢保留 R1/R3/R5；🟡调整 R2/R4/R6/R7；🟡新增 R8】

- **R1 数据字段缺口**【🟢保留】：`vocabulary_highvalue.json` 无 `meaning`/`examples`（仅有空 `sense`）。「释义/用法」类训练内容薄 → 缓解：以 `cases.py.items[]` 的 stem/answer/hint 为主，`sense` 仅作补充。
- **R2 homograph 覆盖**【🟡调整】：原「`word` 作主键、pos 空，同形异义会互覆盖 → 记 warning 保留首个」已改——loader **保留全部 raw entries，建模 `word_id → senses[]`**，MVP 可 word-level 使用但**不丢多义数据**；稳定 `error_id` 仍走 `cases.py`。
- **R3 WordPriority 路由不识别 ERR_VOCAB\_***【🟢保留】：`learning_policy` 改之受红线约束 → 缓解：MVP 用独立 `candidate_selection_adapter.py`，只读已有 `StudentModel`/`misconception_memory`，不定义掌握度（见 §2.5）。
- **R4 证据抽取钩子未接线**【🟡调整】：原「必须 M3 先行」已改——`extract_evidence` 改在 **Wave 2 M8（Diagnosis）** 接线；**Fast Pass 不依赖它**，故不再阻塞首条产品路径。
- **R5 data/users/ 测试污染**【🟢保留】：`probe_*`/`e2e_*` 产物混入真实用户目录 → 缓解：M4 隔离到 `_fixtures/` + `.gitignore`。
- **R6 破损 fixture 误用**【🟡调整】：原「M2 标 FIXTURE 并排除」已降权——`question_validator` 不再前置，改为 **Wave 2 M7 按需验证**（仅 Targeted Drill 出题时），仍满足 S3 不误用 16 个破损 `exam_like/*.json` 夹具。
- **R7 事实源缺失**【🟡调整】：`vocabulary_mvp_spec.md` 不存在，本计划基线取自 PM PRD；**PO 已确认 988/77 真实资产、首轮验证 100–300 子集**，故不再阻塞开工，仍建议后续补 spec 对齐成功标准。
- **R8 规模假设**【🟡新增】：已抛弃「3500–4000 词」假设；需确保 CLI / 候选选择支持 **988 initial corpus + 100–300 curated subset** 的取数范围，目标用户首轮验证聚焦子集而非全量。

---

## 6. 建议的下一步动作【🟡调整】

1. **基线已确认（不再阻塞）**【🟡调整】：PO 已确认 988/77 真实资产 + 100–300 子集；仍以 `docs/bestbay_mvp_prd.md` 为基线开工，**建议**后续补 `docs/vocabulary_mvp_spec.md` 对齐「施工基线/优先级/成功标准」（非阻塞）。
2. **待确认 4 项（PM PRD 已列，精简）**：① 用户面 CLI 还是最简 Web；② today's-set 启发式细则（`New+Due+Fuzzy/Unknown+Known confusion`）；③ 是否暴露多用户 `user_id`；④ 首轮验证子集范围（curated **100–300** targets）。
3. **可立即开工（第一执行波）**【🟡调整】：**Wave 1（M1 content_index + M2 session + M3 fast_pass + M4 event/persistence + M5 candidate_selection）** 是纯新增薄层，Fast Pass 路径无核心改动、无决策依赖，作为第一个执行波，先让「背词」活起来（非后台）。
4. **禁止提前建设（重申）**：FSRS/BKT/PFA/完整 SRS、Flutter、新 KG ontology、新 Question 类、V2、几千题大题库、游戏化、`registry_adapter` 编辑——均不在 MVP（🔴M7 registry 已删）。
5. **审计 checkpoint**：Wave 1 完成后跑 `pytest` + `verify_runtime` 确认不回归，并执行 **§7 Fast Pass Product Test**；Wave 2 后验证 Diagnosis/Evidence 不回归；M4 后验证 S2（二次进入续接、状态一致）。

---

## 7. 验收测试（Acceptance Tests）【✅新增，含 PO 指定两条】

### 7.1 现有验收（保留）

1. **吞吐验收**：1 分钟 ≥ 15 词（背词节奏达标）。

### 7.2 新增 — Fast Pass Product Test【✅PO 指定新增，保护核心产品形态】

1. **Fast Pass 产品形态验收**：用户连续学习 **20 个词**，满足以下全部条件：
   - **不需要键盘输入**（无 `user_answer` 文本作答）；
   - **不需要回答题目**（不触发 `ask()` / Targeted Drill）；
   - **不需要等待诊断**（不调 `evidence` / `ERR_VOCAB_*` / `diagnosis`）；
   - 完成 `word → recall → reveal → self_assess(known|fuzzy|unknown) → next` 闭环；
   - 且 **20 个词全部产生合法 `LEARNING_EVENT`**（契约合法 JSON，domain=vocab）。
   - 目的：锁定「背词→主动回忆→自评→记忆状态→续接」的核心产品形态，防止施工回归成「答题/诊断驱动」的题库应用。
