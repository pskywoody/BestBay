# LEARNING_EVENT 统一事件契约 v1.0

> 归属：BestBay Cognitive OS · Phase 1.3（Track B — Transfer Engine 数据入口）
> 状态：固化版（先契约后实现）
> 关联：`docs/phase1.3_cognitive_os.md` §3（Raw Memory）、§4（Transfer Engine）、§8 风险 #5

## 1. 目的

Transfer Engine（及未来的 Goal Engine）依赖 **Reading / Writing / Grammar 各 App**
吐出**带域标识、带 TP 标签、带结果**的跨域事件。当前只有 EventBus 骨架与 StudentModel，
尚未形成统一的事件契约。本文档固化各 App 必须 emit 的 `LEARNING_EVENT` JSON，作为
Cognitive OS 的数据入口。

核心约束（见 `phase1.3_cognitive_os.md` §8 风险 #5）：

> 所有 App 必须统一打 `context`（grammar / reading / writing / vocabulary），
> 否则 Memory / Transfer Engine 无法区分「同一 TP 在不同域」的表现。

## 2. 必须字段（最小集）

| 字段 | 类型 | 说明 |
|------|------|------|
| `event` | string | 固定 `"LEARNING_EVENT"` |
| `version` | string | 契约版本 `"1.0"` |
| `type` | string | 事件类型：`answer_result` / `hint_used` / `session_end` |
| `user_id` | string | 学生标识 |
| `timestamp` | string | ISO-8601 带时区，如 `2026-08-10T06:33:36+08:00` |
| `domain` | string | 事件发生的**当前域**（grammar / reading / writing / vocabulary）—— 即「在哪个 App 作答」 |
| `tp_id` | string \| null | 命中的知识点标识（如 `"TP005"`）；纯词汇/策略题可为 null |
| `result` | object | 结果对象（见下） |
| `context` | object | 上下文对象（见下） |

## 3. 完整 schema

```json
{
  "event": "LEARNING_EVENT",
  "version": "1.0",
  "type": "answer_result",
  "user_id": "demo",
  "session_id": "sess_20260810_001",
  "timestamp": "2026-08-10T06:33:36+08:00",
  "domain": "reading",
  "tp_id": "TP005",
  "result": {
    "outcome": "correct",
    "response_time_ms": 18000,
    "attempts": 1,
    "hint_used": false
  },
  "context": {
    "app": "reading_app",
    "item_id": "R001",
    "transfer": true,
    "source_domain": "grammar",
    "source_mastery": 0.9
  }
}
```

## 4. 字段语义

### `result.outcome`
- `correct`：本次作答正确
- `wrong`：错误
- `hesitated`：迟疑（提示但未错，仍算弱信号）

### `context.transfer`（关键）
- `true`：本题为**跨域迁移题**——知识点来自 `source_domain`，但发生在 `domain`（当前域）。
  Transfer Engine 据此聚合 `(source_tp, source_domain → target_domain)` 的证据。
- `false` / 缺省：同域题，不计入迁移统计。

### `context.source_domain` / `context.source_mastery`
- 仅当 `transfer == true` 时有效。`source_mastery` 由 StudentModel 在该域的
  `knowledge_state.mastery` 读取（Track B 只读，不得修改）。

## 5. 示例事件

### 例 1：阅读 App 中**正确**迁移了 TP005（语法 → 阅读）
```json
{
  "event": "LEARNING_EVENT",
  "version": "1.0",
  "type": "answer_result",
  "user_id": "demo",
  "session_id": "sess_20260810_001",
  "timestamp": "2026-08-10T06:33:36+08:00",
  "domain": "reading",
  "tp_id": "TP005",
  "result": {
    "outcome": "correct",
    "response_time_ms": 18000,
    "attempts": 1,
    "hint_used": false
  },
  "context": {
    "app": "reading_app",
    "item_id": "R001",
    "transfer": true,
    "source_domain": "grammar",
    "source_mastery": 0.9
  }
}
```

### 例 2：阅读 App 中**错误**（迁移失败）
```json
{
  "event": "LEARNING_EVENT",
  "version": "1.0",
  "type": "answer_result",
  "user_id": "demo",
  "session_id": "sess_20260810_001",
  "timestamp": "2026-08-10T06:35:10+08:00",
  "domain": "reading",
  "tp_id": "TP005",
  "result": {
    "outcome": "wrong",
    "response_time_ms": 42000,
    "attempts": 1,
    "hint_used": true
  },
  "context": {
    "app": "reading_app",
    "item_id": "R002",
    "transfer": true,
    "source_domain": "grammar",
    "source_mastery": 0.9
  }
}
```

## 6. Transfer Engine 如何消费

1. 订阅 EventBus 的 `question_answered` / `model_updated`（或落地为 append-only 事件流文件）。
2. 过滤 `context.transfer == true` 的事件，按
   `(tp_id=source_tp, source_domain, domain=target_domain)` 分组。
3. 每组聚合为 `TransferEvidence`：
   `attempts = 计数`，`correct = outcome==correct 的计数`，
   `avg_response_time = 反应时均值`，`stability = 跨时间保持度（由方差派生）`。
4. 结合 StudentModel 的 `source_mastery`，调用 `analyze()` → `TransferResult`
   （分数 / 分级 / 动作）。
5. 动作回流给 Learning Policy，作为 `policy_decided` 事件驱动下一步。

## 7. 兼容性约束

- 不得要求修改 `knowledge_graph` 结构；域映射以 Phase 1.3.0 的 Domain Taxonomy 为准。
- 事件流为 **append-only**；`transfer_score` 等派生值**不落库**（见 `phase1.3_cognitive_os.md` §3）。
- 本契约仅定义数据结构，不涉及 Goal Engine（Goal Engine 延后实现，见 §5）。
