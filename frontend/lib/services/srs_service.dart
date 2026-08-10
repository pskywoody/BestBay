/// srs_service.dart —— 学习层客户端（今日待办 / 反馈 / 急救包 / 词簇进度）
import 'package:http/http.dart' as http;
import 'dart:convert';
import '../models/cluster_progress.dart';

class SrsService {
  final String baseUrl;

  SrsService({this.baseUrl = 'http://localhost:8000'});

  Future<List<dynamic>> fetchToday(String userId) async {
    final url = Uri.parse('$baseUrl/api/v1/srs/today?user_id=$userId');
    final response = await http.get(url);
    if (response.statusCode != 200) return [];
    return jsonDecode(response.body)['items'];
  }

  Future<void> submitFeedback(
      String userId, String cardId, String result, int dwellTime) async {
    final url = Uri.parse('$baseUrl/api/v1/srs/feedback');
    await http.post(url,
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'user_id': userId,
          'card_id': cardId,
          'result': result,
          'dwell_time': dwellTime,
        }));
  }

  /// 周末急救包：返回用户「挣扎过」被标记进待清剿列表的词。
  Future<List<WeekendPackItem>> fetchWeekendPack(String userId) async {
    final url = Uri.parse('$baseUrl/api/v1/srs/weekend_pack?user_id=$userId');
    final response = await http.get(url);
    if (response.statusCode != 200) return [];
    final data = jsonDecode(response.body);
    final items = (data['items'] as List?) ?? [];
    return items.map((e) => WeekendPackItem.fromJson(e)).toList();
  }

  /// 军火库词簇进度：返回全部词簇的掌握率（按掌握率降序）。
  Future<List<ClusterProgress>> fetchClusterProgress(String userId) async {
    final url =
        Uri.parse('$baseUrl/api/v1/srs/cluster_progress?user_id=$userId');
    final response = await http.get(url);
    if (response.statusCode != 200) return [];
    final data = jsonDecode(response.body);
    final clusters = (data['clusters'] as List?) ?? [];
    return clusters.map((e) => ClusterProgress.fromJson(e)).toList();
  }

  /// 今日总览统计：返回聚合指标（待复习数 / 已掌握数 / 连续打卡天数 / 今日学习分钟数）。
  /// 对应后端 GET /api/v1/srs/stats?user_id=xxx。
  ///
  /// 注意：该后端接口当前尚未实现，[DashboardTab] 暂时使用本地模拟数据；
  /// 后端就绪后由 DashboardTab 切换为调用本方法即可（见 dashboard_tab.dart 的 `_useMock`）。
  Future<Map<String, dynamic>> fetchStats(String userId) async {
    final url = Uri.parse('$baseUrl/api/v1/srs/stats?user_id=$userId');
    final response = await http.get(url);
    if (response.statusCode == 200) {
      return jsonDecode(response.body) as Map<String, dynamic>;
    } else {
      throw Exception('Failed to load stats (${response.statusCode})');
    }
  }
}
