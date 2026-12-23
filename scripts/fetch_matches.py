#!/usr/bin/env python3
"""
SportsPickPro v4 무료 티어 경기/배당 수집 + 샤프/xG/컵 분석 엔진
Repo: https://github.com/skadntjs2017-wq/ss (branch: main)
Schedule: cron '10 0 * * *' (매일 09:10 KST, API-Football 일일 한도 09:00 KST 리셋 직후)

[무료 API 호출 예산 엄수 — v3.1 대비 추가 호출 0건]
- The Odds API (THE_ODDS_API_KEY):
    핵심 8개 리그 h2h 단독 = 8 credits / 회 (월 약 240 / 500)
- API-Football (API_FOOTBALL_KEY):
    오늘(1) + 내일(1) 일정 + 어제 결과 정산(1) + /predictions 최대 55회 = 58 / 100 일일 한도

[v4 신규 분석 엔진 (추가 API 호출 0건)]
1. Sharp vs Soft Edge (`sharp_edge_pct`, 태그 `[샤프괴리]`):
   Pinnacle(없을 시 Betfair Exchange / Bet365 / 전체 중앙값) no-vig 공정 확률과
   소프트 북메이커 최고 Decimal 배당 간 기대값(+EV%) 계산
2. xG / Underlying-Strength Divergence (`xg_gap`, 태그 `[xG괴리]`):
   API-Football /predictions의 last_5 득실·공수 지표 vs comparison form/poisson 괴리 측정
3. Schedule / Cup / Motivation Asymmetry (태그 `[컵/로테이션주의]`):
   league.name / league.round 기반 컵·토너먼트·슈퍼컵·친선경기 감지 및 리스크 가중
4. Alternative Market Hint (`altMarketHint`):
   앱 호환성을 위해 경기당 단일 추천 픽(양방금지)만 유지하고,
   대체 시장 힌트(O/U 2.5 또는 DNB 등)를 note 및 altMarketHint에 함께 표시

[안전 가드]
- `matches`를 먼저 선언·할당한 뒤 `if not matches:` 검사로 빈 피드 덮어쓰기 원천 차단
- API-Football 한도 초과/빈 응답 시 기존 data/matches.json을 그대로 보존하고 exit code 0 종료
"""

from __future__ import annotations

import json
import os
import re
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# 기본 설정 및 앱 호환 상수 (변경 금지)
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MATCHES_PATH = DATA_DIR / "matches.json"
SCORECARD_PATH = DATA_DIR / "scorecard.json"

KST = timezone(timedelta(hours=9))
WINDOW_HOURS = 24
MAX_TOTAL_MATCHES = 120
MIN_PICK_ODDS = 1.15
MAX_PREDICTIONS_CALLS = 55

# 분석 임계치
SHARP_EDGE_THRESHOLD_PCT = 2.5
XG_GAP_THRESHOLD = 10.0
HIGH_DRAW_PROB_PCT = 28.0
VALUE_ODDS_MIN = 1.80

# The Odds API 핵심 8개 리그 (회당 8 credits 고정)
ODDS_API_LEAGUES: list[tuple[str, str]] = [
    ("soccer_epl", "EPL"),
    ("soccer_spain_la_liga", "라리가"),
    ("soccer_italy_serie_a", "세리에A"),
    ("soccer_germany_bundesliga", "분데스리가"),
    ("soccer_france_ligue_one", "리그1"),
    ("soccer_portugal_primeira_liga", "포르투갈"),
    ("soccer_netherlands_eredivisie", "네덜란드"),
    ("soccer_turkey_super_league", "튀르키예"),
]

# API-Football 주요 리그 ID 매핑
API_FOOTBALL_LEAGUES: dict[int, str] = {
    39: "EPL",
    40: "EFL 챔피언십",
    45: "FA컵",
    48: "카라바오컵",
    140: "라리가",
    141: "라리가2",
    143: "코파 델 레이",
    135: "세리에A",
    136: "세리에B",
    137: "코파 이탈리아",
    78: "분데스리가",
    79: "분데스리가2",
    81: "DFB 포칼",
    61: "리그1",
    62: "리그2",
    66: "쿠프 드 프랑스",
    94: "포르투갈",
    203: "튀르키예",
    88: "네덜란드",
    144: "벨기에",
    179: "스코틀랜드",
    197: "그리스",
    2: "UCL",
    3: "UEL",
    848: "UECL",
    307: "사우디",
    292: "K리그1",
}

SHARP_BOOK_PRIORITY = ("pinnacle", "betfair_ex_eu", "bet365", "onexbet", "unibet_eu")

CUP_KEYWORDS = (
    "cup", "copa", "coupe", "pokal", "coppa", "taça", "taca", "beker",
    "super cup", "supercup", "shield", "trophy", "knockout", "play-off",
    "playoff", "round of", "quarter-final", "semi-final", "final",
    "friendly", "friendlies", "컵", "슈퍼컵", "토너먼트", "친선",
)

STOP_WORDS = {
    "fc", "cf", "sc", "ac", "afc", "rc", "cd", "ud", "as", "ss", "ssc",
    "vfb", "vfl", "tsg", "rb", "sv", "bv", "fk", "sk", "bc", "de", "la",
    "club", "clube", "sporting", "real", "atletico", "atlético", "united",
    "city", "town", "rovers", "wanderers", "hotspur", "albion",
}


# ---------------------------------------------------------------------------
# 공통 유틸리티
# ---------------------------------------------------------------------------
def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> Any:
    req = urllib.request.Request(
        url,
        headers=headers or {"User-Agent": "SportsPickPro-v4/1.0", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def normalize_team(name: str) -> str:
    if not name:
        return ""
    s = name.lower()
    s = re.sub(r"[^a-z0-9가-힣\s]", " ", s)
    tokens = [t for t in s.split() if t and t not in STOP_WORDS]
    return " ".join(tokens) if tokens else s.strip()


def team_match_score(a: str, b: str) -> float:
    na, nb = normalize_team(a), normalize_team(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    if na in nb or nb in na:
        return 0.85
    ta, tb = set(na.split()), set(nb.split())
    inter = len(ta & tb)
    if inter == 0:
        return 0.0
    return inter / max(len(ta), len(tb))


def parse_pct(val: Any) -> float:
    if val is None:
        return 0.0
    s = str(val).replace("%", "").strip()
    try:
        return float(s)
    except Exception:
        return 0.0


def parse_float(val: Any, default: float = 0.0) -> float:
    try:
        return float(str(val).strip())
    except Exception:
        return default


def parse_iso_utc(iso_str: str) -> datetime | None:
    if not iso_str:
        return None
    try:
        return datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(timezone.utc)
    except Exception:
        return None


def to_kst_labels(iso_str: str) -> tuple[str, str]:
    dt_utc = parse_iso_utc(iso_str)
    if not dt_utc:
        return "예정 경기", "00:00"
    dt = dt_utc.astimezone(KST)
    if dt.hour < 8:
        period = "새벽"
    elif dt.hour < 12:
        period = "오전"
    elif dt.hour < 18:
        period = "오후"
    else:
        period = "밤"
    return f"{dt.strftime('%Y-%m-%d')} {period}", dt.strftime("%H:%M")


def classify_style(odds: float, label: str) -> str:
    if any(k in label for k in ("오버", "언더", "양팀득점", "BTTS")):
        return "GOALS" if ("오버" in label or "양팀득점" in label) else "BALANCED"
    if odds >= 2.35:
        return "HIGH_VALUE"
    return "BALANCED"


def is_api_football_error(payload: Any) -> str | None:
    """API-Football 200 OK 응답 내부에 숨겨진 한도 초과/인증 에러 감지."""
    if not isinstance(payload, dict):
        return "invalid_json_object"
    errors = payload.get("errors")
    if isinstance(errors, dict) and errors:
        return "; ".join(f"{k}: {v}" for k, v in errors.items())
    if isinstance(errors, list) and errors:
        return "; ".join(str(x) for x in errors)
    return None


# ---------------------------------------------------------------------------
# v4 분석 엔진 1: Sharp vs Soft Edge (`sharp_edge_pct`, `[샤프괴리]`)
# ---------------------------------------------------------------------------
def compute_no_vig_probs(home_odds: float, draw_odds: float, away_odds: float) -> dict[str, float] | None:
    if home_odds <= 1.01 or away_odds <= 1.01:
        return None
    inv_h = 1.0 / home_odds
    inv_a = 1.0 / away_odds
    inv_d = (1.0 / draw_odds) if draw_odds > 1.01 else 0.0
    total = inv_h + inv_d + inv_a
    if total <= 0:
        return None
    return {
        "HOME": inv_h / total,
        "DRAW": inv_d / total if inv_d > 0 else 0.0,
        "AWAY": inv_a / total,
    }


def extract_odds_analysis(event: dict[str, Any]) -> dict[str, Any] | None:
    """The Odds API h2h 이벤트에서 샤프 기준 확률, 소프트 최고 배당, +EV% 계산."""
    home_team = event.get("home_team", "")
    away_team = event.get("away_team", "")
    bookmakers = event.get("bookmakers") or []
    if not home_team or not away_team or not bookmakers:
        return None

    book_quotes: dict[str, dict[str, float]] = {}
    best_soft: dict[str, tuple[float, str]] = {
        "HOME": (0.0, ""),
        "DRAW": (0.0, ""),
        "AWAY": (0.0, ""),
    }

    for bm in bookmakers:
        bkey = str(bm.get("key", "")).lower()
        btitle = str(bm.get("title", bkey))
        h2h_mkt = next((m for m in (bm.get("markets") or []) if m.get("key") == "h2h"), None)
        if not h2h_mkt:
            continue
        q: dict[str, float] = {"HOME": 0.0, "DRAW": 0.0, "AWAY": 0.0}
        for out in h2h_mkt.get("outcomes") or []:
            price = parse_float(out.get("price"), 0.0)
            if price <= 1.01:
                continue
            oname = str(out.get("name", ""))
            if oname == home_team:
                q["HOME"] = price
            elif oname == away_team:
                q["AWAY"] = price
            elif oname.lower() == "draw":
                q["DRAW"] = price

        if q["HOME"] > 1.01 and q["AWAY"] > 1.01:
            book_quotes[bkey] = q
            # 소프트 최고 배당 (Pinnacle 제외한 나머지 북 우선, 없으면 전체 포함)
            if bkey != "pinnacle":
                for side in ("HOME", "DRAW", "AWAY"):
                    if q[side] > best_soft[side][0]:
                        best_soft[side] = (q[side], btitle)

    if not book_quotes:
        return None

    # 만약 pinnacle만 존재하면 그것을 best_soft로 사용
    for side in ("HOME", "DRAW", "AWAY"):
        if best_soft[side][0] <= 1.01:
            for bkey, q in book_quotes.items():
                if q[side] > best_soft[side][0]:
                    best_soft[side] = (q[side], bkey)

    # 샤프 기준 북 선택: pinnacle > betfair_ex_eu > bet365 > ... > 중앙값
    sharp_source = "market-median"
    sharp_probs: dict[str, float] | None = None
    for prio in SHARP_BOOK_PRIORITY:
        if prio in book_quotes:
            q = book_quotes[prio]
            p = compute_no_vig_probs(q["HOME"], q["DRAW"], q["AWAY"])
            if p:
                sharp_probs = p
                sharp_source = prio
                break

    if sharp_probs is None:
        med_h = statistics.median([q["HOME"] for q in book_quotes.values()])
        med_a = statistics.median([q["AWAY"] for q in book_quotes.values()])
        draws = [q["DRAW"] for q in book_quotes.values() if q["DRAW"] > 1.01]
        med_d = statistics.median(draws) if draws else 0.0
        sharp_probs = compute_no_vig_probs(med_h, med_d, med_a)

    if sharp_probs is None:
        return None

    edges: dict[str, float] = {}
    for side in ("HOME", "DRAW", "AWAY"):
        s_odds = best_soft[side][0]
        if s_odds > 1.01 and sharp_probs[side] > 0:
            edges[side] = round((sharp_probs[side] * s_odds - 1.0) * 100.0, 2)
        else:
            edges[side] = -99.0

    best_side = max(edges, key=lambda s: edges[s])
    return {
        "homeTeam": home_team,
        "awayTeam": away_team,
        "commenceTime": event.get("commence_time", ""),
        "sharpSource": sharp_source,
        "sharpProbs": sharp_probs,
        "bestSoft": best_soft,
        "edges": edges,
        "bestEdgeSide": best_side,
        "bestEdgePct": edges[best_side],
        "bookCount": len(book_quotes),
    }


def fetch_odds_api_pool(api_key: str) -> list[dict[str, Any]]:
    """The Odds API 핵심 8개 리그 h2h 단독 수집 (회당 정확히 8 credits)."""
    pool: list[dict[str, Any]] = []
    for sport_key, league_name in ODDS_API_LEAGUES:
        qs = urllib.parse.urlencode({
            "apiKey": api_key,
            "regions": "eu",
            "markets": "h2h",
            "oddsFormat": "decimal",
        })
        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?{qs}"
        try:
            events = http_get_json(url, timeout=12)
        except Exception as e:
            print(f"[OddsAPI] {league_name} 실패(무시하고 진행): {e}", file=sys.stderr)
            continue

        cnt = 0
        for ev in (events if isinstance(events, list) else []):
            parsed = extract_odds_analysis(ev)
            if parsed:
                parsed["league"] = league_name
                parsed["id"] = f"odds-{str(ev.get('id', ''))[:10]}"
                pool.append(parsed)
                cnt += 1
        print(f"[OddsAPI] {league_name}: {cnt}경기")
    return pool


# ---------------------------------------------------------------------------
# v4 분석 엔진 2: xG / Underlying-Strength Divergence (`xg_gap`, `[xG괴리]`)
# ---------------------------------------------------------------------------
def compute_xg_divergence(pred_item: dict[str, Any] | None, picked_side: str) -> tuple[float, str]:
    """
    API-Football /predictions 응답의 last_5 득실/공수 지표와 comparison 지표로
    기초 전력(attack/defense/poisson) 대비 최근 폼의 괴리(xg_gap)를 계산.
    양수(+)는 선택한 팀의 기초 체력이 최근 결과보다 우수(저평가 반등 후보).
    """
    if not pred_item or not isinstance(pred_item, dict):
        return 0.0, ""

    comp = pred_item.get("comparison") or {}
    teams = pred_item.get("teams") or {}

    att_h = parse_pct((comp.get("att") or {}).get("home"))
    att_a = parse_pct((comp.get("att") or {}).get("away"))
    def_h = parse_pct((comp.get("def") or {}).get("home"))
    def_a = parse_pct((comp.get("def") or {}).get("away"))
    form_h = parse_pct((comp.get("form") or {}).get("home"))
    form_a = parse_pct((comp.get("form") or {}).get("away"))
    poi_h = parse_pct((comp.get("poisson_distribution") or {}).get("home"))
    poi_a = parse_pct((comp.get("poisson_distribution") or {}).get("away"))

    # 최근 5경기 득실 마진 보정
    l5_h_for = parse_float((((teams.get("home") or {}).get("last_5") or {}).get("goals") or {}).get("for", {}).get("average"))
    l5_h_ag = parse_float((((teams.get("home") or {}).get("last_5") or {}).get("goals") or {}).get("against", {}).get("average"))
    l5_a_for = parse_float((((teams.get("away") or {}).get("last_5") or {}).get("goals") or {}).get("for", {}).get("average"))
    l5_a_ag = parse_float((((teams.get("away") or {}).get("last_5") or {}).get("goals") or {}).get("against", {}).get("average"))
    gd_bonus = ((l5_h_for - l5_h_ag) - (l5_a_for - l5_a_ag)) * 4.0

    strength_home = (att_h + def_h + poi_h) / 3.0 if (att_h or def_h or poi_h) else 50.0
    strength_away = (att_a + def_a + poi_a) / 3.0 if (att_a or def_a or poi_a) else 50.0
    form_edge_home = form_h - form_a
    strength_edge_home = (strength_home - strength_away) + gd_bonus

    raw_gap_home = strength_edge_home - form_edge_home
    if picked_side == "AWAY":
        xg_gap = round(-raw_gap_home, 1)
    elif picked_side == "DRAW":
        xg_gap = round(-abs(raw_gap_home) * 0.5, 1)
    else:
        xg_gap = round(raw_gap_home, 1)

    if abs(xg_gap) < XG_GAP_THRESHOLD:
        return xg_gap, ""

    if xg_gap >= XG_GAP_THRESHOLD:
        return xg_gap, f"기초 전력(공수·푸아송) 지표가 최근 폼 대비 +{xg_gap:.1f} 우세(저평가 반등 후보)"
    return xg_gap, f"최근 폼이 기초 지표 대비 과열({xg_gap:.1f}) 상태 — 되돌림 주의"


# ---------------------------------------------------------------------------
# v4 분석 엔진 3: Schedule / Cup / Motivation Asymmetry (`[컵/로테이션주의]`)
# ---------------------------------------------------------------------------
def detect_cup_fixture(league_name: str, round_name: str) -> bool:
    hay = f"{league_name} {round_name}".lower()
    return any(kw in hay for kw in CUP_KEYWORDS)


# ---------------------------------------------------------------------------
# v4 분석 엔진 4: Alternative Market Hint (`altMarketHint`)
# ---------------------------------------------------------------------------
def build_alt_market_hint(pred_item: dict[str, Any] | None, sharp_probs: dict[str, float] | None) -> str:
    hints: list[str] = []
    if pred_item and isinstance(pred_item, dict):
        preds = pred_item.get("predictions") or {}
        goals = preds.get("goals") or {}
        g_h = parse_float(goals.get("home"), 0.0)
        g_a = parse_float(goals.get("away"), 0.0)
        # API-Football goals.home는 보통 "-1.5"처럼 음수 문자열로 올 수 있어 절댓값 처리
        exp_total = abs(g_h) + abs(g_a)
        if exp_total >= 2.75:
            hints.append(f"예상 합산 {exp_total:.1f}골 → 오버 2.5 참고")
        elif 0.1 < exp_total <= 2.15:
            hints.append(f"예상 합산 {exp_total:.1f}골 → 언더 2.5 참고")

        draw_pct = parse_pct((preds.get("percent") or {}).get("draw"))
        if draw_pct >= HIGH_DRAW_PROB_PCT:
            hints.append(f"무 확률 {draw_pct:.0f}% → DNB(무승부 제외) 참고")

    if not hints and sharp_probs and sharp_probs.get("DRAW", 0.0) * 100.0 >= HIGH_DRAW_PROB_PCT:
        hints.append(f"샤프 무 확률 {sharp_probs['DRAW']*100:.0f}% → DNB 참고")

    return " / ".join(hints)


# ---------------------------------------------------------------------------
# API-Football 수집 & 어제 결과 정산 (scorecard.json)
# ---------------------------------------------------------------------------
def fetch_api_football_fixtures(api_key: str, yyyymmdd_hyphen: str) -> tuple[list[dict[str, Any]], str | None]:
    url = f"https://v3.football.api-sports.io/fixtures?date={yyyymmdd_hyphen}&timezone=Asia/Seoul"
    try:
        data = http_get_json(url, headers={"x-apisports-key": api_key}, timeout=15)
    except Exception as e:
        return [], str(e)
    err = is_api_football_error(data)
    if err:
        return [], err
    return (data.get("response") or []), None


def fetch_api_football_prediction(api_key: str, fixture_id: int) -> tuple[dict[str, Any] | None, str | None]:
    url = f"https://v3.football.api-sports.io/predictions?fixture={fixture_id}"
    try:
        data = http_get_json(url, headers={"x-apisports-key": api_key}, timeout=12)
    except Exception as e:
        return None, str(e)
    err = is_api_football_error(data)
    if err:
        return None, err
    resp = data.get("response") or []
    return (resp[0] if resp else None), None


def grade_yesterday_scorecard(api_key: str, yesterday_str: str) -> None:
    """어제 fixture 1회 호출로 기존 data/scorecard.json의 대기 항목을 누적 정산."""
    if not SCORECARD_PATH.exists():
        scorecard: dict[str, Any] = {
            "updatedAt": "",
            "buckets": {
                "all": {"total": 0, "hits": 0, "misses": 0, "pending": 0, "staked": 0.0, "returned": 0.0, "hitRate": 0.0, "roiPct": 0.0},
                "value": {"total": 0, "hits": 0, "misses": 0, "pending": 0, "staked": 0.0, "returned": 0.0, "hitRate": 0.0, "roiPct": 0.0},
                "consensus4": {"total": 0, "hits": 0, "misses": 0, "pending": 0, "staked": 0.0, "returned": 0.0, "hitRate": 0.0, "roiPct": 0.0},
            },
            "history": [],
        }
    else:
        try:
            scorecard = json.loads(SCORECARD_PATH.read_text(encoding="utf-8"))
        except Exception:
            print("[Scorecard] 기존 파일 파싱 실패 — 초기화 없이 건너뜁니다.", file=sys.stderr)
            return

    if not api_key:
        return

    history = scorecard.get("history") or []
    pending_af = [h for h in history if h.get("status") == "PENDING" and h.get("fixtureId")]
    if not pending_af:
        return

    fixtures, err = fetch_api_football_fixtures(api_key, yesterday_str)
    if err:
        print(f"[Scorecard] 어제({yesterday_str}) 결과 조회 생략: {err}", file=sys.stderr)
        return

    result_by_fid: dict[int, str] = {}
    for fx in fixtures:
        f_obj = fx.get("fixture") or {}
        st = ((f_obj.get("status") or {}).get("short") or "").upper()
        if st not in ("FT", "AET", "PEN"):
            continue
        fid = f_obj.get("id")
        goals = fx.get("goals") or {}
        gh, ga = goals.get("home"), goals.get("away")
        if fid is not None and gh is not None and ga is not None:
            result_by_fid[int(fid)] = "HOME" if gh > ga else ("AWAY" if ga > gh else "DRAW")

    graded_count = 0
    for h in history:
        if h.get("status") != "PENDING":
            continue
        fid = h.get("fixtureId")
        if fid is None or int(fid) not in result_by_fid:
            continue
        actual = result_by_fid[int(fid)]
        pick_side = h.get("pickSide")
        if pick_side in ("HOME", "DRAW", "AWAY"):
            h["status"] = "HIT" if actual == pick_side else "MISS"
            h["actualResult"] = actual
            graded_count += 1

    if graded_count > 0:
        recompute_scorecard_buckets(scorecard)
        scorecard["updatedAt"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
        SCORECARD_PATH.parent.mkdir(parents=True, exist_ok=True)
        SCORECARD_PATH.write_text(json.dumps(scorecard, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[Scorecard] 어제 결과 {graded_count}건 누적 정산 완료")


def recompute_scorecard_buckets(scorecard: dict[str, Any]) -> None:
    history = scorecard.get("history") or []
    buckets: dict[str, dict[str, Any]] = {}
    for bname in ("all", "value", "consensus4"):
        items = [
            h for h in history
            if bname == "all"
            or (bname == "value" and h.get("isValue"))
            or (bname == "consensus4" and h.get("isConsensus4"))
        ]
        hits = [h for h in items if h.get("status") == "HIT"]
        misses = [h for h in items if h.get("status") == "MISS"]
        pending = [h for h in items if h.get("status") == "PENDING"]
        settled = len(hits) + len(misses)
        staked = float(settled)
        returned = sum(float(h.get("odds", 0.0)) for h in hits)
        buckets[bname] = {
            "total": len(items),
            "hits": len(hits),
            "misses": len(misses),
            "pending": len(pending),
            "staked": round(staked, 2),
            "returned": round(returned, 2),
            "hitRate": round((len(hits) * 100.0 / settled), 1) if settled > 0 else 0.0,
            "roiPct": round(((returned - staked) * 100.0 / staked), 1) if staked > 0 else 0.0,
        }
    scorecard["buckets"] = buckets


def append_scorecard_entries(matches: list[dict[str, Any]]) -> None:
    if SCORECARD_PATH.exists():
        try:
            scorecard = json.loads(SCORECARD_PATH.read_text(encoding="utf-8"))
        except Exception:
            scorecard = {"updatedAt": "", "buckets": {}, "history": []}
    else:
        scorecard = {"updatedAt": "", "buckets": {}, "history": []}

    history: list[dict[str, Any]] = scorecard.get("history") or []
    existing_ids = {h.get("matchId") for h in history}
    added = 0
    for m in matches:
        mid = m.get("id")
        if mid in existing_ids:
            continue
        picks = m.get("picks") or []
        if not picks:
            continue
        p0 = picks[0]
        history.append({
            "matchId": mid,
            "fixtureId": m.get("fixtureId"),
            "date": m.get("dateLabel", ""),
            "league": m.get("league", ""),
            "matchTitle": f"{m.get('homeTeam', '')} vs {m.get('awayTeam', '')}",
            "pickLabel": p0.get("label", ""),
            "pickSide": m.get("pickSide", "HOME"),
            "odds": float(p0.get("odds", 0.0)),
            "isValue": bool(m.get("isValue", False)),
            "isConsensus4": bool(m.get("isConsensus4", False)),
            "status": "PENDING",
        })
        existing_ids.add(mid)
        added += 1

    if added > 0:
        # 최대 500건 유지
        scorecard["history"] = history[-500:]
        recompute_scorecard_buckets(scorecard)
        scorecard["updatedAt"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
        SCORECARD_PATH.parent.mkdir(parents=True, exist_ok=True)
        SCORECARD_PATH.write_text(json.dumps(scorecard, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[Scorecard] 신규 예측 {added}건 기록")


# ---------------------------------------------------------------------------
# 매치 병합 & 최종 추천 픽 1개 생성 (양방금지)
# ---------------------------------------------------------------------------
def find_matching_odds(
    home_team: str,
    away_team: str,
    odds_pool: list[dict[str, Any]],
) -> dict[str, Any] | None:
    best_item = None
    best_score = 0.0
    for item in odds_pool:
        sh = team_match_score(home_team, item["homeTeam"])
        sa = team_match_score(away_team, item["awayTeam"])
        score = (sh + sa) / 2.0
        if sh >= 0.5 and sa >= 0.5 and score > best_score:
            best_score = score
            best_item = item
    return best_item if best_score >= 0.6 else None


def build_match_record(
    match_id: str,
    league: str,
    date_label: str,
    kickoff: str,
    home_team: str,
    away_team: str,
    round_name: str,
    fixture_id: int | None,
    odds_info: dict[str, Any] | None,
    pred_item: dict[str, Any] | None,
) -> dict[str, Any] | None:
    tags: list[str] = []
    notes: list[str] = []
    risks: list[str] = []

    is_cup = detect_cup_fixture(league, round_name)
    if is_cup:
        tags.append("[컵/로테이션주의]")
        risks.append("컵·토너먼트 일정 — 로테이션/이변 리스크")

    # 후보 측면(HOME / DRAW / AWAY) 확률 및 배당 결정
    sharp_probs = odds_info["sharpProbs"] if odds_info else None
    best_soft = odds_info["bestSoft"] if odds_info else None
    edges = odds_info["edges"] if odds_info else None

    pred_probs = None
    if pred_item:
        pct = (pred_item.get("predictions") or {}).get("percent") or {}
        ph = parse_pct(pct.get("home")) / 100.0
        pd = parse_pct(pct.get("draw")) / 100.0
        pa = parse_pct(pct.get("away")) / 100.0
        if ph + pd + pa > 0.1:
            pred_probs = {"HOME": ph, "DRAW": pd, "AWAY": pa}

    # 단일 최적 픽 선택 (샤프 +EV 우선, 없으면 종합 확률 최고 측면)
    pick_side = "HOME"
    sharp_edge_pct = 0.0
    is_value = False

    if odds_info and edges:
        ev_side = odds_info["bestEdgeSide"]
        ev_pct = float(odds_info["bestEdgePct"])
        sharp_edge_pct = ev_pct
        if ev_pct >= SHARP_EDGE_THRESHOLD_PCT and best_soft[ev_side][0] >= MIN_PICK_ODDS:
            pick_side = ev_side
            is_value = True
            tags.append("[샤프괴리]")
            notes.append(f"{odds_info['sharpSource']} 공정 확률 대비 소프트 +{ev_pct:.1f}% EV({best_soft[ev_side][1]})")
        else:
            # 확률 우세 측면 중 MIN_PICK_ODDS 이상
            candidates = sorted(
                ("HOME", "AWAY", "DRAW"),
                key=lambda s: sharp_probs[s] if sharp_probs else 0.0,
                reverse=True,
            )
            pick_side = next((s for s in candidates if best_soft[s][0] >= MIN_PICK_ODDS), candidates[0])
    elif pred_probs:
        pick_side = max(("HOME", "AWAY", "DRAW"), key=lambda s: pred_probs[s])

    # 배당 확정 (최소 배당 필터 MIN_PICK_ODDS 적용)
    if best_soft and best_soft[pick_side][0] >= MIN_PICK_ODDS:
        odds_val = round(best_soft[pick_side][0], 2)
    elif pred_probs and pred_probs[pick_side] > 0.05:
        odds_val = round(max(MIN_PICK_ODDS, min(6.50, 0.94 / pred_probs[pick_side])), 2)
    else:
        return None

    if odds_val < MIN_PICK_ODDS:
        return None

    # xG / 기초 전력 괴리 엔진
    xg_gap, xg_note = compute_xg_divergence(pred_item, pick_side)
    if abs(xg_gap) >= XG_GAP_THRESHOLD and xg_note:
        tags.append("[xG괴리]")
        notes.append(xg_note)

    # 4개 신호 합의(Consensus4) 판정: 샤프 확률 우세 + 예측 확률 우세 + 비(非)컵경기 + 양의 xG/EV
    sharp_ok = bool(sharp_probs and sharp_probs[pick_side] >= 0.45)
    pred_ok = bool(pred_probs and pred_probs[pick_side] >= 0.45)
    value_ok = sharp_edge_pct >= 0.0 or odds_val >= VALUE_ODDS_MIN
    is_consensus4 = sharp_ok and pred_ok and (not is_cup) and value_ok and xg_gap >= -5.0

    # 대체 시장 힌트 (앱 UI에서 바로 보이도록 note에도 병기, 단일 픽 구조 유지)
    alt_hint = build_alt_market_hint(pred_item, sharp_probs)
    if alt_hint:
        notes.append(f"대체힌트: {alt_hint}")

    if not notes:
        if pred_probs:
            notes.append(f"예측 확률 {pred_probs[pick_side]*100:.0f}% 기반 단일 추천")
        elif sharp_probs:
            notes.append(f"샤프({odds_info['sharpSource']}) 공정 확률 {sharp_probs[pick_side]*100:.0f}% 기준")

    if not risks:
        risks.append("라인업 확정·경기 전 배당 변동 확인 권장")

    pick_label = f"{home_team} 승" if pick_side == "HOME" else (f"{away_team} 승" if pick_side == "AWAY" else "무")
    tag_prefix = (" ".join(tags) + " ") if tags else ""
    summary = f"{tag_prefix}{league} · 추천: {pick_label} ({odds_val:.2f})"
    if is_cup:
        summary += " · 컵 로테이션 주의"

    return {
        "id": match_id,
        "fixtureId": fixture_id,
        "league": league,
        "dateLabel": date_label,
        "kickoff": kickoff,
        "homeTeam": home_team,
        "awayTeam": away_team,
        "summary": summary,
        "pickSide": pick_side,
        "sharp_edge_pct": round(sharp_edge_pct, 2),
        "xg_gap": round(xg_gap, 1),
        "tags": tags,
        "altMarketHint": alt_hint,
        "isValue": is_value,
        "isConsensus4": is_consensus4,
        "picks": [
            {
                "id": f"p-{match_id}",
                "label": pick_label,
                "odds": odds_val,
                "style": classify_style(odds_val, pick_label),
                "note": " | ".join(notes),
                "risk": " | ".join(risks),
            }
        ],
    }


def collect_v4_matches(odds_key: str, af_key: str) -> tuple[list[dict[str, Any]], str]:
    now_utc = datetime.now(timezone.utc)
    now_kst = now_utc.astimezone(KST)
    window_end = now_utc + timedelta(hours=WINDOW_HOURS)

    today_str = now_kst.strftime("%Y-%m-%d")
    tomorrow_str = (now_kst + timedelta(days=1)).strftime("%Y-%m-%d")
    yesterday_str = (now_kst - timedelta(days=1)).strftime("%Y-%m-%d")

    # 1) 어제 결과 정산 (API-Football 1회)
    grade_yesterday_scorecard(af_key, yesterday_str)

    # 2) The Odds API 핵심 8개 리그 h2h 수집 (8 credits)
    odds_pool: list[dict[str, Any]] = fetch_odds_api_pool(odds_key) if odds_key else []
    matched_odds_ids: set[str] = set()

    # 3) API-Football 오늘/내일 일정 수집 (2회)
    af_fixtures: list[dict[str, Any]] = []
    if af_key:
        for dstr in (today_str, tomorrow_str):
            fx_list, err = fetch_api_football_fixtures(af_key, dstr)
            if err:
                print(f"[API-Football] {dstr} 경고(한도/오류): {err}", file=sys.stderr)
                continue
            print(f"[API-Football] {dstr}: {len(fx_list)}건 수신")
            af_fixtures.extend(fx_list)

    # 24시간 윈도우 + 주요 리그 필터링
    filtered_fx: list[dict[str, Any]] = []
    seen_fids: set[int] = set()
    for fx in af_fixtures:
        lg_info = fx.get("league") or {}
        lid = lg_info.get("id")
        if lid not in API_FOOTBALL_LEAGUES:
            continue
        f_obj = fx.get("fixture") or {}
        fid = f_obj.get("id")
        if fid is None or int(fid) in seen_fids:
            continue
        st = ((f_obj.get("status") or {}).get("short") or "").upper()
        if st in ("FT", "AET", "PEN", "CANC", "PST", "ABD"):
            continue
        dt_utc = parse_iso_utc(f_obj.get("date", ""))
        if dt_utc and not (now_utc - timedelta(hours=1) <= dt_utc <= window_end):
            continue
        seen_fids.add(int(fid))
        filtered_fx.append(fx)

    # 4) /predictions 최대 55회 호출 (API-Football 예산 58/100 엄수)
    matches: list[dict[str, Any]] = []
    pred_calls = 0

    for fx in filtered_fx[:MAX_TOTAL_MATCHES]:
        f_obj = fx.get("fixture") or {}
        fid = int(f_obj["id"])
        lg_info = fx.get("league") or {}
        lid = lg_info.get("id")
        league_name = API_FOOTBALL_LEAGUES.get(lid, str(lg_info.get("name", "기타")))
        round_name = str(lg_info.get("round", ""))
        teams = fx.get("teams") or {}
        home_team = str((teams.get("home") or {}).get("name", "Home"))
        away_team = str((teams.get("away") or {}).get("name", "Away"))
        date_label, kickoff = to_kst_labels(f_obj.get("date", ""))

        odds_info = find_matching_odds(home_team, away_team, odds_pool)
        if odds_info:
            matched_odds_ids.add(odds_info["id"])

        pred_item = None
        if af_key and pred_calls < MAX_PREDICTIONS_CALLS:
            pred_item, p_err = fetch_api_football_prediction(af_key, fid)
            pred_calls += 1
            if p_err:
                print(f"[API-Football] predictions({fid}) 중단: {p_err}", file=sys.stderr)
                pred_calls = MAX_PREDICTIONS_CALLS  # 한도 초과 시 추가 호출 즉시 중단

        rec = build_match_record(
            match_id=f"af-{fid}",
            league=league_name,
            date_label=date_label,
            kickoff=kickoff,
            home_team=home_team,
            away_team=away_team,
            round_name=round_name,
            fixture_id=fid,
            odds_info=odds_info,
            pred_item=pred_item,
        )
        if rec:
            matches.append(rec)

    # Odds API에는 있지만 API-Football 목록에 없었던 잔여 경기 보충
    for o_item in odds_pool:
        if len(matches) >= MAX_TOTAL_MATCHES:
            break
        if o_item["id"] in matched_odds_ids:
            continue
        dt_utc = parse_iso_utc(o_item.get("commenceTime", ""))
        if dt_utc and not (now_utc - timedelta(hours=1) <= dt_utc <= window_end):
            continue
        date_label, kickoff = to_kst_labels(o_item.get("commenceTime", ""))
        rec = build_match_record(
            match_id=o_item["id"],
            league=o_item["league"],
            date_label=date_label,
            kickoff=kickoff,
            home_team=o_item["homeTeam"],
            away_team=o_item["awayTeam"],
            round_name="",
            fixture_id=None,
            odds_info=o_item,
            pred_item=None,
        )
        if rec:
            matches.append(rec)

    matches = matches[:MAX_TOTAL_MATCHES]
    source_parts = []
    if odds_pool:
        source_parts.append("odds-api")
    if af_fixtures:
        source_parts.append("api-football")
    source = "+".join(source_parts) if source_parts else "none"
    print(f"[Summary] predictions 호출 {pred_calls}/{MAX_PREDICTIONS_CALLS}회, 최종 생성 {len(matches)}경기")
    return matches, source


def main() -> int:
    odds_key = os.environ.get("THE_ODDS_API_KEY", "").strip()
    af_key = os.environ.get("API_FOOTBALL_KEY", "").strip()

    # [안전 가드] 반드시 matches 변수를 먼저 할당한 뒤 empty 체크 수행
    matches: list[dict[str, Any]] = []
    source = "none"

    try:
        matches, source = collect_v4_matches(odds_key, af_key)
    except Exception as e:
        print(f"[ERROR] 수집 중 예외 발생: {e}", file=sys.stderr)
        matches = []

    if not matches:
        print(
            "[WARN] 수집된 경기가 0건입니다(API 한도 초과/네트워크 오류/비시즌 등). "
            "기존 data/matches.json을 그대로 보존하고 정상 종료(exit 0)합니다."
        )
        return 0

    payload = {
        "updatedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
        "source": f"v4:{source}",
        "windowHours": WINDOW_HOURS,
        "matchCount": len(matches),
        "matches": matches,
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MATCHES_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    append_scorecard_entries(matches)
    print(f"[OK] {MATCHES_PATH} 갱신 완료 ({len(matches)}경기, source={payload['source']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
