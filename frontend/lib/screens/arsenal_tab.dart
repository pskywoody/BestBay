/// arsenal_tab.dart —— 军火库词簇进度页
/// 展示全部词簇（116 个）的掌握率，按掌握率降序排列。
import 'package:flutter/material.dart';
import '../services/srs_service.dart';
import '../models/cluster_progress.dart';

class ArsenalTab extends StatefulWidget {
  const ArsenalTab({super.key});

  @override
  _ArsenalTabState createState() => _ArsenalTabState();
}

class _ArsenalTabState extends State<ArsenalTab> {
  final SrsService _srs = SrsService();
  final String _userId = 'U_10086';
  List<ClusterProgress> _clusters = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final list = await _srs.fetchClusterProgress(_userId);
    if (mounted) {
      setState(() {
        _clusters = list;
        _loading = false;
      });
    }
  }

  Color _statusColor(String status) {
    switch (status) {
      case 'mastered':
        return Colors.greenAccent;
      case 'learning':
        return Colors.orangeAccent;
      default:
        return Colors.grey;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        backgroundColor: Colors.black,
        iconTheme: const IconThemeData(color: Colors.white),
        title: Text('军火库 · ${_clusters.length} 词簇',
            style: const TextStyle(color: Colors.white)),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () {
              setState(() => _loading = true);
              _load();
            },
          ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : ListView.separated(
              itemCount: _clusters.length,
              separatorBuilder: (_, __) =>
                  const Divider(color: Colors.grey),
              itemBuilder: (context, i) {
                final c = _clusters[i];
                final pct = (c.masteryRate * 100).round();
                return ListTile(
                  title: Row(
                    children: [
                      Expanded(
                        child: Text(c.coreWord,
                            style: const TextStyle(
                                color: Colors.white,
                                fontSize: 18,
                                fontWeight: FontWeight.bold)),
                      ),
                      Text('$pct%',
                          style: TextStyle(
                              color: _statusColor(c.status), fontSize: 14)),
                    ],
                  ),
                  subtitle: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                          '${c.clusterId} · ${c.level} · 掌握 ${c.masteredCards}/${c.totalCards}',
                          style:
                              TextStyle(color: Colors.grey[400], fontSize: 12)),
                      const SizedBox(height: 6),
                      LinearProgressIndicator(
                        value: c.masteryRate,
                        backgroundColor: Colors.grey[850],
                        color: _statusColor(c.status),
                        minHeight: 6,
                      ),
                    ],
                  ),
                );
              },
            ),
    );
  }
}
