import 'package:flutter/material.dart';

/// 顶部状态栏：显示「今日剩余：XX 张」+ 线性进度条。
class ProgressBar extends StatelessWidget {
  final int remaining;
  final int total;

  const ProgressBar({super.key, required this.remaining, required this.total});

  @override
  Widget build(BuildContext context) {
    final done = total - remaining;
    final ratio = total > 0 ? (done / total).clamp(0.0, 1.0) : 0.0;
    return SafeArea(
      child: Container(
        color: Colors.black,
        padding: const EdgeInsets.fromLTRB(16, 10, 16, 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '今日剩余：$remaining 张',
              style: const TextStyle(color: Colors.white, fontSize: 16),
            ),
            const SizedBox(height: 6),
            LinearProgressIndicator(
              value: ratio,
              backgroundColor: Colors.grey[850],
              color: Colors.white,
              minHeight: 4,
            ),
          ],
        ),
      ),
    );
  }
}
