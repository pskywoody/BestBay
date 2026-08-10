import 'dart:async';
import 'package:flutter/material.dart';

/// 番茄钟状态栏：显示当前轮次、状态（攻坚/休息）与倒计时。
/// 默认 25 分钟攻坚 + 5 分钟休息，循环至 totalRounds 轮。
class TomatoTimer extends StatefulWidget {
  final int totalRounds;

  const TomatoTimer({super.key, this.totalRounds = 3});

  @override
  State<TomatoTimer> createState() => _TomatoTimerState();
}

class _TomatoTimerState extends State<TomatoTimer> {
  static const int _workSeconds = 25 * 60;
  static const int _breakSeconds = 5 * 60;

  int _currentRound = 1;
  int _secondsLeft = _workSeconds;
  Timer? _timer;
  bool _isBreak = false;

  @override
  void initState() {
    super.initState();
    _startTimer();
  }

  void _startTimer() {
    _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
      setState(() {
        if (_secondsLeft == 0) {
          _isBreak = !_isBreak;
          _secondsLeft = _isBreak ? _breakSeconds : _workSeconds;
          if (!_isBreak) {
            // 一轮休息结束、回到攻坚：轮次 +1（封顶 totalRounds）
            _currentRound = _currentRound < widget.totalRounds
                ? _currentRound + 1
                : _currentRound;
          }
        } else {
          _secondsLeft--;
        }
      });
    });
  }

  @override
  Widget build(BuildContext context) {
    final minutes = (_secondsLeft ~/ 60).toString().padLeft(2, '0');
    final seconds = (_secondsLeft % 60).toString().padLeft(2, '0');
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: Colors.white12)),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text('🍅 $_currentRound/${widget.totalRounds}',
              style: const TextStyle(color: Colors.white70, fontSize: 15)),
          Text(_isBreak ? '☕️ 休息' : '⚔️ 攻坚',
              style: TextStyle(
                  color: _isBreak ? Colors.greenAccent : Colors.redAccent,
                  fontSize: 15,
                  fontWeight: FontWeight.w600)),
          Text('$minutes:$seconds',
              style: const TextStyle(
                  color: Colors.white,
                  fontSize: 20,
                  fontWeight: FontWeight.bold)),
        ],
      ),
    );
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }
}
