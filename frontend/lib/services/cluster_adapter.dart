import 'dart:convert';
import '../models/cluster_card.dart';

/// ClusterAdapter（Dart 版）—— 词簇 -> 卡片展开，语义与 Python src/cluster_adapter.py 一致。
class ClusterAdapter {
  /// 将词簇数组展开为卡片列表：core_word + 每个 family_node 各一张。
  static List<ClusterCard> expandAll(String jsonStr) {
    final List<dynamic> clusters = json.decode(jsonStr) as List<dynamic>;
    final List<ClusterCard> cards = [];
    for (final c in clusters) {
      final map = c as Map<String, dynamic>;
      final clusterId = map['cluster_id'] as String;
      final coreWord = map['core_word'] as String;
      final favMeaning = (map['favorite_meaning'] as String?) ?? '';
      final exList = (map['exam_sentences'] as List<dynamic>?) ?? [];
      final ex = exList.isNotEmpty ? exList.first as Map<String, dynamic> : <String, dynamic>{};
      final ttsConfig = map['tts_config'] as Map<String, dynamic>?;

      String? ttsFor(String w) =>
          ttsConfig != null && ttsConfig[w] != null ? ttsConfig[w] as String : null;

      // 1) 核心词卡片
      cards.add(ClusterCard(
        cardId: '${clusterId}__$coreWord',
        clusterId: clusterId,
        word: coreWord,
        pos: '',
        meaning: favMeaning,
        ph: (map['ph'] as String?) ?? '',
        sentence: (ex['stem'] as String?) ?? '',
        hint: (ex['hint'] as String?) ?? '',
        collocation: (map['writing_collocation'] as String?) ?? '',
        recallClue: (map['recall_clue'] as String?) ?? '',
        phoneme: ttsFor(coreWord),
      ));

      // 2) 派生词（family_nodes）卡片
      final fam = (map['family_nodes'] as List<dynamic>?) ?? [];
      for (final f in fam) {
        final fm = f as Map<String, dynamic>;
        final w = fm['word'] as String;
        cards.add(ClusterCard(
          cardId: '${clusterId}__$w',
          clusterId: clusterId,
          word: w,
          pos: (fm['pos'] as String?) ?? '',
          meaning: (fm['meaning'] as String?) ?? '',
          ph: '',
          sentence: (ex['stem'] as String?) ?? '',
          hint: (ex['hint'] as String?) ?? '',
          collocation: (map['writing_collocation'] as String?) ?? '',
          recallClue: (map['recall_clue'] as String?) ?? '',
          phoneme: ttsFor(w),
        ));
      }
    }
    return cards;
  }
}
