@echo off
chcp 65001 >nul
echo [스포츠픽 조합기] Debug APK 빌드를 시작합니다...

if exist "gradlew.bat" (
  call gradlew.bat assembleDebug
) else (
  where gradle >nul 2>nul
  if %ERRORLEVEL% EQU 0 (
    call gradle assembleDebug
  ) else (
    echo 오류: gradlew.bat 또는 gradle 명령을 찾을 수 없습니다.
    echo Android Studio에서 프로젝트를 열어 Build ^> Build APK(s)를 실행하거나 Gradle 8.9를 설치해 주세요.
    exit /b 1
  )
)

echo 빌드 완료! APK 경로: app\build\outputs\apk\debug\app-debug.apk
