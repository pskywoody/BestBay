/// 卡片模型 —— 词簇展开后的最小刷词单元（对应 Python ClusterAdapter 输出）。
class ClusterCard {
  final String cardId;
  final String clusterId;
  final String word;
  final String pos;
  final String meaning;
  final String ph;
  final String sentence;
  final String hint;
  final String collocation;
  final String recallClue;
  final String? phoneme; // 新增：SSML 音素标注（多音词防御），可空

  const ClusterCard({
    required this.cardId,
    required this.clusterId,
    required this.word,
    required this.pos,
    required this.meaning,
    required this.ph,
    required this.sentence,
    required this.hint,
    required this.collocation,
    required this.recallClue,
    this.phoneme, // 可选
  });

  factory ClusterCard.fromJson(Map<String, dynamic> json) {
    return ClusterCard(
      cardId: json['card_id']?.toString() ?? '',
      clusterId: json['cluster_id']?.toString() ?? '',
      word: json['word']?.toString() ?? '',
      pos: json['pos']?.toString() ?? '',
      meaning: json['meaning']?.toString() ?? '',
      ph: json['ph']?.toString() ?? '',
      sentence: json['sentence']?.toString() ?? json['example']?.toString() ?? '',
      hint: json['hint']?.toString() ?? '',
      collocation: json['collocation']?.toString() ?? '',
      recallClue: json['recall_clue']?.toString() ?? '',
      phoneme: json['phoneme']?.toString(),
    );
  }
}
