/// engine_service.dart —— 决策层客户端（支持真实调用 + Mock）
import 'package:http/http.dart' as http;
import 'dart:convert';
import '../models/fact.dart';
import '../models/engine_response.dart';

class EngineService {
  final String baseUrl;
  final bool useMock; // 便于离线演示 / 教学

  EngineService({this.baseUrl = 'http://localhost:8000', this.useMock = false});

  Future<EngineResponse> judge(Fact fact) async {
    if (useMock) {
      // 模拟延迟与返回
      await Future.delayed(const Duration(milliseconds: 300));
      return EngineResponse(
        status: 'success',
        matchedRules: ['D001'],
        mergedOutput: MergedOutput(
          primaryDiagnosis: '【Mock】冠词后缺形容词，应填 competitive',
          secondaryDiagnosis: null,
          tags: ['形副转换薄弱'],
          schedules: [],
          uiTrigger: {
            'show_popup': true,
            'popup_style': 'diagnostic_red',
            'popup_duration': 3000
          },
        ),
      );
    }

    final url = Uri.parse('$baseUrl/api/v1/engine/judge');
    final response = await http.post(
      url,
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode(fact.toJson()),
    );

    if (response.statusCode != 200) {
      throw Exception('Engine judge failed: ${response.body}');
    }

    return EngineResponse.fromJson(jsonDecode(response.body));
  }
}
