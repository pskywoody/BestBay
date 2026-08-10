import 'package:flutter/material.dart';
import '../services/srs_service.dart';
import '../services/user_service.dart';

/// 击杀页 ViewModel：把加载 / 提交 / 状态管理从 UI 抽离。
/// UI 只通过 AnimatedBuilder 监听本对象，调用 loadCards / submitResult。
class KillTabViewModel extends ChangeNotifier {
  final SrsService _srs = SrsService();
  String? _userId;

  List<Map<String, dynamic>> cards = [];
  int currentIndex = 0;
  bool isLoading = true;
  String? error;
  bool _disposed = false;

  /// 确保 _userId 已初始化（首次从 SharedPreferences 读取/生成）
  Future<void> _ensureUserId() async {
    _userId ??= await UserService.getUserId();
  }

  /// 获取当前用户 ID（供 UI 使用，如诊断弹窗）
  String? get userId => _userId;

  Future<void> loadCards() async {
    if (_disposed) return;
    await _ensureUserId();
    isLoading = true;
    error = null;
    notifyListeners();

    try {
      final items = await _srs.fetchToday(_userId!);
      if (_disposed) return;
      cards = List<Map<String, dynamic>>.from(items);
      currentIndex = 0;
      isLoading = false;
      notifyListeners();
    } catch (e) {
      if (_disposed) return;
      error = e.toString();
      isLoading = false;
      notifyListeners();
    }
  }

  Future<void> submitResult(bool correct, {int dwellMs = 0}) async {
    if (_disposed || cards.isEmpty || currentIndex >= cards.length) return;
    await _ensureUserId(); // 保险，通常已有值
    final card = cards[currentIndex];
    try {
      // 后端签名: submitFeedback(userId, cardId, result, dwell)
      await _srs.submitFeedback(
        _userId!,
        card['card_id'] ?? card['id'], // 兼容两种键名
        correct ? 'correct' : 'wrong',
        dwellMs,
      );
      if (_disposed) return;

      cards.removeAt(currentIndex);
      if (currentIndex >= cards.length && cards.isNotEmpty) {
        currentIndex = cards.length - 1;
      }
      notifyListeners();

      // 如果卡片清空，自动加载下一批
      if (cards.isEmpty) {
        await loadCards();
      }
    } catch (e) {
      if (_disposed) return;
      error = e.toString();
      notifyListeners();
    }
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }
}
