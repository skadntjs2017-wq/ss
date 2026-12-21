# 스포츠픽 조합기 (SportsPickPro) APK 빌드 가이드

이 프로젝트는 **Kotlin + Jetpack Compose + Material 3** 기반의 안드로이드 앱입니다.
아래 3가지 방법 중 편한 방법으로 `app-debug.apk`를 빌드해 스마트폰에 설치할 수 있습니다.

---

## 방법 1. GitHub Actions로 자동 APK 빌드 (가장 간편)

1. GitHub에 새 저장소(Repository)를 만들고, 이 압축을 푼 폴더의 **모든 파일**(숨김 폴더 `.github/` 포함)을 업로드(push)합니다.
2. GitHub 저장소 상단의 **Actions** 탭으로 이동합니다.
3. **`Build Android Debug APK`** 워크플로우가 자동으로 실행됩니다. (수동 실행은 `Run workflow` 버튼 클릭)
4. 빌드가 완료되면 실행 기록 하단의 **Artifacts**에서 `SportsPickPro-debug-apk`를 다운로드해 압축을 풀면 `app-debug.apk` 파일을 얻을 수 있습니다.

---

## 방법 2. Android Studio에서 직접 빌드

1. Android Studio(Ladybug 이상 권장)를 실행합니다.
2. **Open**을 눌러 이 프로젝트 폴더(`SportsPickPro`)를 선택합니다.
3. Gradle Sync가 완료되면 상단 메뉴에서 **Build > Build Bundle(s) / APK(s) > Build APK(s)**를 클릭합니다.
4. 완료 알림의 `locate` 링크를 클릭하면 `app/build/outputs/apk/debug/app-debug.apk`가 열립니다.

---

## 방법 3. 터미널 스크립트로 빌드

Gradle 8.9 및 JDK 17, Android SDK(API 35)가 설치된 환경에서 실행합니다.

- **macOS / Linux:**
  ```bash
  chmod +x build-apk.sh
  ./build-apk.sh
  ```
- **Windows:**
  ```bat
  build-apk.bat
  ```

---

## 프로젝트 구성 요약

- `app/src/main/java/com/sportspick/combo/data/SampleData.kt`: 2026년 12월 22일 새벽 주요 4경기 초기 데이터
- `app/src/main/java/com/sportspick/combo/data/ComboStorage.kt`: `SharedPreferences` + JSON 기반 로컬 영구 저장
- `app/src/main/java/com/sportspick/combo/logic/ComboEngine.kt`: 동일 경기 중복 방지 및 목표 배당 조합 탐색 알고리즘
- `app/src/main/java/com/sportspick/combo/ui/screens/`: 경기목록 / 자동조합 / 조합함(계산기) / 보관함(ROI 집계) 화면

---

> **안내:** 본 앱은 경기 데이터 정리 및 조합 배당 계산을 돕는 참고용 분석 도구이며, 실제 적중이나 수익을 보장하지 않습니다.
