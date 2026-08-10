import 'package:shared_preferences/shared_preferences.dart';

/// 用户体系：用 SharedPreferences 持久化 userId，替代硬编码。
class UserService {
  static const String _keyUserId = 'user_id';

  /// 获取当前用户 ID，如果不存在则生成一个新 ID 并持久化。
  static Future<String> getUserId() async {
    final prefs = await SharedPreferences.getInstance();
    String? userId = prefs.getString(_keyUserId);
    if (userId == null || userId.isEmpty) {
      // 生成简单唯一 ID（时间戳 + 微秒随机数）
      userId = DateTime.now().millisecondsSinceEpoch.toString() +
          (1000 + DateTime.now().microsecond % 1000).toString();
      await prefs.setString(_keyUserId, userId);
    }
    return userId;
  }
}
