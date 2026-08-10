/// cluster_progress.dart —— 军火库词簇进度 / 周末急救包 数据模型
///
/// 与后端契约对齐：
///   GET /api/v1/srs/cluster_progress  -> List<ClusterProgress>
///   GET /api/v1/srs/weekend_pack       -> List<WeekendPackItem>

class ClusterProgress {
  final String clusterId;
  final String coreWord;
  final String ph;
  final String level;
  final String examFrequency;
  final int difficulty;
  final int masteredCards;
  final int totalCards;
  final int studied;
  final double masteryRate;
  final String status; // "new" | "learning" | "mastered"

  const ClusterProgress({
    required this.clusterId,
    required this.coreWord,
    required this.ph,
    required this.level,
    required this.examFrequency,
    required this.difficulty,
    required this.masteredCards,
    required this.totalCards,
    required this.studied,
    required this.masteryRate,
    required this.status,
  });

  factory ClusterProgress.fromJson(Map<String, dynamic> json) {
    final rate = json['mastery_rate'];
    return ClusterProgress(
      clusterId: (json['cluster_id'] ?? '').toString(),
      coreWord: (json['core_word'] ?? '').toString(),
      ph: (json['ph'] ?? '').toString(),
      level: (json['level'] ?? '').toString(),
      examFrequency: (json['exam_frequency'] ?? '').toString(),
      difficulty: json['difficulty'] is int
          ? json['difficulty']
          : int.tryParse(json['difficulty']?.toString() ?? '') ?? 0,
      masteredCards: json['mastered_cards'] ?? 0,
      totalCards: json['total_cards'] ?? 0,
      studied: json['studied'] ?? 0,
      masteryRate: rate is num ? rate.toDouble() : 0.0,
      status: (json['status'] ?? 'new').toString(),
    );
  }
}

class WeekendPackItem {
  final String word;
  final String meaning;
  final String reason;

  const WeekendPackItem({
    required this.word,
    required this.meaning,
    required this.reason,
  });

  factory WeekendPackItem.fromJson(Map<String, dynamic> json) {
    return WeekendPackItem(
      word: (json['word'] ?? '').toString(),
      meaning: (json['meaning'] ?? '').toString(),
      reason: (json['reason'] ?? '').toString(),
    );
  }
}
