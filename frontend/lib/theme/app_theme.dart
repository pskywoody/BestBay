import 'package:flutter/material.dart';

/// 全局主题常量：把字号 / 颜色集中管理，改主题只动这一个文件。
/// 当前为深色（黑底白字）基调；如需紫色品牌色，改 [AppColors.primary] 即可。
class AppColors {
  static const Color primary = Colors.white; // 深色背景上的主强调色
  static const Color cardBackground = Colors.black; // 卡面黑底
  static const Color textPrimary = Colors.white; // 主词
  static const Color textSecondary = Colors.white70; // 释义
  static const Color phonetic = Color(0xFF9E9E9E); // 音标 grey[500]
  static const Color example = Color(0xFFBDBDBD); // 例句 grey[400]
  static const Color hint = Colors.amberAccent; // 考点提示
  static const Color wrong = Colors.red; // 「不会」
  static const Color correct = Colors.green; // 「会了」
  static const Color divider = Color(0xFF616161); // 例句上方分隔线 grey[700]
  static const Color shadow = Color(0x4D9E9E9E); // 卡面阴影（grey 30% 透明度）
}

class AppTextStyles {
  static const TextStyle headline = TextStyle(
    fontSize: 48,
    fontWeight: FontWeight.bold,
    color: AppColors.textPrimary,
  );
  static const TextStyle phonetic = TextStyle(
    fontSize: 20,
    fontStyle: FontStyle.italic,
    color: AppColors.phonetic,
  );
  static const TextStyle meaning = TextStyle(
    fontSize: 18,
    color: AppColors.textSecondary,
  );
  static const TextStyle example = TextStyle(
    fontSize: 16,
    color: AppColors.example,
  );
  static const TextStyle hint = TextStyle(
    fontSize: 15,
    fontWeight: FontWeight.bold,
    color: AppColors.hint,
  );
  static const TextStyle body = TextStyle(
    fontSize: 14,
    color: AppColors.textSecondary,
  );
}
