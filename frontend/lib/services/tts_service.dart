import 'package:flutter_tts/flutter_tts.dart';
import '../models/cluster_card.dart';

/// TTS 发音服务（多音词 SSML 防御）。
///
/// 若卡片携带 phoneme（SSML 音素标注，如
/// `<phoneme alphabet="ipa" ph="əˈdres">address</phoneme>`），优先用音素标注朗读，
/// 规避多音词系统默认发音错误；否则使用系统默认发音朗读单词。
/// 部分平台（如 Web）不完全支持 SSML，若 SSML 朗读抛错则回退普通朗读。
class TtsService {
  final FlutterTts _flutterTts = FlutterTts();

  Future<void> speak(ClusterCard card) async {
    final word = card.word;
    final phoneme = card.phoneme;

    if (phoneme != null && phoneme.isNotEmpty) {
      final ssml = '<phoneme alphabet="ipa" ph="$phoneme">$word</phoneme>';
      try {
        await _flutterTts.setLanguage('en-US');
        await _flutterTts.setSpeechRate(0.5);
        await _flutterTts.speak(ssml);
        return;
      } catch (_) {
        // 部分平台（如 Web）不支持 SSML，回退普通朗读
      }
    }
    await _flutterTts.setLanguage('en-US');
    await _flutterTts.setSpeechRate(0.5);
    await _flutterTts.speak(word);
  }

  Future<void> stop() async => _flutterTts.stop();
}
