import 'package:flutter/material.dart';
import '../theme/app_theme.dart';

class FlashCard extends StatelessWidget {
  final String word;
  final String? pos;
  final String meaning;
  final String? ph;
  final String? sentence;
  final String? hint;

  const FlashCard({
    super.key,
    required this.word,
    this.pos,
    required this.meaning,
    this.ph,
    this.sentence,
    this.hint,
  });

  @override
  Widget build(BuildContext context) {
    final String posText = pos ?? '';
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.fromLTRB(20, 28, 20, 28),
      decoration: BoxDecoration(
        color: AppColors.cardBackground,
        borderRadius: BorderRadius.circular(16),
        boxShadow: const [
          BoxShadow(
            color: AppColors.shadow,
            spreadRadius: 2,
            blurRadius: 8,
            offset: Offset(0, 4),
          ),
        ],
      ),
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          // 主词
          Text(
            word,
            style: AppTextStyles.headline,
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 8),
          // 音标
          if (ph != null && ph!.isNotEmpty)
            Text(
              ph!,
              style: AppTextStyles.phonetic,
              textAlign: TextAlign.center,
            ),
          const SizedBox(height: 12),
          // 词性 + 释义
          Text(
            '$posText $meaning'.trim(),
            style: AppTextStyles.meaning,
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 20),
          // 例句（带分隔线）
          if (sentence != null && sentence!.isNotEmpty) ...[
            const Divider(color: AppColors.divider, thickness: 1, height: 1),
            const SizedBox(height: 16),
            Text(
              '📝 $sentence',
              style: AppTextStyles.example,
              textAlign: TextAlign.center,
            ),
          ],
          const SizedBox(height: 16),
          // 考点提示
          if (hint != null && hint!.isNotEmpty)
            Text(
              '💡 考点：$hint',
              style: AppTextStyles.hint,
              textAlign: TextAlign.center,
            ),
        ],
      ),
    );
  }
}
