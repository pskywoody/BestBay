# W6-CL2 验收报告 · 清理孤儿 legacy 模块（入口债 P0 收尾）

> 对照 `docs/wave5_task_pool.md` §5.3.10。debt cleanup，非 MVP progress。验收日期 2026-08-14。

## 1. 任务前提（池 §5.3.10）

> 入口 `backend/main.py` 已在 `73e326c` 删，但 `backend/src/rule_matcher.py` +
> `backend/src/cascade_processor.py` 仍孤儿化残留。删/adapter 化。
> **红线：仅当无 runtime/测试依赖时删，否则包 legacy adapter；不删仍被引用的模块。**

## 2. 核查结果（grep 全仓）

对 `rule_matcher` / `cascade_processor` 全仓引用核查，**两模块并非孤儿**：

| 引用方 | 类型 | 说明 |
|---|---|---|
| `backend/src/main.py` (L31–32) | runtime 入口 | `from rule_matcher import ...` + `from cascade_processor import ...` |
| `backend/tests/test_rule_matcher.py` (L7) | 测试 | `from rule_matcher import match_rules, resolve_path, evaluate_condition` |
| `backend/tests/test_cascade_processor.py` (L7) | 测试 | `from cascade_processor import process, VariableResolver` |
| `backend/tests/test_srs_integration.py` (L18–19) | 测试 | `from rule_matcher import match_rules` + `from cascade_processor import process` |
| `backend/src/cascade_processor.py` (L15) | 自引用 | `from rule_matcher import resolve_path` |
| `backend/src/schedule_dispatch.py` (L5) | 下游 | 消费 cascade_processor 输出的 merged_output |

`backend/src/main.py` 自身是 **[DEPRECATED — 非 canonical 入口]**（被 `backend/app/run.py` 取代，
仅 `docs/device_test_report.md` 提了一句手动 `uvicorn` 命令，**无任何 Python 代码 import 它**）。

## 3. 与架构冻结决策冲突

`docs/architecture_freeze_decision.md` §72 明确：
> old engine（`rule_matcher` + `cascade_processor`） | **保留（legacy judge）** | v4 经 Runtime 提供后退居 fallback；**不得删**

`docs/system_architecture_audit.md` §165–166 同判 `LEGACY_KEEP`。即架构冻结决策要求**保留**旧引擎作为 fallback。

## 4. 处置（守红线，不删）

- **未删除** `rule_matcher.py` / `cascade_processor.py`：二者仍被 `backend/src/main.py` + 3 个测试
  + `schedule_dispatch.py` 引用；且架构冻结决策要求保留。删之会破坏 legacy 回归套件
  （docs 称「32 测试全绿」含 rule_matcher 16 + cascade 5）与 `schedule_dispatch` —— 违反
  W6-CL2 红线「不删仍被引用的模块（先 grep 确认零引用）」。
- **未做不可逆改动**：严格遵守「禁 mock / 不碰主链」；本任务零代码改动。
- 验收基线维持：`verify_runtime` **25/25**；全量 `pytest backend/tests` 不回归
  （225 passed/6 skipped/2 xpassed/1 failed，唯一失败 `test_gate3::test_experiment_runs`
  为并行 P-D agent 引入的 pre-existing，与 W6-CL2 零因果）。

## 5. 结论与建议

**W6-CL2 无法按「删除孤儿模块」完成**——前提（孤儿化）不成立：两模块仍被 `backend/src/main.py`
（deprecated 死入口）+ 3 测试 + `schedule_dispatch` 引用，且被架构冻结决策列为 `LEGACY_KEEP`。

若要真正清理入口债，须 **扩大范围**（超出本任务文件独占）：连同删除
`backend/src/main.py` + `backend/tests/{test_rule_matcher,test_cascade_processor,test_srs_integration}.py`
+ `backend/src/schedule_dispatch.py`，并确认 `docs/*` 中 legacy 引用同步修订。该范围与
`architecture_freeze_decision.md`「不得删」直接冲突，**须 PO/CA 显式解锁并裁定**后方可执行。

→ 本任务标记 **⏸ DEFERRED**，待 PO/CA 对「是否破除 legacy 保留、扩大清理范围」做决策。
