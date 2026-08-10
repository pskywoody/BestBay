/// dashboard_tab.dart —— 今日总览（B 功能）
///
/// 布局：标题「今日总览」 + 2x2 统计卡片（待复习 / 已掌握 / 连续打卡 / 今日学习）
/// + 底部今日目标进度条。数据通过 FutureBuilder 加载。
///
/// 当前使用本地模拟数据（见 [_useMock]）。后端就绪后把 [_useMock] 改为 false，
/// 即可切换为真实接口 [SrsService.fetchStats]（GET /api/v1/srs/stats?user_id=xxx）。
import 'package:flutter/material.dart';
import '../services/srs_service.dart';
import '../services/user_service.dart';
import '../theme/app_theme.dart';

class DashboardTab extends StatefulWidget {
  const DashboardTab({super.key});

  @override
  State<DashboardTab> createState() => _DashboardTabState();
}

class _DashboardTabState extends State<DashboardTab> {
  // TODO: 后端 /api/v1/srs/stats 就绪后改为 false，并删除下方 mock 数据。
  static const bool _useMock = true;

  // 本地模拟数据（后端统计接口待对接）。字段含义见 StatCard 标签。
  static const Map<String, dynamic> _mockStats = {
    'due': 12, // 待复习数
    'mastered': 186, // 已掌握数
    'streak': 7, // 连续打卡天数
    'minutes': 23, // 今日学习分钟数
  };

  // 每日学习目标分钟数（静态）
  static const int _dailyTargetMinutes = 30;

  late Future<Map<String, dynamic>> _future;

  @override
  void initState() {
    super.initState();
    _future = _loadStats();
  }

  Future<Map<String, dynamic>> _loadStats() async {
    if (_useMock) {
      // 模拟网络延迟，便于预览加载态；真实接口无需此延迟。
      await Future.delayed(const Duration(milliseconds: 400));
      return _mockStats;
    }
    // 真实接口（后端就绪后启用）：GET /api/v1/srs/stats?user_id=xxx
    final userId = await UserService.getUserId();
    return await SrsService().fetchStats(userId);
  }

  void _retry() => setState(() => _future = _loadStats());

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(24, 28, 24, 28),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text('今日总览', style: _titleStyle),
              const SizedBox(height: 20),
              Expanded(
                child: FutureBuilder<Map<String, dynamic>>(
                  future: _future,
                  builder: (context, snapshot) {
                    if (snapshot.connectionState != ConnectionState.done) {
                      return const Center(child: CircularProgressIndicator());
                    }
                    if (snapshot.hasError || snapshot.data == null) {
                      return _buildError();
                    }
                    return _buildContent(snapshot.data!);
                  },
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildError() {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.cloud_off, color: Colors.grey, size: 48),
          const SizedBox(height: 12),
          const Text('统计数据加载失败', style: AppTextStyles.body),
          const SizedBox(height: 16),
          ElevatedButton(onPressed: _retry, child: const Text('重试')),
        ],
      ),
    );
  }

  Widget _buildContent(Map<String, dynamic> stats) {
    final due = stats['due'] ?? 0;
    final mastered = stats['mastered'] ?? 0;
    final streak = stats['streak'] ?? 0;
    final minutes = stats['minutes'] ?? 0;

    return Column(
      children: [
        GridView.count(
          crossAxisCount: 2,
          shrinkWrap: true,
          crossAxisSpacing: 16,
          mainAxisSpacing: 16,
          childAspectRatio: 1.5,
          children: [
            _StatCard(
              icon: Icons.replay,
              label: '待复习',
              value: '$due',
              accent: AppColors.wrong,
            ),
            _StatCard(
              icon: Icons.check_circle,
              label: '已掌握',
              value: '$mastered',
              accent: AppColors.correct,
            ),
            _StatCard(
              icon: Icons.local_fire_department,
              label: '连续打卡',
              value: '$streak 天',
              accent: Colors.orangeAccent,
            ),
            _StatCard(
              icon: Icons.timer,
              label: '今日学习',
              value: '$minutes 分',
              accent: AppColors.primary,
            ),
          ],
        ),
        const SizedBox(height: 20),
        _buildProgress(minutes),
      ],
    );
  }

  Widget _buildProgress(int minutes) {
    final ratio = (minutes / _dailyTargetMinutes).clamp(0.0, 1.0);
    return Card(
      color: AppColors.cardBackground,
      shape: RoundedRectangleBorder(
        side: const BorderSide(color: AppColors.divider),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('今日目标进度（$minutes / $_dailyTargetMinutes 分）',
                style: AppTextStyles.body),
            const SizedBox(height: 12),
            LinearProgressIndicator(
              value: ratio,
              backgroundColor: AppColors.divider,
              valueColor:
                  const AlwaysStoppedAnimation<Color>(Colors.blueAccent),
            ),
          ],
        ),
      ),
    );
  }

  static const TextStyle _titleStyle = TextStyle(
    fontSize: 28,
    fontWeight: FontWeight.bold,
    color: AppColors.textPrimary,
  );
}

class _StatCard extends StatelessWidget {
  final IconData icon;
  final String label;
  final String value;
  final Color accent;

  const _StatCard({
    required this.icon,
    required this.label,
    required this.value,
    required this.accent,
  });

  @override
  Widget build(BuildContext context) {
    return Card(
      color: AppColors.cardBackground,
      shape: RoundedRectangleBorder(
        side: const BorderSide(color: AppColors.divider),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, color: accent, size: 28),
            const SizedBox(height: 12),
            Text(
              value,
              style: const TextStyle(
                fontSize: 32,
                fontWeight: FontWeight.bold,
                color: AppColors.textPrimary,
              ),
            ),
            const SizedBox(height: 4),
            Text(label, style: AppTextStyles.body),
          ],
        ),
      ),
    );
  }
}
