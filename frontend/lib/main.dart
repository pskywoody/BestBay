import 'package:flutter/material.dart';
import 'screens/kill_tab.dart';
import 'screens/arsenal_tab.dart';
import 'screens/dashboard_tab.dart';

void main() {
  // 强制深色模式 + 纯黑底色（全屏盲操场景）
  runApp(const BestBayApp());
}

class BestBayApp extends StatelessWidget {
  const BestBayApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: '百思背 BestBay',
      debugShowCheckedModeBanner: false,
      theme: ThemeData.dark().copyWith(
        primaryColor: Colors.black,
        scaffoldBackgroundColor: Colors.black,
        colorScheme: const ColorScheme.dark().copyWith(
          primary: Colors.white,
          surface: Colors.black,
        ),
      ),
      home: const MainTabs(),
    );
  }
}

/// 双 Tab：击杀（盲操清词）/ 军火库（词簇进度）。
class MainTabs extends StatefulWidget {
  const MainTabs({super.key});

  @override
  _MainTabsState createState() => _MainTabsState();
}

class _MainTabsState extends State<MainTabs> {
  int _tabIndex = 0;
  // 三个主 tab：击杀（盲操清词）/ 军火库（词簇进度）/ 总览（今日数据）
  final List<Widget> _pages = [
    const KillTab(),
    const ArsenalTab(),
    const DashboardTab(),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      body: _pages[_tabIndex],
      bottomNavigationBar: BottomNavigationBar(
        backgroundColor: Colors.black,
        selectedItemColor: Colors.white,
        unselectedItemColor: Colors.grey,
        currentIndex: _tabIndex,
        onTap: (i) => setState(() => _tabIndex = i),
        items: const [
          BottomNavigationBarItem(
            icon: Icon(Icons.flash_on),
            label: '击杀',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.inventory_2),
            label: '军火库',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.dashboard),
            label: '总览',
          ),
        ],
      ),
    );
  }
}
