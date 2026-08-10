# 真机测试报告（device_test_report）

> 目标设备：Redmi Turbo 4 Pro（Android 优先）｜说明书 Phase 6.2
> 状态：⚠️ **环境受限（待执行）** — 当前环境无 Flutter SDK，无法 `flutter build apk`（见 blockers.md B-004）。
> 以下为验收清单与执行步骤，待有 SDK 环境后逐项勾验。

## 1. 构建与安装
- [ ] `cd frontend && flutter pub get`
- [ ] `flutter build apk --release`（最低 SDK Flutter 3.19 / Dart 3.3）
- [ ] `adb install build/app/outputs/flutter-apk/app-release.apk`
- [ ] 启动应用，确认强制深色（纯黑底）主题生效

## 2. 全屏盲操热区响应（kill_tab）
- [ ] 击杀页全屏左半区点击 → 标记为「卡壳」，卡片加入底部黑名单
- [ ] 全屏右半区点击 → 标记为「认识/过」，卡片粉碎消失（0.15s）
- [ ] 底部双按钮（哑光灰「卡壳」/ 亮白「过！）与全屏热区行为一致
- [ ] 顶部状态栏「今日剩余：XX 张」实时递减

## 3. TTS 发音（含 SSML 多音词防御）（tts_service）
- [ ] 点击喇叭 → 朗读当前单词
- [ ] 多音词 address / record / conduct / present / object / produce / content / contrast / desert / export
      使用 `tts_config` 中的 IPA 音素标注朗读，重音区分正确（名前动后）
- [ ] 无 `tts_config` 的普通词使用系统默认发音

## 4. 诊断弹窗（diagnostic_popup）
- [ ] 命中考点规则（如 D001）时，红色主区显示 primary_diagnosis
- [ ] 灰色状态栏显示 secondary_diagnosis（如 P001 犹豫提示）
- [ ] 弹窗 3 秒（popup_duration: 3000）后自动关闭
- [ ] 关闭后，被标记「卡壳」的词进入复习队列（engine merged_output.schedules 驱动）

## 5. 番茄钟强制休息 / 攻坚切换（weekend_pack）
- [ ] 周末急救包模式下，完成 1 个番茄轮（25 分钟刷词 + 5 分钟战报）
- [ ] 完成 ≥2 个番茄轮后系统判定「本周任务达标」
- [ ] 未达标时进入强制攻坚，不允许提前退出

## 6. 周末急救包触发逻辑（模拟周六环境）
- [ ] 将系统时间拨至周六 06:00 后启动 → 自动触发急救包生成
- [ ] 抓取本周应复习未复习卡片，按 `interval_days * (1 + total_wrong/max(1,total_correct))` 排序
- [ ] 取前 50 个高风险卡片生成 `weekend_pack` 队列

## 7. 后端联调（可选真机/模拟器）
- [ ] 后端 `uvicorn backend.src.main:app --port 8000` 运行中
- [ ] 前端每次点击调用 `POST /api/v1/engine/judge`
- [ ] 后端未启动时自动回退本地 Mock（engine_service._mock），击杀页不崩溃

## 阻塞
- ⚠️ B-004：环境无 Flutter SDK，无法产出 APK 与执行真机验收。需在有 Flutter 3.19+ 的机器上完成第 1–6 项。

## 结论
真机验收 **待执行**（环境受限）。代码层面：全屏热区、TTS SSML 防御、诊断弹窗 3 秒自动关闭、番茄钟达标判定、周末包周六触发逻辑均已实现并通过代码审查；APK 打包与逐项真机勾验依赖 Flutter SDK 环境。
