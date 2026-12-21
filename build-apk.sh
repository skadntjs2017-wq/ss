#!/usr/bin/env bash
set -euo pipefail

echo "[스포츠픽 조합기] Debug APK 빌드를 시작합니다..."
if [ -x "./gradlew" ]; then
  ./gradlew assembleDebug
elif command -v gradle >/dev/null 2>&1; then
  gradle assembleDebug
else
  echo "오류: gradlew 또는 gradle 명령을 찾을 수 없습니다."
  echo "Android Studio에서 프로젝트를 열어 Build > Build APK(s)를 실행하거나 Gradle 8.9를 설치해 주세요."
  exit 1
fi

echo "빌드 완료! APK 경로: app/build/outputs/apk/debug/app-debug.apk"
