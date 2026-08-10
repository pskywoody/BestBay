/// diagnostic_popup.dart —— 击杀页诊断弹窗
///
/// 背景色按 popupStyle 切换：
///   'diagnostic_green'  -> 绿色 #2E7D32（答对但犹豫）
///   其余 / 未知         -> 红色 #E54D4D（答错 / 卡壳 / 默认兜底）
/// 文字统一白色；duration 毫秒后自动关闭（也支持手动“收到”关闭）。
import 'dart:async';
import 'package:flutter/material.dart';

class DiagnosticPopup extends StatefulWidget {
  final String primaryDiagnosis;
  final String? secondaryDiagnosis;
  final String popupStyle; // 'diagnostic_red' | 'diagnostic_green'
  final int duration; // 自动关闭时长（ms）

  const DiagnosticPopup({
    super.key,
    required this.primaryDiagnosis,
    this.secondaryDiagnosis,
    this.popupStyle = 'diagnostic_red',
    this.duration = 3000,
  });

  @override
  State<DiagnosticPopup> createState() => _DiagnosticPopupState();
}

class _DiagnosticPopupState extends State<DiagnosticPopup> {
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _timer = Timer(Duration(milliseconds: widget.duration), () {
      if (mounted && Navigator.of(context).canPop()) {
        Navigator.of(context).pop();
      }
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Color get _backgroundColor =>
      widget.popupStyle == 'diagnostic_green'
          ? const Color(0xFF2E7D32) // 绿色
          : const Color(0xFFE54D4D); // 红色（含默认兜底）

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      backgroundColor: _backgroundColor,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      title: Text(
        widget.primaryDiagnosis,
        style: const TextStyle(
          color: Colors.white,
          fontWeight: FontWeight.bold,
          fontSize: 18,
        ),
      ),
      content: widget.secondaryDiagnosis != null &&
              widget.secondaryDiagnosis!.isNotEmpty
          ? Text(
              widget.secondaryDiagnosis!,
              style: const TextStyle(color: Colors.white, fontSize: 14),
            )
          : null,
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('收到', style: TextStyle(color: Colors.white)),
        ),
      ],
    );
  }
}
