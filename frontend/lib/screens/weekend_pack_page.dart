/// weekend_pack_page.dart —— 周末急救包页
/// 展示被 judge 标记进「待清剿列表」的词（用户在击杀中挣扎过的词）。
import 'package:flutter/material.dart';
import '../services/srs_service.dart';
import '../models/cluster_progress.dart';

class WeekendPackPage extends StatefulWidget {
  const WeekendPackPage({super.key});

  @override
  _WeekendPackPageState createState() => _WeekendPackPageState();
}

class _WeekendPackPageState extends State<WeekendPackPage> {
  final SrsService _srs = SrsService();
  final String _userId = 'U_10086';
  List<WeekendPackItem> _items = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final items = await _srs.fetchWeekendPack(_userId);
    if (mounted) {
      setState(() {
        _items = items;
        _loading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        backgroundColor: Colors.black,
        iconTheme: const IconThemeData(color: Colors.white),
        title: const Text('🚨 周末急救包',
            style: TextStyle(color: Colors.white)),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _items.isEmpty
              ? const Center(
                  child: Text(
                    '急救包是空的 🎉\n击杀中挣扎过的词会进这里',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: Colors.white70, fontSize: 16),
                  ),
                )
              : ListView.separated(
                  itemCount: _items.length,
                  separatorBuilder: (_, __) =>
                      const Divider(color: Colors.grey),
                  itemBuilder: (context, i) {
                    final it = _items[i];
                    return ListTile(
                      title: Text(it.word,
                          style: const TextStyle(
                              color: Colors.white,
                              fontSize: 20,
                              fontWeight: FontWeight.bold)),
                      subtitle: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          if (it.meaning.isNotEmpty)
                            Text(it.meaning,
                                style: TextStyle(color: Colors.grey[400])),
                          const SizedBox(height: 4),
                          Text(it.reason,
                              style: const TextStyle(
                                  color: Colors.redAccent, fontSize: 12)),
                        ],
                      ),
                    );
                  },
                ),
    );
  }
}
