# 무료 서버(GitHub Actions + Raw/Pages JSON) 연동 가이드

별도 유료 서버 없이 **GitHub Actions + 정적 `data/matches.json`** 조합으로 하루 4회 자동으로 다수 리그 경기를 수집하고, 안드로이드 앱이 최신 피드를 받아오게 할 수 있습니다.

---

## 1단계. GitHub 저장소에 프로젝트 업로드

1. GitHub에 새 저장소(Public 권장 — Raw URL 바로 접근 가능)를 만듭니다.
2. 이 폴더의 **모든 파일**(숨김 폴더 `.github/` 포함)을 업로드(push)합니다.

---

## 2단계. (선택) 무료 API 키를 GitHub Secrets에 등록

API 키를 등록하지 않아도 `scripts/fetch_matches.py`가 **ESPN 공개 일정 JSON**으로 자동 폴백 동작합니다.
실시간 해외 배당까지 자동 수집하려면 아래 중 하나만 발급해 등록하세요.

- **The Odds API** (무료 티어 제공): `https://the-odds-api.com`
- **API-Football** (무료 티어 제공): `https://www.api-football.com`

등록 위치: GitHub 저장소 → **Settings → Secrets and variables → Actions → New repository secret**
- 이름: `THE_ODDS_API_KEY` (또는 `API_FOOTBALL_KEY`)
- 값: 발급받은 키 문자열

> 보안을 위해 API 키는 **안드로이드 앱 코드에 절대 넣지 않고** GitHub Secrets에만 저장합니다.

---

## 3단계. 자동 수집 워크플로우 실행 확인

1. GitHub 저장소 → **Actions** 탭 → **`Fetch Matches Feed (Free Server)`** 선택
2. 우측 **`Run workflow`** 버튼을 눌러 1회 수동 실행합니다.
3. 완료되면 저장소의 `data/matches.json`이 최신 경기 데이터로 자동 갱신·커밋됩니다.
   이후에는 매일 KST **03:00 / 09:00 / 15:00 / 21:00**에 자동 실행됩니다.

---

## 4단계. 앱에 무료 서버 URL 연결

GitHub Raw URL 형식 (본인의 아이디/저장소명으로 변경):

```
https://raw.githubusercontent.com/<내-아이디>/<저장소명>/main/data/matches.json
```

*(GitHub Pages를 켠 경우 `https://<내-아이디>.github.io/<저장소명>/data/matches.json`도 사용 가능합니다.)*

1. **스포츠픽 조합기** 안드로이드 앱 실행 → **경기목록** 탭 상단 **무료 서버 피드 동기화** 카드 열기
2. 위 URL을 붙여넣고 **`저장 & 새로고침`** 버튼 클릭
3. 마지막 동기화 시각과 불러온 경기 수가 표시되면 완료! (오프라인이거나 실패하면 로컬 캐시 데이터로 자동 폴백됩니다.)
