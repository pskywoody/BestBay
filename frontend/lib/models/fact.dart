/// fact.dart —— 感知层事实模型（与后端 JudgeRequest 完全对齐）
class Context {
  final String? posBefore;
  final String? posAfter;
  final List<String> semanticTags;

  Context({this.posBefore, this.posAfter, this.semanticTags = const []});

  Map<String, dynamic> toJson() => {
        'pos_before': posBefore,
        'pos_after': posAfter,
        'semantic_tags': semanticTags,
      };
}

class HistoricalBehavior {
  final int consecutiveFastKnow;
  final int errorCount24h;

  HistoricalBehavior({this.consecutiveFastKnow = 0, this.errorCount24h = 0});

  Map<String, dynamic> toJson() => {
        'consecutive_fast_know': consecutiveFastKnow,
        'error_count_24h': errorCount24h,
      };
}

class Fact {
  final String sessionId;
  final String userId;
  final String currentWord;
  final String userInput;
  final String actionType;
  final int dwellTime;
  final Context context;
  final HistoricalBehavior historicalBehavior;

  Fact({
    required this.sessionId,
    required this.userId,
    required this.currentWord,
    required this.userInput,
    required this.actionType,
    required this.dwellTime,
    required this.context,
    required this.historicalBehavior,
  });

  Map<String, dynamic> toJson() => {
        'session_id': sessionId,
        'user_id': userId,
        'current_word': currentWord,
        'user_input': userInput,
        'action_type': actionType,
        'dwell_time': dwellTime,
        'context': context.toJson(),
        'historical_behavior': historicalBehavior.toJson(),
      };
}
