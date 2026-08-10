@echo off
echo [1/4] 清理旧构建...
cd /d D:\bestbay\frontend
flutter clean
echo [2/4] 获取依赖...
flutter pub get
echo [3/4] 构建 APK...
flutter build apk --release
echo [4/4] 完成！APK 位置：
echo build/app/outputs/flutter-apk/app-release.apk
pause
