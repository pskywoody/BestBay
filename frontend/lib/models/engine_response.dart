/// engine_response.dart —— 决策层返回模型（与后端 JudgeResponse 完全对齐）
class ScheduleItem {
  final String action;
  final String target;
  final int delay;

  ScheduleItem({required this.action, required this.target, required this.delay});

  factory ScheduleItem.fromJson(Map<String, dynamic> json) => ScheduleItem(
        action: json['action'],
        target: json['target'],
        delay: json['delay'],
      );
}

class MergedOutput {
  final String primaryDiagnosis;
  final String? secondaryDiagnosis;
  final List<String> tags;
  final List<ScheduleItem> schedules;
  final Map<String, dynamic> uiTrigger;

  MergedOutput({
    required this.primaryDiagnosis,
    this.secondaryDiagnosis,
    this.tags = const [],
    this.schedules = const [],
    required this.uiTrigger,
  });

  factory MergedOutput.fromJson(Map<String, dynamic> json) => MergedOutput(
        primaryDiagnosis: json['primary_diagnosis'],
        secondaryDiagnosis: json['secondary_diagnosis'],
        tags: List<String>.from(json['tags'] ?? []),
        schedules: (json['schedules'] as List? ?? [])
            .map((s) => ScheduleItem.fromJson(s))
            .toList(),
        uiTrigger: json['ui_trigger'] ?? {},
      );

  /// 弹窗样式：从后端 ui_trigger.popup_style 读取，未知样式默认红。
  String get popupStyle {
    final v = uiTrigger['popup_style'];
    return v is String ? v : 'diagnostic_red';
  }
}

class EngineResponse {
  final String status;
  final List<String> matchedRules;
  final MergedOutput mergedOutput;

  EngineResponse({
    required this.status,
    required this.matchedRules,
    required this.mergedOutput,
  });

  factory EngineResponse.fromJson(Map<String, dynamic> json) => EngineResponse(
        status: json['status'],
        matchedRules: List<String>.from(json['matched_rules'] ?? []),
        mergedOutput: MergedOutput.fromJson(json['merged_output']),
      );
}
