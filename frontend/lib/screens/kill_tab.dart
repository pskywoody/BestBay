/// kill_tab.dart —— 击杀页（消除模式）：ViewModel + 手势轮播 + 诊断弹窗
import 'package:flutter/material.dart';
import '../models/cluster_card.dart';
import '../models/fact.dart';
import '../models/engine_response.dart';
import '../services/engine_service.dart';
import '../services/tts_service.dart';
import '../theme/app_theme.dart';
import '../viewmodels/kill_tab_viewmodel.dart';
import '../widgets/flash_card.dart';
import '../widgets/diagnostic_popup.dart';
import '../widgets/tomato_timer.dart';
import '../screens/weekend_pack_page.dart';

class KillTab extends StatefulWidget {
  const KillTab({super.key});

  @override
  State<KillTab> createState() => _KillTabState();
}

class _KillTabState extends State<KillTab> {
  final _viewModel = KillTabViewModel();
  final _tts = TtsService();
  final _engine = EngineService(useMock: false);
  final String _sessionId = 'S_20260810';
  DateTime? _cardStartTime;

  @override
  void initState() {
    super.initState();
    _viewModel.loadCards();
    _cardStartTime = DateTime.now();
  }

  @override
  void dispose() {
    _viewModel.dispose();
    super.dispose();
  }

  void _resetTimer() {
    _cardStartTime = DateTime.now();
  }

  Future<void> _handleSubmit(bool correct) async {
    final dwellMs = _cardStartTime != null
        ? DateTime.now().difference(_cardStartTime!).inMilliseconds
        : 0;
    // 提交前先捕获当前卡（VM 提交后会移除该卡）
    final cards = _viewModel.cards;
    final idx = _viewModel.currentIndex;
    final Map<String, dynamic>? card =
        (idx >= 0 && idx < cards.length) ? cards[idx] : null;

    await _viewModel.submitResult(correct, dwellMs: dwellMs);
    _resetTimer();

    if (card == null) return;
    final userId = _viewModel.userId;
    if (userId == null) return;

    if (!correct) {
      // 答错 / 卡壳：调决策层诊断，红色弹窗
      final fact = Fact(
        sessionId: _sessionId,
        userId: userId,
        currentWord: card['word'] ?? '',
        userInput: card['meaning'] ?? '',
        actionType: 'answer_submit',
        dwellTime: dwellMs,
        context: Context(posBefore: 'ARTICLE', posAfter: 'NOUN'),
        historicalBehavior: HistoricalBehavior(errorCount24h: 0),
      );
      try {
        final EngineResponse response = await _engine.judge(fact);
        _showDiagnostic(response.mergedOutput, response.mergedOutput.popupStyle);
      } catch (_) {
        // 决策层不可用时静默跳过弹窗，不影响主流程
      }
    } else if (dwellMs > 3000) {
      // 答对但犹豫 >3s：绿色提醒弹窗
      _showDiagnostic(
        MergedOutput(
          primaryDiagnosis: '⏱ 答对但犹豫（>3秒）→ 建议巩固',
          secondaryDiagnosis: '记忆尚不牢固，可加入今日加练',
          uiTrigger: const {'popup_style': 'diagnostic_green'},
        ),
        'diagnostic_green',
      );
    }
  }

  void _showDiagnostic(MergedOutput output, String popupStyle) {
    showDialog(
      context: context,
      barrierDismissible: false,
      builder: (_) => DiagnosticPopup(
        primaryDiagnosis: output.primaryDiagnosis,
        secondaryDiagnosis: output.secondaryDiagnosis,
        popupStyle: popupStyle,
        duration: (output.uiTrigger['popup_duration'] is int)
            ? output.uiTrigger['popup_duration'] as int
            : 3000,
      ),
    );
  }

  void _openWeekendPack() {
    Navigator.push(
      context,
      MaterialPageRoute(builder: (_) => const WeekendPackPage()),
    );
  }

  Widget _buildWeekendPackButton() {
    return SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
        child: SizedBox(
          width: double.infinity,
          child: ElevatedButton.icon(
            onPressed: _openWeekendPack,
            icon: const Text('🚨', style: TextStyle(fontSize: 18)),
            label: const Text('急救包'),
            style: ElevatedButton.styleFrom(
              backgroundColor: Colors.redAccent,
              foregroundColor: Colors.white,
              padding: const EdgeInsets.symmetric(vertical: 14),
              textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
            ),
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _viewModel,
      builder: (context, _) {
        final state = _viewModel;

        if (state.isLoading) {
          return const Center(child: CircularProgressIndicator());
        }

        if (state.error != null) {
          return Center(
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Text('加载失败: ${state.error}'),
                const SizedBox(height: 16),
                ElevatedButton(
                  onPressed: state.loadCards,
                  child: const Text('重试'),
                ),
              ],
            ),
          );
        }

        if (state.cards.isEmpty) {
          return const Center(
            child: Text('今日已无待复习单词 🎉'),
          );
        }

        final card = state.cards[state.currentIndex];
        final cluster = (() {
          try {
            return ClusterCard.fromJson({
              ...card,
              'cluster_id': card['cluster_id'] ?? '',
              'sentence': card['example'] ?? '',
            });
          } catch (_) {
            return const ClusterCard(
              cardId: '',
              clusterId: '',
              word: '数据加载异常',
              pos: '',
              meaning: '请检查后端服务或重试',
              ph: '',
              sentence: '',
              hint: '',
              collocation: '',
              recallClue: '',
              phoneme: null,
            );
          }
        })();

        return Padding(
          padding: const EdgeInsets.all(16.0),
          child: Column(
            children: [
              const TomatoTimer(totalRounds: 3),
              Expanded(
                child: GestureDetector(
                  onHorizontalDragEnd: (details) {
                    // 只有滑动速度足够才触发，避免误触
                    if (details.primaryVelocity != null) {
                      final velocity = details.primaryVelocity!.abs();
                      if (velocity > 500) {
                        if (details.primaryVelocity! > 0) {
                          _handleSubmit(true); // 右滑 = 会了
                        } else {
                          _handleSubmit(false); // 左滑 = 不会
                        }
                      }
                    }
                  },
                  child: FlashCard(
                    word: cluster.word,
                    pos: cluster.pos,
                    meaning: cluster.meaning,
                    ph: cluster.ph,
                    sentence: cluster.sentence,
                    hint: cluster.hint,
                  ),
                ),
              ),
              const SizedBox(height: 12),
              // 底部操作栏：计数 + 发声按钮 + 会了/不会
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    '${state.currentIndex + 1} / ${state.cards.length}',
                    style: AppTextStyles.body.copyWith(color: Colors.grey[600]),
                  ),
                  IconButton(
                    icon: const Icon(Icons.volume_up, size: 32),
                    color: Colors.blueAccent,
                    onPressed: () => _tts.speak(cluster),
                    tooltip: '听发音',
                  ),
                  Row(
                    children: [
                      ElevatedButton.icon(
                        onPressed: () => _handleSubmit(false),
                        icon: const Icon(Icons.close),
                        label: const Text('不会'),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: Colors.red,
                          foregroundColor: Colors.white,
                        ),
                      ),
                      const SizedBox(width: 16),
                      ElevatedButton.icon(
                        onPressed: () => _handleSubmit(true),
                        icon: const Icon(Icons.check),
                        label: const Text('会了'),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: Colors.green,
                          foregroundColor: Colors.white,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
              const SizedBox(height: 8),
              _buildWeekendPackButton(),
            ],
          ),
        );
      },
    );
  }
}
