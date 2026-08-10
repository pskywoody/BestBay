# 项目进度（progress.md）

> 全量执行说明书进度看板。状态：⬜ 未开始 / 🔄 进行中 / ✅ 已完成

## Phase 0：环境初始化 ✅
- [x] 目录结构搭建（data/docs/src/backend/tests/frontend）
- [x] 记录资产缺失差异 → blockers.md（B-001/B-002/B-003/B-004）
- [x] 校验 rules_v1.json（17 条，可解析）、words_sample.js（Node 读取 19 簇）、word_clusters_extended.json（110 簇）、cards_demo.json（57 卡）

## Phase 1：词汇数据扩展（P0）✅
- [x] 1.1 词簇扩展至 110 个 → `data/word_clusters_extended.json` + `data/README.md`
- [x] 1.2 规则标签覆盖 → `docs/rule_coverage_report.md`（17 条规则全覆盖，每条≥2 词簇）

## Phase 2：SRS 调度器 MVP（P0）✅
- [x] 2.1 `src/srs_scheduler.py` + `tests/test_srs_scheduler.py`（6 用例全过）
- [x] 2.2 `src/weekend_pack.py` + `tests/test_weekend_pack.py`（4 用例全过）

## Phase 3：Flutter 前端 MVP（P1）⚠️ 源码完成，待编译/真机（B-004）
- [x] 3.1 pubspec.yaml + main.dart（强制深色）
- [x] 3.2 kill_tab / flash_card / progress_bar
- [x] 3.3 diagnostic_popup
- [x] 3.4 tts_service（SSML 防御）+ engine_service（API/Mock）

## Phase 4：决策层后端 MVP（P1）✅
- [x] 4.1 `backend/src/rule_matcher.py` + `backend/tests/test_rule_matcher.py`（16 QA 用例全过）
- [x] 4.2 `backend/src/cascade_processor.py` + `backend/tests/test_cascade_processor.py`（5 用例全过）
- [x] 4.3 `backend/src/main.py`（/api/v1/engine/judge）+ `backend/tests/test_engine_api.py`（6 用例全过）

## Phase 5：联调（P1）✅
- [x] 5.1 `frontend/lib/services/engine_service.dart`
- [x] 5.2 `backend/tests/test_srs_integration.py`（3 用例全过：词簇级联 / force_review / 混淆对）

## Phase 6：验收（P1）
- [x] 6.1 `docs/qa_test_report.md`（16/16 PASS）
- [x] 6.2 `docs/device_test_report.md`（⚠️ 待 Flutter SDK 真机验收，B-004）
