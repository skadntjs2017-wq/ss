#!/usr/bin/env python3
"""
SportsPickPro 무료 서버 경기/배당 자동 수집·분석 스크립트 (v5.7)

핵심 변경 (v5.7 vs v5.6):
  - 라이브맨 실제 배당 iframe 엔드포인트(https://liveman.co.kr/odds/krodsoan/odso-6.php)를
    1순위로 직접 조회 (odd_live.php / liveman.net 백업).
  - odso-6.php 내부 <script>/AJAX/.php/.json/.xml 힌트 자동 탐색 + 파싱 0건 시
    [LiveMan-RowSample] 1줄 샘플 진단 로그 출력.

이전 변경 (v5.6 vs v5.5):
  - LiveMan HTTP 200 응답에서 날짜/행 0건 파싱 문제 진단 및 보강:
    1) gzip/deflate 자동 해제 + HTML meta charset 기반 EUC-KR/CP949/UTF-8 안전 디코딩
    2) 날짜 헤더 길이 제한 제거 및 <iframe src> / AJAX / fetch / $.get 엔드포인트 자동 탐색
    3) liveman.net 미러 자동 시도 + 0건 파싱 시 1줄 [LiveMan-Debug] 진단 로그 출력

이전 변경 (v5.5 vs v5.4):
0. Priority 2 — 라이브맨(liveman.co.kr/livesports/odd_live.php) 실시간 평균 1X2 배당 연동:
   - Python 표준 라이브러리(html.parser + regex)만으로 정적 HTML을 파싱하여
     LiveScore의 1.90 고정 기본값 대신 실제 전세계 평균 1X2 배당을 제공합니다.
   - OddsAPI 핵심 경기를 최우선으로 유지하고 팀명 매칭으로 중복을 제외합니다.
   - 해외 IP(GitHub Actions)에서 403/타임아웃/0건 발생 시 즉시
     LiveScore → TheSportsDB → ESPN 체인으로 자동 폴백합니다.

1. API-Football 의존 제거 (선택 사항으로 전환):
   - GitHub Actions 공용 IP에서 계정 자동 정지(suspended) 시 3회 연속 실패 호출을
     낭비하지 않고 첫 오류 감지 즉시 스킵합니다.
2. The Odds API 핵심 8개 리그 유지 (8 credits/회, 월 ~240/500):
   - 실배당 + [샤프괴리] (sharp_edge_pct) 엔진을 최우선으로 유지합니다.
3. 무키(No-Key) 전 세계 공개 일정 3단 체인 폴백/병합:
   - 1순위: LiveScore 공개 API (prod-public-api.livescore.com, 브라우저 헤더)
   - 2순위: TheSportsDB 무료 v1 API (www.thesportsdb.com/api/v1/json/3/eventsday.php)
   - 3순위: ESPN all/scoreboard (강화된 Chrome 헤더 적용)
   - OddsAPI 핵심 경기를 우선 유지하고 팀명 매칭(teams_match)으로 중복을 제외한
     전 세계 경기를 뒤에 병합 (MAX_TOTAL_MATCHES = 150, WINDOW_HOURS = 24).
4. 정직한 배당 표기 & 카테고리 태깅:
   - [컵/로테이션주의], [유스], [여자], [리저브] 자동 태깅
   - 실배당 없는 일정은 "LiveScore 공개 일정(실배당 확인 필요)" /
     "TheSportsDB 공개 일정(실배당 확인 필요)" / "ESPN 공개 일정(실배당 확인 필요)" 명시
   - 경기당 단일 추천 픽 엄수 (양방금지)
5. 빈 피드 덮어쓰기 방지 가드 & scorecard.json 누적 정산 유지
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
import gzip
import hashlib
import zlib
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "matches.json"
SCORECARD_PATH = ROOT / "data" / "scorecard.json"

KST = timezone(timedelta(hours=9))
UTC = timezone.utc

# 핵심 수집 파라미터 (v5.7)
WINDOW_HOURS = 24
MAX_TOTAL_MATCHES = 150
MIN_PICK_ODDS = 1.50
MAX_PREDICTIONS_CALLS = 55
MAX_ODDS_API_CREDITS_PER_RUN = 16
MIN_ODDS_API_REMAINING_CREDITS = 20

# 브라우저 호환 기본 헤더 (클라우드/데이터센터 IP 403 완화용)
CHROME_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
}

LIVESCORE_HEADERS: dict[str, str] = {
    **CHROME_HEADERS,
    "Origin": "https://www.livescore.com",
    "Referer": "https://www.livescore.com/",
}

ESPN_HEADERS: dict[str, str] = {
    **CHROME_HEADERS,
    "Origin": "https://www.espn.com",
    "Referer": "https://www.espn.com/soccer/scoreboard",
}

LIVEMAN_IFRAME_URL = "https://liveman.co.kr/odds/krodsoan/odso-6.php"
LIVEMAN_IFRAME_MIRROR_URL = "https://liveman.net/odds/krodsoan/odso-6.php"
LIVEMAN_ODD_URL = "https://liveman.co.kr/livesports/odd_live.php"
LIVEMAN_MIRROR_URL = "https://liveman.net/livesports/odd_live.php"
LIVEMAN_HEADERS: dict[str, str] = {
    **CHROME_HEADERS,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://liveman.co.kr/",
}

# The Odds API 우선순위 축구 리그 풀 (무료 /v4/sports 조회 후 active=True 리그만 동적 호출)
PRIORITY_ODDS_LEAGUES: list[tuple[str, str]] = [
    # Priority 1: 핵심 빅리그 & UEFA 대항전
    ("soccer_epl", "EPL"),
    ("soccer_spain_la_liga", "라리가"),
    ("soccer_italy_serie_a", "세리에A"),
    ("soccer_germany_bundesliga", "분데스리가"),
    ("soccer_france_ligue_one", "리그1"),
    ("soccer_portugal_primeira_liga", "포르투갈"),
    ("soccer_netherlands_eredivisie", "네덜란드"),
    ("soccer_turkey_super_league", "튀르키예"),
    ("soccer_uefa_champs_league", "UCL"),
    ("soccer_uefa_europa_league", "UEL"),
    ("soccer_uefa_europa_conference_league", "UECL"),
    # Priority 2: 주요 2부 · 상시 활성 · 컵대회
    ("soccer_efl_champ", "EFL 챔피언십"),
    ("soccer_england_league1", "잉글랜드 리그1"),
    ("soccer_england_league2", "잉글랜드 리그2"),
    ("soccer_belgium_first_div", "벨기에"),
    ("soccer_spl", "스코틀랜드"),
    ("soccer_greece_super_league", "그리스"),
    ("soccer_australia_aleague", "호주 A리그"),
    ("soccer_saudi_arabia_pro_league", "사우디"),
    ("soccer_spain_segunda_division", "라리가2"),
    ("soccer_germany_bundesliga2", "분데스리가2"),
    ("soccer_italy_serie_b", "세리에B"),
    ("soccer_france_ligue_two", "리그2"),
    ("soccer_austria_bundesliga", "오스트리아"),
    ("soccer_switzerland_superleague", "스위스"),
    ("soccer_denmark_superliga", "덴마크"),
    ("soccer_norway_eliteserien", "노르웨이"),
    ("soccer_sweden_allsvenskan", "스웨덴"),
    ("soccer_poland_ekstraklasa", "폴란드"),
    ("soccer_korea_kleague1", "K리그1"),
    ("soccer_japan_j_league", "J리그"),
    ("soccer_brazil_campeonato", "브라질"),
    ("soccer_argentina_primera_division", "아르헨티나"),
    ("soccer_mexico_ligamx", "멕시코"),
    ("soccer_usa_mls", "MLS"),
    ("soccer_fa_cup", "FA컵"),
    ("soccer_england_efl_cup", "카라바오컵"),
]
ODDS_API_LEAGUES = PRIORITY_ODDS_LEAGUES

CORE_AF_LEAGUE_IDS: dict[int, str] = {
    39: "EPL",
    140: "라리가",
    135: "세리에A",
    78: "분데스리가",
    61: "리그1",
    94: "포르투갈",
    88: "네덜란드",
    203: "튀르키예",
}

SHARP_BOOKMAKER_PRIORITY = ("pinnacle", "betfair_ex_eu", "betfair", "bet365")

EXCLUDED_STATUS_SHORT = {
    "FT", "AET", "PEN", "AP", "CANC", "CAN", "CANC.", "PST", "POSTP.",
    "ABD", "ABAND.", "AWD", "WO", "SUSP", "INT",
}
FINISHED_STATUS_SHORT = {"FT", "AET", "PEN"}

# 카테고리 감지 키워드
CUP_KEYWORDS = (
    "cup", "copa", "coupe", "pokal", "coppa", "taça", "taca", "beker",
    "super cup", "supercup", "shield", "trophy", "knockout", "playoff",
    "play-off", "semi-final", "quarter-final", "final", "round of",
    "friendly", "friendlies", "club friendly", "international friendly",
)
YOUTH_KEYWORDS = (
    "u17", "u18", "u19", "u20", "u21", "u22", "u23",
    "u-17", "u-18", "u-19", "u-20", "u-21", "u-22", "u-23",
    "sub-17", "sub-18", "sub-19", "sub-20", "sub-21", "sub-23",
    "youth", "academy", "junior", "primavera", "juvenil", "espoirs",
    "ythl", "lru19", "lru23", "lcu21", "u21d2",
)
WOMEN_KEYWORDS = (
    "women", "woman", "femenino", "femenina", "feminino", "feminina",
    "féminine", "feminin", "frauen", "femminile", "ladies", "w-league",
    "nwsl", "wsl", "vrouwen", "kadin", "damer", "kvinner", " (w)",
    "wd1", "wpl", "wcl", "wal",
)
RESERVE_KEYWORDS = (
    "reserve", "reserves", "b team", "2nd team", "development",
    "premier league 2", "pl2", "jong ", "castilla", " (r)",
)

TEAM_STOPWORDS = {
    "fc", "cf", "sc", "ac", "afc", "sk", "fk", "bk", "ik", "sv", "vv",
    "as", "us", "ss", "cd", "sd", "ud", "ca", "rc", "rcd", "cp", "gd",
    "club", "de", "la", "el", "the", "calcio", "united", "utd", "city",
    "sporting", "athletic", "atletico", "atlético", "real", "saint",
}


# ---------------------------------------------------------------------------
# HTTP / 날짜 / 유틸
# ---------------------------------------------------------------------------

def http_get_json_with_headers(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 15,
) -> tuple[Any, dict[str, str]]:
    req = urllib.request.Request(url, headers=headers or CHROME_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        resp_headers = {k.lower(): v for k, v in resp.headers.items()}
        payload = json.loads(resp.read().decode("utf-8"))
        return payload, resp_headers


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> Any:
    payload, _ = http_get_json_with_headers(url, headers=headers, timeout=timeout)
    return payload


def _detect_html_charset(raw: bytes, content_type: str) -> list[str]:
    candidates: list[str] = []
    ct = (content_type or "").lower()
    m_ct = re.search(r"charset\s*=\s*['\"]?([a-z0-9_\-]+)", ct)
    if m_ct:
        candidates.append(m_ct.group(1))
    head_ascii = raw[:2048].decode("ascii", errors="ignore").lower()
    m_meta = re.search(r"charset\s*=\s*['\"]?([a-z0-9_\-]+)", head_ascii)
    if m_meta:
        candidates.append(m_meta.group(1))
    ordered: list[str] = []
    for c in candidates + ["utf-8", "cp949", "euc-kr"]:
        norm = "cp949" if c in ("euc-kr", "ks_c_5601", "x-windows-949") else c
        if norm not in ordered:
            ordered.append(norm)
    return ordered


def http_get_text_detailed(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 15,
) -> tuple[str, int, str, str]:
    """(text, status_code, encoding_used, final_url) 반환."""
    req = urllib.request.Request(url, headers=headers or CHROME_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        status = int(getattr(resp, "status", 200))
        final_url = str(resp.geturl() or url)
        content_type = (resp.headers.get("Content-Type") or "").lower()
        content_enc = (resp.headers.get("Content-Encoding") or "").lower()

    if "gzip" in content_enc or raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass
    elif "deflate" in content_enc:
        try:
            raw = zlib.decompress(raw)
        except Exception:
            try:
                raw = zlib.decompress(raw, -zlib.MAX_WBITS)
            except Exception:
                pass

    for enc in _detect_html_charset(raw, content_type):
        try:
            return raw.decode(enc), status, enc, final_url
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", errors="replace"), status, "utf-8-replace", final_url


def http_get_text(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> str:
    text, _, _, _ = http_get_text_detailed(url, headers=headers, timeout=timeout)
    return text


def parse_iso_utc(iso_str: str) -> datetime | None:
    if not iso_str:
        return None
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except Exception:
        return None


def parse_livescore_esd_utc(esd_val: Any) -> datetime | None:
    """LiveScore Esd (YYYYMMDDHHMMSS, tz=+9 KST 기준) -> UTC datetime."""
    if esd_val is None:
        return None
    s = str(esd_val).strip()
    if len(s) != 14 or not s.isdigit():
        return None
    try:
        dt_kst = datetime.strptime(s, "%Y%m%d%H%M%S").replace(tzinfo=KST)
        return dt_kst.astimezone(UTC)
    except Exception:
        return None


def to_kst_labels(dt_utc: datetime | None) -> tuple[str, str, str]:
    if dt_utc is None:
        return "예정 경기", "00:00", "unknown"
    dt_kst = dt_utc.astimezone(KST)
    h = dt_kst.hour
    period = "새벽" if h < 8 else ("오전" if h < 12 else ("오후" if h < 18 else "밤"))
    return f"{dt_kst.strftime('%Y-%m-%d')} {period}", dt_kst.strftime("%H:%M"), dt_kst.strftime("%Y-%m-%d")


def safe_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    try:
        s = str(val).strip().replace("%", "")
        if not s:
            return default
        return float(s)
    except Exception:
        return default


def american_to_decimal(val: Any) -> float | None:
    if val is None:
        return None
    try:
        s = str(val).strip().upper()
        if not s or s in ("EVEN", "EV"):
            return 2.00 if s in ("EVEN", "EV") else None
        num = float(s)
    except Exception:
        return None
    if num == 0:
        return None
    if num > 0:
        return round(1.0 + (num / 100.0), 2)
    return round(1.0 + (100.0 / abs(num)), 2)


def normalize_team_name(name: str) -> str:
    s = (name or "").lower().strip()
    s = re.sub(r"[^a-z0-9가-힣\s]", " ", s)
    tokens = [t for t in s.split() if t and t not in TEAM_STOPWORDS]
    if not tokens:
        tokens = [t for t in s.split() if t]
    return " ".join(tokens)


def teams_match(a_home: str, a_away: str, b_home: str, b_away: str) -> bool:
    nh1, na1 = normalize_team_name(a_home), normalize_team_name(a_away)
    nh2, na2 = normalize_team_name(b_home), normalize_team_name(b_away)
    if not (nh1 and na1 and nh2 and na2):
        return False

    def sim(x: str, y: str) -> bool:
        if x == y or x in y or y in x:
            return True
        sx, sy = set(x.split()), set(y.split())
        if sx and sy and (sx & sy):
            return len(sx & sy) / min(len(sx), len(sy)) >= 0.5
        return False

    return sim(nh1, nh2) and sim(na1, na2)


def detect_category_tags(league_name: str, league_round: str = "", home: str = "", away: str = "") -> list[str]:
    text = f"{league_name} {league_round}".lower()
    team_text = f"{home} {away}".lower()
    combined = f"{text} {team_text}"

    tags: list[str] = []
    if any(k in text for k in CUP_KEYWORDS):
        tags.append("[컵/로테이션주의]")
    if any(k in combined for k in YOUTH_KEYWORDS) or re.search(r"\b(u[- ]?(1[5-9]|2[0-3])|yl)\b", combined):
        tags.append("[유스]")
    if any(k in text for k in WOMEN_KEYWORDS) or re.search(r"\b(w|women)\b", home.lower()) or home.lower().endswith(" w") or away.lower().endswith(" w"):
        tags.append("[여자]")
    if any(k in combined for k in RESERVE_KEYWORDS) or re.search(r"\b(ii|iii|b)\s*$", home.lower().strip()) or re.search(r"\b(ii|iii|b)\s*$", away.lower().strip()):
        tags.append("[리저브]")
    return tags


def classify_style(odds: float, label: str) -> str:
    if any(k in label for k in ("오버", "언더", "양팀득점", "BTTS")):
        return "GOALS" if ("오버" in label or "양팀득점" in label) else "BALANCED"
    if odds >= 2.35:
        return "HIGH_VALUE"
    return "BALANCED"


def has_af_errors(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return "비정상 응답 형식"
    errs = payload.get("errors")
    if isinstance(errs, dict) and errs:
        return "; ".join(f"{k}: {v}" for k, v in errs.items())
    if isinstance(errs, list) and errs:
        return "; ".join(str(x) for x in errs)
    return None


# ---------------------------------------------------------------------------
# 1) The Odds API 수집 (핵심 8개 리그 h2h 단독 = 8 credits/회)
# ---------------------------------------------------------------------------

def extract_h2h_odds_analysis(ev: dict) -> dict[str, Any]:
    home = ev.get("home_team", "Home")
    away = ev.get("away_team", "Away")
    bookmakers = ev.get("bookmakers") or []

    all_prices: dict[str, list[tuple[float, str]]] = {"home": [], "draw": [], "away": []}
    bm_quotes: dict[str, dict[str, float]] = {}

    for bm in bookmakers:
        bm_key = (bm.get("key") or "").lower()
        bm_title = bm.get("title") or bm_key or "Bookmaker"
        h2h_mkt = next((m for m in (bm.get("markets") or []) if m.get("key") == "h2h"), None)
        if not h2h_mkt:
            continue
        q: dict[str, float] = {}
        for o in h2h_mkt.get("outcomes") or []:
            price = safe_float(o.get("price"), 0.0)
            if price <= 1.01:
                continue
            name = o.get("name", "")
            if name == home:
                q["home"] = price
                all_prices["home"].append((price, bm_title))
            elif name == away:
                q["away"] = price
                all_prices["away"].append((price, bm_title))
            elif name.lower() == "draw":
                q["draw"] = price
                all_prices["draw"].append((price, bm_title))
        if q:
            bm_quotes[bm_key] = q

    if not all_prices["home"] or not all_prices["away"]:
        return {}

    sharp_name = "median"
    sharp_q: dict[str, float] = {}
    for sk in SHARP_BOOKMAKER_PRIORITY:
        if sk in bm_quotes and "home" in bm_quotes[sk] and "away" in bm_quotes[sk]:
            sharp_name = sk
            sharp_q = bm_quotes[sk]
            break

    if not sharp_q:
        sharp_q = {
            k: statistics.median([p for p, _ in v])
            for k, v in all_prices.items()
            if v
        }

    inv = {k: (1.0 / v) for k, v in sharp_q.items() if v > 1.01}
    overround = sum(inv.values())
    if overround <= 0:
        return {}
    fair_prob = {k: (v / overround) for k, v in inv.items()}

    outcomes: dict[str, dict[str, Any]] = {}
    for side in ("home", "draw", "away"):
        if not all_prices[side]:
            continue
        best_price, best_bm = max(all_prices[side], key=lambda x: x[0])
        fp = fair_prob.get(side, 0.0)
        edge_pct = round(((best_price * fp) - 1.0) * 100.0, 2) if fp > 0 else 0.0
        outcomes[side] = {
            "best_odds": round(best_price, 2),
            "best_bm": best_bm,
            "fair_prob": round(fp * 100.0, 1),
            "sharp_edge_pct": edge_pct,
        }

    return {
        "sharp_ref": sharp_name,
        "bookmaker_count": len(bm_quotes),
        "outcomes": outcomes,
    }


def discover_active_odds_soccer_leagues(api_key: str) -> list[tuple[str, str]]:
    """
    GET /v4/sports/ (0 credits!) 로 현재 active=True 인 축구 리그만 조회하고,
    PRIORITY_ODDS_LEAGUES 순서를 우선 반영한 뒤 나머지 활성 리그를 뒤에 추가합니다.
    """
    url = f"https://api.the-odds-api.com/v4/sports/?{urllib.parse.urlencode({'apiKey': api_key})}"
    try:
        sports, _ = http_get_json_with_headers(url, timeout=15)
    except Exception as e:
        print(f"[OddsAPI] /v4/sports 조회 실패 -> 기본 우선순위 상위 {MAX_ODDS_API_CREDITS_PER_RUN}개 사용: {e}", file=sys.stderr)
        return PRIORITY_ODDS_LEAGUES[:MAX_ODDS_API_CREDITS_PER_RUN]

    if not isinstance(sports, list):
        return PRIORITY_ODDS_LEAGUES[:MAX_ODDS_API_CREDITS_PER_RUN]

    active_soccer: dict[str, str] = {}
    for sp in sports:
        if not isinstance(sp, dict):
            continue
        if sp.get("group") != "Soccer" or sp.get("active") is not True:
            continue
        key = str(sp.get("key") or "").strip()
        if key:
            active_soccer[key] = str(sp.get("title") or key).strip()

    ordered: list[tuple[str, str]] = []
    seen_keys: set[str] = set()
    for p_key, p_label in PRIORITY_ODDS_LEAGUES:
        if p_key in active_soccer and p_key not in seen_keys:
            ordered.append((p_key, p_label))
            seen_keys.add(p_key)

    for a_key, a_title in active_soccer.items():
        if a_key not in seen_keys:
            ordered.append((a_key, a_title))
            seen_keys.add(a_key)

    print(
        f"[OddsAPI] /v4/sports (0 credits): 활성 축구 리그 {len(active_soccer)}개 확인 "
        f"(우선순위 매칭 {sum(1 for k, _ in PRIORITY_ODDS_LEAGUES if k in active_soccer)}개, "
        f"일일 상한 {MAX_ODDS_API_CREDITS_PER_RUN} credits)"
    )
    return ordered


def fetch_odds_api_events(api_key: str, now_utc: datetime) -> list[dict]:
    if not api_key:
        print("[OddsAPI] THE_ODDS_API_KEY 미설정 -> 스킵")
        return []

    active_leagues = discover_active_odds_soccer_leagues(api_key)
    cutoff_utc = now_utc + timedelta(hours=WINDOW_HOURS)
    collected: list[dict] = []
    credits_used = 0
    last_remaining: int | None = None

    for sport_key, league_label in active_leagues:
        if credits_used >= MAX_ODDS_API_CREDITS_PER_RUN:
            break
        if last_remaining is not None and last_remaining <= MIN_ODDS_API_REMAINING_CREDITS:
            print(
                f"[OddsAPI] 남은 월 크레딧 안전 임계치({MIN_ODDS_API_REMAINING_CREDITS}) 도달 "
                f"(남은 크레딧: {last_remaining}) -> 추가 호출 중단"
            )
            break

        qs = urllib.parse.urlencode({
            "apiKey": api_key,
            "regions": "eu",
            "markets": "h2h",
            "oddsFormat": "decimal",
        })
        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?{qs}"
        try:
            events, resp_headers = http_get_json_with_headers(url, timeout=15)
        except Exception as e:
            print(f"[OddsAPI] {league_label} 실패(스킵): {e}", file=sys.stderr)
            continue

        credits_used += 1
        rem_raw = resp_headers.get("x-requests-remaining")
        if rem_raw is not None:
            try:
                last_remaining = int(float(rem_raw))
            except Exception:
                pass

        if not isinstance(events, list):
            print(f"[OddsAPI] {league_label} 비정상 응답(스킵)", file=sys.stderr)
            continue

        kept = 0
        for ev in events:
            dt_utc = parse_iso_utc(ev.get("commence_time", ""))
            if dt_utc is None or dt_utc < now_utc or dt_utc > cutoff_utc:
                continue
            analysis = extract_h2h_odds_analysis(ev)
            if not analysis:
                continue
            collected.append({
                "id": str(ev.get("id", "")),
                "sport_key": sport_key,
                "league": league_label,
                "dt_utc": dt_utc,
                "home": ev.get("home_team", "Home"),
                "away": ev.get("away_team", "Away"),
                "analysis": analysis,
            })
            kept += 1
        rem_info = f" | 남은 크레딧: {last_remaining}" if last_remaining is not None else ""
        print(f"[OddsAPI] {league_label} ({credits_used}/{MAX_ODDS_API_CREDITS_PER_RUN}): {kept}경기 (윈도우 {WINDOW_HOURS}h){rem_info}")

    if last_remaining is not None:
        print(f"[OddsAPI] 남은 월 크레딧: {last_remaining}")
    print(f"[OddsAPI] 총 {len(collected)}경기 수집 완료 (사용 {credits_used}/{MAX_ODDS_API_CREDITS_PER_RUN} credits)")
    return collected


# ---------------------------------------------------------------------------
# 2) API-Football (선택 사항 — 정지/오류 감지 시 즉시 스킵)
# ---------------------------------------------------------------------------

def fetch_af_fixtures_for_date(api_key: str, date_str: str) -> tuple[list[dict], bool]:
    """(fixtures_list, is_account_blocked) 반환."""
    url = f"https://v3.football.api-sports.io/fixtures?date={date_str}&timezone=Asia/Seoul"
    try:
        data = http_get_json(url, headers={**CHROME_HEADERS, "x-apisports-key": api_key}, timeout=15)
    except Exception as e:
        print(f"[API-Football] fixtures {date_str} 호출 실패: {e}", file=sys.stderr)
        return [], False

    err = has_af_errors(data)
    if err:
        print(f"[API-Football] fixtures {date_str} 오류 응답: {err}", file=sys.stderr)
        blocked = any(k in err.lower() for k in ("suspended", "access", "limit", "token", "key"))
        return [], blocked

    resp = data.get("response") or []
    print(f"[API-Football] fixtures {date_str}: {len(resp)}건 수신")
    return (resp if isinstance(resp, list) else []), False


def fetch_af_prediction(api_key: str, fixture_id: int) -> dict | None:
    url = f"https://v3.football.api-sports.io/predictions?fixture={fixture_id}"
    try:
        data = http_get_json(url, headers={**CHROME_HEADERS, "x-apisports-key": api_key}, timeout=15)
    except Exception as e:
        print(f"[API-Football] predictions {fixture_id} 실패: {e}", file=sys.stderr)
        return None
    err = has_af_errors(data)
    if err:
        print(f"[API-Football] predictions {fixture_id} 오류 응답: {err}", file=sys.stderr)
        return None
    resp = data.get("response") or []
    return resp[0] if (isinstance(resp, list) and resp) else None


def analyze_af_prediction(pred_item: dict | None) -> dict[str, Any]:
    if not pred_item or not isinstance(pred_item, dict):
        return {}
    preds = pred_item.get("predictions") or {}
    pct = preds.get("percent") or {}
    p_home = safe_float(pct.get("home"), 0.0)
    p_draw = safe_float(pct.get("draw"), 0.0)
    p_away = safe_float(pct.get("away"), 0.0)
    advice = (preds.get("advice") or "").strip()

    comp = pred_item.get("comparison") or {}
    att_h = safe_float((comp.get("att") or {}).get("home"), 50.0)
    att_a = safe_float((comp.get("att") or {}).get("away"), 50.0)
    def_h = safe_float((comp.get("def") or {}).get("home"), 50.0)
    def_a = safe_float((comp.get("def") or {}).get("away"), 50.0)
    form_h = safe_float((comp.get("form") or {}).get("home"), 50.0)
    form_a = safe_float((comp.get("form") or {}).get("away"), 50.0)
    pois_h = safe_float((comp.get("poisson_distribution") or {}).get("home"), 50.0)
    pois_a = safe_float((comp.get("poisson_distribution") or {}).get("away"), 50.0)

    teams_data = pred_item.get("teams") or {}
    h_last5 = ((teams_data.get("home") or {}).get("last_5") or {}).get("goals") or {}
    a_last5 = ((teams_data.get("away") or {}).get("last_5") or {}).get("goals") or {}
    h_gf = safe_float((h_last5.get("for") or {}).get("average"), 0.0)
    h_ga = safe_float((h_last5.get("against") or {}).get("average"), 0.0)
    a_gf = safe_float((a_last5.get("for") or {}).get("average"), 0.0)
    a_ga = safe_float((a_last5.get("against") or {}).get("average"), 0.0)

    home_power = (att_h + def_h + pois_h) / 3.0
    away_power = (att_a + def_a + pois_a) / 3.0
    xg_gap = round((home_power - form_h) - (away_power - form_a), 1)
    xg_tag = ""
    if abs(home_power - form_h) >= 12.0 or abs(away_power - form_a) >= 12.0 or abs(xg_gap) >= 18.0:
        if xg_gap >= 12.0:
            xg_tag = f"[xG괴리: 홈 반등 +{xg_gap}]"
        elif xg_gap <= -12.0:
            xg_tag = f"[xG괴리: 원정 반등 {xg_gap}]"
        else:
            xg_tag = f"[xG괴리: {xg_gap:+}]"

    exp_total = 0.0
    if (h_gf + h_ga + a_gf + a_ga) > 0:
        exp_total = round(((h_gf + a_ga) / 2.0) + ((a_gf + h_ga) / 2.0), 2)

    alt_hint = ""
    if p_draw >= 33.0:
        alt_hint = f"대체힌트: 무승부 비중({p_draw:.0f}%)↑ DNB 검토"
    elif exp_total >= 2.95:
        alt_hint = f"대체힌트: 기대총득점 {exp_total:.2f} (오버 2.5 성향)"
    elif 0.0 < exp_total <= 2.15:
        alt_hint = f"대체힌트: 기대총득점 {exp_total:.2f} (언더 2.5 성향)"

    return {
        "p_home": p_home, "p_draw": p_draw, "p_away": p_away,
        "advice": advice, "xg_gap": xg_gap, "xg_tag": xg_tag,
        "exp_total": exp_total, "alt_hint": alt_hint,
    }


def format_af_league_name(league_obj: dict) -> str:
    lid = league_obj.get("id")
    if isinstance(lid, int) and lid in CORE_AF_LEAGUE_IDS:
        return CORE_AF_LEAGUE_IDS[lid]
    country = (league_obj.get("country") or "").strip()
    name = (league_obj.get("name") or "Unknown League").strip()
    if country and country.lower() not in name.lower():
        return f"{country} · {name}"
    return name


# ---------------------------------------------------------------------------
# 2.5) LiveMan 실시간 전세계 평균 1X2 배당 파서 (Python 표준 라이브러리 전용)
# ---------------------------------------------------------------------------

class _LiveManTextLineParser(HTMLParser):
    """HTML에서 script/style을 제거하고 tr/block 단위 텍스트 라인을 추출합니다."""

    _BLOCK_TAGS = {"tr", "div", "p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br"}
    _SKIP_TAGS = {"script", "style", "noscript"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._in_tr = False
        self._buf: list[str] = []
        self.lines: list[str] = []

    def _flush(self) -> None:
        text = " ".join("".join(self._buf).split())
        self._buf.clear()
        if text:
            self.lines.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if t == "tr":
            self._flush()
            self._in_tr = True
        elif t in ("td", "th"):
            self._buf.append(" ")
        elif t in self._BLOCK_TAGS and not self._in_tr:
            self._flush()
        elif t == "br" and self._in_tr:
            self._buf.append(" ")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if t == "tr":
            self._flush()
            self._in_tr = False
        elif t in ("td", "th"):
            self._buf.append(" ")
        elif t in self._BLOCK_TAGS and not self._in_tr:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._buf.append(data)

    def close(self) -> None:
        super().close()
        self._flush()


_LIVEMAN_DATE_RE = re.compile(r"(20\d{2})년\s*(\d{1,2})월\s*(\d{1,2})일")
_LIVEMAN_DATE_ALT_RE = re.compile(r"(20\d{2})[-./](\d{1,2})[-./](\d{1,2})")
_LIVEMAN_HINT_URL_RE = re.compile(
    r"""(?i)(?:<iframe[^>]+src\s*=\s*['"]?([^\s'">]+)|fetch\(\s*['"]([^'"]+)['"]|url\s*:\s*['"]([^'"]+(?:\.php|\.json)[^'"]*)['"]|\$\.get\(\s*['"]([^'"]+)['"]|\.open\(\s*['"]GET['"]\s*,\s*['"]([^'"]+)['"])"""
)
_LIVEMAN_ROW_RE = re.compile(r"^(?P<league>.+?)\s+(?P<hour>\d{1,2}):(?P<minute>\d{2})\s+(?P<rest>.+)$")
_NUM_TOKEN_RE = re.compile(r"^\d+(?:\.\d+)?$")
_OU_LINE_RE = re.compile(r"^\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)?$")


def _parse_liveman_odds_row(line: str) -> dict[str, Any] | None:
    """
    예시:
      UKR YL 19:00 Kolos Kovalivka (U21) 1.75 4 3.45 FC 조랴 루한시크 (U21) 분석
      TUR U19 19:00 가지안테프 FK (U19) 4.33 3.89 1.57 1.85 3 1.95 베식타스 JK (U19) 분석 3.92 3.72 1.68 2 3 1.8
    """
    # '분석' 이후는 변동/초기배당 서브로우이므로 제거
    core_line = line.split("분석", 1)[0].strip()
    m = _LIVEMAN_ROW_RE.match(core_line)
    if not m:
        return None

    league = " ".join(m.group("league").split()).strip()
    hour = int(m.group("hour"))
    minute = int(m.group("minute"))
    if hour > 23 or minute > 59 or len(league) > 40 or not league:
        return None

    tokens = m.group("rest").split()
    if len(tokens) < 5:
        return None

    # 홈팀명 뒤의 1X2 배당 3연속 숫자 탐색 (overround 0.90~1.40 검증으로 '04', 'U21' 오인 방지)
    found_idx = -1
    h_odds = d_odds = a_odds = 0.0
    for i in range(1, len(tokens) - 3):
        t0, t1, t2 = tokens[i], tokens[i + 1], tokens[i + 2]
        if not (_NUM_TOKEN_RE.match(t0) and _NUM_TOKEN_RE.match(t1) and _NUM_TOKEN_RE.match(t2)):
            continue
        v0, v1, v2 = float(t0), float(t1), float(t2)
        if not (1.01 <= v0 <= 35.0 and 1.01 <= v1 <= 35.0 and 1.01 <= v2 <= 35.0):
            continue
        overround = (1.0 / v0) + (1.0 / v1) + (1.0 / v2)
        if 0.90 <= overround <= 1.40:
            found_idx = i
            h_odds, d_odds, a_odds = round(v0, 2), round(v1, 2), round(v2, 2)
            break

    if found_idx < 1:
        return None

    home = " ".join(tokens[:found_idx]).strip()
    after = tokens[found_idx + 3:]

    # 선택적 오버/기준/언더 3토큰 스킵
    if len(after) >= 4:
        o0, o1, o2 = after[0], after[1], after[2]
        if _NUM_TOKEN_RE.match(o0) and _OU_LINE_RE.match(o1) and _NUM_TOKEN_RE.match(o2):
            vo0, vo2 = float(o0), float(o2)
            if 1.10 <= vo0 <= 5.0 and 1.10 <= vo2 <= 5.0:
                after = after[3:]

    away = " ".join(after).strip()
    if not home or not away:
        return None

    # 불필요한 꼬리 텍스트 정리
    away = re.sub(r"\s*(상세|비교|분석|배당).*$", "", away).strip()
    if not away:
        return None

    return {
        "league": league,
        "hour": hour,
        "minute": minute,
        "home": home,
        "away": away,
        "home_odds": h_odds,
        "draw_odds": d_odds,
        "away_odds": a_odds,
    }


def parse_liveman_html(html_text: str, now_utc: datetime) -> tuple[list[dict], int, int]:
    """(matches_list, date_headers_count, parsed_rows_count) 반환."""
    parser = _LiveManTextLineParser()
    parser.feed(html_text)
    parser.close()

    cutoff_utc = now_utc + timedelta(hours=WINDOW_HOURS)
    current_date: tuple[int, int, int] | None = None
    date_headers = 0
    parsed_rows = 0
    by_key: dict[str, tuple[datetime, dict]] = {}

    for line in parser.lines:
        dm = _LIVEMAN_DATE_RE.search(line)
        if dm:
            current_date = (int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
            date_headers += 1
            # 날짜 헤더 뒤에 경기 행이 바로 이어진 경우(구분 태그 없음)도 계속 파싱
            rest_after_date = re.sub(r"^\s*\([^)]*\)\s*", "", line[dm.end():]).strip()
            if not rest_after_date or len(rest_after_date) < 12:
                continue
            line = rest_after_date
        else:
            dm_alt = _LIVEMAN_DATE_ALT_RE.search(line)
            if dm_alt and len(line) <= 40:
                current_date = (int(dm_alt.group(1)), int(dm_alt.group(2)), int(dm_alt.group(3)))
                date_headers += 1
                continue

        if current_date is None:
            continue

        row = _parse_liveman_odds_row(line)
        if row is None:
            continue
        parsed_rows += 1

        try:
            dt_kst = datetime(
                current_date[0], current_date[1], current_date[2],
                row["hour"], row["minute"], tzinfo=KST,
            )
            dt_utc = dt_kst.astimezone(UTC)
        except ValueError:
            continue

        if dt_utc < now_utc or dt_utc > cutoff_utc:
            continue

        home = row["home"]
        away = row["away"]
        league = row["league"]
        dedup_key = f"{dt_utc.isoformat()}|{normalize_team_name(home)}|{normalize_team_name(away)}"
        if dedup_key in by_key:
            continue

        # 경기당 단일 추천 픽 엄수 (양방금지): 1X2 중 MIN_PICK_ODDS(1.50) 이상 최저 배당 우선
        side_candidates = [
            ("home", f"{home} 승", "홈 승", row["home_odds"]),
            ("draw", "무", "무", row["draw_odds"]),
            ("away", f"{away} 승", "원정 승", row["away_odds"]),
        ]
        eligible = [c for c in side_candidates if c[3] >= MIN_PICK_ODDS]
        if not eligible:
            # 1.50 이상인 사이드가 전혀 없는 경기는 스킵
            continue

        best_side, full_label, short_label, best_odds = min(eligible, key=lambda x: x[3])
        pick_label = full_label if len(full_label) <= 22 else short_label

        cat_tags = detect_category_tags(league, "", home, away)
        tag_str = " ".join(cat_tags)
        is_cup = "[컵/로테이션주의]" in cat_tags

        note_parts = list(cat_tags)
        note_parts.append("라이브맨 실시간 평균 배당 (코벳 실배당 대조 권장)")
        risk_parts = ["전세계 평균 배당 기준 — 코벳 실배당 및 라인업 대조 권장"]
        if is_cup:
            risk_parts.append("컵대회 로테이션/이변 변수")

        mid_hash = hashlib.md5(dedup_key.encode("utf-8")).hexdigest()[:10]
        mid = f"lm-{mid_hash}"
        date_label, kickoff, _ = to_kst_labels(dt_utc)

        match_obj = {
            "id": mid,
            "league": league,
            "dateLabel": date_label,
            "kickoff": kickoff,
            "homeTeam": home,
            "awayTeam": away,
            "summary": f"{league} 라이브맨 평균 배당{(' ' + tag_str) if tag_str else ''}",
            "picks": [{
                "id": f"p-{mid}-{best_side[0]}",
                "label": pick_label,
                "odds": round(best_odds, 2),
                "style": classify_style(best_odds, pick_label),
                "note": " · ".join(note_parts),
                "risk": " · ".join(risk_parts),
            }],
        }
        by_key[dedup_key] = (dt_utc, match_obj)

    results = [m for _, m in sorted(by_key.values(), key=lambda x: x[0])][:MAX_TOTAL_MATCHES]
    return results, date_headers, parsed_rows


def _extract_liveman_hints(html_text: str, base_url: str) -> list[str]:
    hints: list[str] = []
    seen: set[str] = set()
    for m in _LIVEMAN_HINT_URL_RE.finditer(html_text):
        raw = next((g for g in m.groups() if g), "").strip()
        if not raw or raw.startswith(("javascript:", "data:", "mailto:", "#")):
            continue
        full = urllib.parse.urljoin(base_url, raw)
        if full not in seen:
            seen.add(full)
            hints.append(full)
    # 상대/절대 경로의 odd/live/match/game/score/data/api 관련 .php/.json/.xml/.txt/.js 탐색
    for m in re.finditer(
        r"""['"]((?:/|\./|\.\./|https?://)?[A-Za-z0-9_./?&=%-]*?(?:odd|odso|live|match|game|score|data|api|feed|list)[A-Za-z0-9_./?&=%-]*?(?:\.php|\.json|\.xml|\.txt|\.js)[A-Za-z0-9_./?&=%-]*)['"]""",
        html_text,
        re.I,
    ):
        raw = m.group(1).strip()
        if "lm_brand.js" in raw or "jquery" in raw.lower() or "bootstrap" in raw.lower() or "google" in raw.lower():
            continue
        full = urllib.parse.urljoin(base_url, raw)
        if full not in seen:
            seen.add(full)
            hints.append(full)
    return hints[:10]


def _liveman_visible_sample(html_text: str) -> str:
    p = _LiveManTextLineParser()
    try:
        p.feed(html_text)
        p.close()
    except Exception:
        return ""
    joined = " | ".join(p.lines)
    return joined[:180]


def _liveman_row_sample(html_text: str) -> str:
    """odso-6.php 등에서 실제 경기 행 구조가 보이도록 1줄 핵심 샘플을 추출합니다."""
    p = _LiveManTextLineParser()
    try:
        p.feed(html_text)
        p.close()
    except Exception:
        p.lines = []
    # 1순위: '분석' 또는 시간(HH:MM)+소수점 배당이 함께 있는 라인
    for ln in p.lines:
        if ("분석" in ln) or (re.search(r"\b\d{1,2}:\d{2}\b", ln) and re.search(r"\b\d\.\d{2}\b", ln)):
            return ln[:220]
    # 2순위: 원시 HTML에서 '분석' 또는 '2026' 주변 스니펫
    for kw in ("분석", "2026년", "odd_", "odso", "tr "):
        pos = html_text.find(kw)
        if pos != -1:
            start = max(0, pos - 60)
            snippet = " ".join(html_text[start:pos + 160].split())
            return snippet[:220]
    return (" | ".join(p.lines[:5]))[:220]


def fetch_from_liveman(now_utc: datetime) -> list[dict]:
    """라이브맨 odso-6.php 실제 배당 iframe 직접 조회 (백업: odd_live.php / 미러 + 디버그 로그)."""
    targets = [
        (LIVEMAN_IFRAME_URL, LIVEMAN_ODD_URL),
        (LIVEMAN_IFRAME_MIRROR_URL, LIVEMAN_MIRROR_URL),
        (LIVEMAN_ODD_URL, "https://liveman.co.kr/"),
    ]
    for target_url, referer_url in targets:
        req_headers = {**LIVEMAN_HEADERS, "Referer": referer_url}
        try:
            html_text, status_code, enc_used, final_url = http_get_text_detailed(
                target_url, headers=req_headers, timeout=15
            )
        except Exception as e:
            print(f"[LiveMan] {target_url} 호출 실패: {e}", file=sys.stderr)
            continue

        if not html_text or len(html_text) < 30:
            print(
                f"[LiveMan-Debug] url={target_url}, status={status_code}, len={len(html_text or '')}, "
                f"enc={enc_used}, head={repr((html_text or '')[:160])}"
            )
            continue

        try:
            matches, date_headers, parsed_rows = parse_liveman_html(html_text, now_utc)
        except Exception as e:
            print(f"[LiveMan] HTML 파싱 오류({target_url}): {e}", file=sys.stderr)
            continue

        if parsed_rows > 0:
            print(
                f"[LiveMan] 파싱 성공({final_url}): 날짜 헤더 {date_headers}개, 전체 행 {parsed_rows}건, "
                f"윈도우({WINDOW_HOURS}h, >={MIN_PICK_ODDS}) 채택 {len(matches)}경기"
            )
            return matches

        # 0건 파싱 시 행 샘플 + 내부 AJAX/script 힌트 1줄씩 진단
        row_sample = _liveman_row_sample(html_text)
        print(
            f"[LiveMan-RowSample] url={final_url} status={status_code} enc={enc_used} "
            f"len={len(html_text)} dh={date_headers} sample={repr(row_sample)}"
        )
        hints = _extract_liveman_hints(html_text, final_url)
        if hints:
            print(f"[LiveMan-Debug] hints({final_url})={hints[:6]}")
            sub_headers = {
                **LIVEMAN_HEADERS,
                "Referer": final_url,
                "X-Requested-With": "XMLHttpRequest",
            }
            for h_url in hints[:5]:
                if h_url.rstrip("/") == final_url.rstrip("/"):
                    continue
                low_h = h_url.lower()
                if "newchatservv.php" in low_h or "google.php" in low_h or "livescore.php" in low_h:
                    continue
                if low_h.endswith(".js"):
                    continue
                try:
                    sub_text, sub_status, sub_enc, sub_final = http_get_text_detailed(
                        h_url, headers=sub_headers, timeout=12
                    )
                except Exception as e:
                    print(f"[LiveMan-Debug] hint 실패 {h_url}: {e}")
                    continue
                sub_matches, sub_dh, sub_pr = parse_liveman_html(sub_text, now_utc)
                if sub_pr > 0:
                    print(
                        f"[LiveMan] 서브 엔드포인트 파싱 성공({sub_final}): 날짜 {sub_dh}개, "
                        f"전체 행 {sub_pr}건, 채택 {len(sub_matches)}경기"
                    )
                    return sub_matches
                print(
                    f"[LiveMan-Debug] hint={h_url} status={sub_status} enc={sub_enc} "
                    f"len={len(sub_text)} dh={sub_dh} head={repr(sub_text[:140])}"
                )

        print(
            f"[LiveMan] 파싱 완료({final_url}): 날짜 헤더 {date_headers}개, 전체 행 {parsed_rows}건, "
            f"윈도우({WINDOW_HOURS}h, >={MIN_PICK_ODDS}) 채택 {len(matches)}경기"
        )

    return []


# ---------------------------------------------------------------------------
# 3) 무키(No-Key) 전 세계 일정 소스: LiveScore -> TheSportsDB -> ESPN
# ---------------------------------------------------------------------------

def _make_schedule_only_match(
    mid: str,
    league_label: str,
    dt_utc: datetime,
    home: str,
    away: str,
    source_label: str,
    league_round: str = "",
) -> dict:
    date_label, kickoff, _ = to_kst_labels(dt_utc)
    cat_tags = detect_category_tags(league_label, league_round, home, away)
    tag_str = " ".join(cat_tags)

    note_parts = list(cat_tags)
    note_parts.append(f"{source_label} 공개 일정(실배당 확인 필요)")
    clean_home = " ".join(str(home or "Home").split())
    clean_away = " ".join(str(away or "Away").split())
    clean_league = " ".join(str(league_label or "Soccer").split())
    # 긴 팀명/리그명에서 앱 자동조합 카드 텍스트가 잘리지 않도록 라벨 정리
    pick_label = f"{clean_home} 승"
    if len(pick_label) > 22:
        pick_label = "홈 승"

    return {
        "id": mid,
        "league": clean_league,
        "dateLabel": date_label,
        "kickoff": kickoff,
        "homeTeam": clean_home,
        "awayTeam": clean_away,
        "summary": f"{clean_league} {source_label} 공개 일정{(' ' + tag_str) if tag_str else ''}",
        "picks": [
            {
                "id": f"p-{mid}-1",
                "label": pick_label,
                "odds": 1.90,
                "style": "BALANCED",
                "note": " · ".join(note_parts),
                "risk": "참고용 기본값 — 실제 북메이커 배당·라인업 확인 필수",
            }
        ],
    }


def fetch_from_livescore(now_utc: datetime, days_ahead: int = 2) -> list[dict]:
    """LiveScore 공개 API (API 키 불필요, 전 세계 축구 일정)."""
    now_kst = now_utc.astimezone(KST)
    cutoff_utc = now_utc + timedelta(hours=WINDOW_HOURS)
    by_id: dict[str, tuple[datetime, dict]] = {}

    for offset in range(days_ahead):
        day_str = (now_kst + timedelta(days=offset)).strftime("%Y%m%d")
        url = f"https://prod-public-api.livescore.com/v1/api/app/date/soccer/{day_str}/9?MD=1"
        try:
            data = http_get_json(url, headers=LIVESCORE_HEADERS, timeout=15)
        except Exception as e:
            print(f"[LiveScore] {day_str} 호출 실패(스킵): {e}", file=sys.stderr)
            continue

        stages = (data or {}).get("Stages") or []
        kept = 0
        for st in stages:
            country = (st.get("Cnm") or "").strip()
            stage_name = (st.get("Snm") or "Soccer").strip()
            if country and country.lower() not in stage_name.lower():
                league_label = f"{country} · {stage_name}"
            else:
                league_label = stage_name

            for ev in st.get("Events") or []:
                eid = str(ev.get("Eid") or "")
                if not eid or eid in by_id:
                    continue
                eps = str(ev.get("Eps") or "").strip().upper()
                if eps in EXCLUDED_STATUS_SHORT:
                    continue
                dt_utc = parse_livescore_esd_utc(ev.get("Esd"))
                if dt_utc is None or dt_utc < now_utc or dt_utc > cutoff_utc:
                    continue
                t1_list = ev.get("T1") or []
                t2_list = ev.get("T2") or []
                if not t1_list or not t2_list:
                    continue
                home = (t1_list[0].get("Nm") or "Home").strip()
                away = (t2_list[0].get("Nm") or "Away").strip()
                match_obj = _make_schedule_only_match(
                    mid=f"ls-{eid}",
                    league_label=league_label,
                    dt_utc=dt_utc,
                    home=home,
                    away=away,
                    source_label="LiveScore",
                    league_round=stage_name,
                )
                by_id[eid] = (dt_utc, match_obj)
                kept += 1

        print(f"[LiveScore] {day_str}: {kept}경기 수집 (스테이지 {len(stages)}개)")

    return [m for _, m in sorted(by_id.values(), key=lambda x: x[0])][:MAX_TOTAL_MATCHES]


def fetch_from_thesportsdb(now_utc: datetime, days_ahead: int = 2) -> list[dict]:
    """TheSportsDB 무료 v1 공개 API (key=3 테스트 키, 전 세계 축구 일정)."""
    now_kst = now_utc.astimezone(KST)
    cutoff_utc = now_utc + timedelta(hours=WINDOW_HOURS)
    by_id: dict[str, tuple[datetime, dict]] = {}

    for offset in range(days_ahead):
        day_str = (now_kst + timedelta(days=offset)).strftime("%Y-%m-%d")
        url = f"https://www.thesportsdb.com/api/v1/json/3/eventsday.php?d={day_str}&s=Soccer"
        try:
            data = http_get_json(url, headers=CHROME_HEADERS, timeout=15)
        except Exception as e:
            print(f"[TheSportsDB] {day_str} 호출 실패(스킵): {e}", file=sys.stderr)
            continue

        events = (data or {}).get("events") or []
        if not isinstance(events, list):
            events = []
        kept = 0
        for ev in events:
            eid = str(ev.get("idEvent") or "")
            if not eid or eid in by_id:
                continue
            status = str(ev.get("strStatus") or "").strip().upper()
            if any(x in status for x in ("FINISHED", "FT", "CANCEL", "POSTPON", "ABANDON", "AWARDED")):
                continue

            ts = ev.get("strTimestamp") or ""
            dt_utc = parse_iso_utc(ts)
            if dt_utc is None:
                d_ev = (ev.get("dateEvent") or "").strip()
                t_ev = (ev.get("strTime") or "00:00:00").strip()
                if d_ev:
                    dt_utc = parse_iso_utc(f"{d_ev}T{t_ev}Z")
            if dt_utc is None or dt_utc < now_utc or dt_utc > cutoff_utc:
                continue

            home = (ev.get("strHomeTeam") or "").strip()
            away = (ev.get("strAwayTeam") or "").strip()
            if not home or not away:
                continue
            league_label = (ev.get("strLeague") or "Soccer").strip()
            match_obj = _make_schedule_only_match(
                mid=f"tsdb-{eid}",
                league_label=league_label,
                dt_utc=dt_utc,
                home=home,
                away=away,
                source_label="TheSportsDB",
            )
            by_id[eid] = (dt_utc, match_obj)
            kept += 1

        print(f"[TheSportsDB] {day_str}: {kept}경기 수집 (원본 {len(events)}건)")

    return [m for _, m in sorted(by_id.values(), key=lambda x: x[0])][:MAX_TOTAL_MATCHES]


def fetch_from_espn_all(now_utc: datetime, days_ahead: int = 2) -> list[dict]:
    """ESPN soccer/all/scoreboard 공개 API (강화된 Chrome 헤더 적용)."""
    now_kst = now_utc.astimezone(KST)
    cutoff_utc = now_utc + timedelta(hours=WINDOW_HOURS)
    by_id: dict[str, tuple[datetime, dict]] = {}

    for offset in range(days_ahead):
        day_str = (now_kst + timedelta(days=offset)).strftime("%Y%m%d")
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard?dates={day_str}"
        try:
            data = http_get_json(url, headers=ESPN_HEADERS, timeout=15)
        except Exception as e:
            print(f"[ESPN-all] {day_str} 호출 실패(스킵): {e}", file=sys.stderr)
            continue

        events = (data or {}).get("events") or []
        kept = 0
        for ev in events:
            ev_id = str(ev.get("id") or "")
            if not ev_id or ev_id in by_id:
                continue
            comp = ((ev.get("competitions") or [{}])[0]) or {}
            status_type = ((comp.get("status") or {}).get("type") or {})
            if status_type.get("completed") is True:
                continue
            dt_utc = parse_iso_utc(ev.get("date") or comp.get("date") or "")
            if dt_utc is None or dt_utc < now_utc or dt_utc > cutoff_utc:
                continue
            competitors = comp.get("competitors") or []
            if len(competitors) < 2:
                continue
            home_obj = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
            away_obj = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
            home = (home_obj.get("team") or {}).get("shortDisplayName") or (home_obj.get("team") or {}).get("displayName") or "Home"
            away = (away_obj.get("team") or {}).get("shortDisplayName") or (away_obj.get("team") or {}).get("displayName") or "Away"
            league_obj = (ev.get("league") or {}) if isinstance(ev.get("league"), dict) else {}
            league_name = (
                league_obj.get("name")
                or league_obj.get("abbreviation")
                or (comp.get("league") or {}).get("name")
                or "International Soccer"
            )
            league_round = str((ev.get("season") or {}).get("slug") or "")
            cat_tags = detect_category_tags(league_name, league_round, home, away)
            tag_str = " ".join(cat_tags)
            date_label, kickoff, _ = to_kst_labels(dt_utc)

            odds_list = comp.get("odds") or []
            pick_label = f"{home} 승"
            pick_odds = 1.90
            has_real_odds = False
            provider = "ESPN"

            if odds_list and isinstance(odds_list[0], dict):
                o0 = odds_list[0]
                provider = ((o0.get("provider") or {}).get("name") or "ESPN").strip()
                home_dec = american_to_decimal((o0.get("homeTeamOdds") or {}).get("moneyLine"))
                draw_dec = american_to_decimal((o0.get("drawOdds") or {}).get("moneyLine"))
                away_dec = american_to_decimal((o0.get("awayTeamOdds") or {}).get("moneyLine"))
                cands = [
                    (dec, lbl)
                    for lbl, dec in ((f"{home} 승", home_dec), ("무", draw_dec), (f"{away} 승", away_dec))
                    if dec and dec > 1.01
                ]
                if cands:
                    eligible = [c for c in cands if c[0] >= MIN_PICK_ODDS]
                    chosen = min(eligible, key=lambda x: x[0]) if eligible else max(cands, key=lambda x: x[0])
                    pick_odds, pick_label = round(chosen[0], 2), chosen[1]
                    has_real_odds = True

            note_parts = list(cat_tags)
            if has_real_odds:
                note_parts.append(f"ESPN 공개 배당({provider}, American→Decimal 변환)")
                risk = "공개 배당 기준 — 라인업 확정 후 변동 가능"
                summary = f"{league_name} ESPN 공개 배당 연동{(' ' + tag_str) if tag_str else ''}"
            else:
                note_parts.append("ESPN 공개 일정(실배당 확인 필요)")
                risk = "참고용 기본값 — 실제 북메이커 배당 확인 필수"
                summary = f"{league_name} ESPN 공개 일정{(' ' + tag_str) if tag_str else ''}"

            match_obj = {
                "id": f"espn-{ev_id}",
                "league": league_name,
                "dateLabel": date_label,
                "kickoff": kickoff,
                "homeTeam": home,
                "awayTeam": away,
                "summary": summary,
                "picks": [{
                    "id": f"p-espn-{ev_id}-1",
                    "label": pick_label,
                    "odds": pick_odds,
                    "style": classify_style(pick_odds, pick_label),
                    "note": " · ".join(note_parts),
                    "risk": risk,
                }],
            }
            by_id[ev_id] = (dt_utc, match_obj)
            kept += 1

        print(f"[ESPN-all] {day_str}: {kept}경기 수집 (원본 {len(events)}건)")

    return [m for _, m in sorted(by_id.values(), key=lambda x: x[0])][:MAX_TOTAL_MATCHES]


# ---------------------------------------------------------------------------
# 단일 픽 생성 로직 (양방금지: 경기당 정확히 1개)
# ---------------------------------------------------------------------------

def build_core_odds_match(
    odds_ev: dict,
    af_item: dict | None,
    pred_analysis: dict[str, Any],
) -> dict | None:
    home = odds_ev["home"]
    away = odds_ev["away"]
    league = odds_ev["league"]
    dt_utc: datetime = odds_ev["dt_utc"]
    date_label, kickoff, _ = to_kst_labels(dt_utc)
    analysis = odds_ev["analysis"]
    outcomes = analysis.get("outcomes") or {}
    sharp_ref = analysis.get("sharp_ref", "median")

    league_round = ((af_item or {}).get("league") or {}).get("round", "") if af_item else ""
    cat_tags = detect_category_tags(league, league_round, home, away)
    is_cup = "[컵/로테이션주의]" in cat_tags

    side_to_label = {"home": f"{home} 승", "draw": "무", "away": f"{away} 승"}
    candidates: list[tuple[float, str, dict[str, Any]]] = []

    for side, info in outcomes.items():
        price = info["best_odds"]
        if price < MIN_PICK_ODDS:
            continue
        edge = info["sharp_edge_pct"]
        fp = info["fair_prob"] / 100.0
        af_p = pred_analysis.get(f"p_{side}", 0.0) / 100.0 if pred_analysis else fp
        cup_penalty = -0.05 if (is_cup and price <= 1.85) else 0.0
        score = (edge * 1.2) + (fp * 10.0) + (af_p * 8.0) + (cup_penalty * 10.0)
        candidates.append((score, side, info))

    if not candidates:
        return None

    candidates.sort(key=lambda x: -x[0])
    _, best_side, best_info = candidates[0]
    pick_label = side_to_label[best_side]
    pick_odds = best_info["best_odds"]
    sharp_edge = best_info["sharp_edge_pct"]

    note_parts: list[str] = list(cat_tags)
    if sharp_edge >= 2.0:
        note_parts.append(f"[샤프괴리 +{sharp_edge:.1f}%]")
    elif sharp_edge != 0.0:
        note_parts.append(f"샤프({sharp_ref})대비 {sharp_edge:+.1f}%")

    if pred_analysis:
        if pred_analysis.get("xg_tag"):
            note_parts.append(pred_analysis["xg_tag"])
        if pred_analysis.get("alt_hint"):
            note_parts.append(pred_analysis["alt_hint"])

    note_parts.append(f"{best_info['best_bm']} 실배당({sharp_ref} 공정확률 {best_info['fair_prob']}%)")
    risk_parts = ["라인업·부상 뉴스에 따른 배당 변동 주의"]
    if is_cup:
        risk_parts.append("컵대회 로테이션/이변 변수")

    summary_tags = (" " + " ".join(cat_tags)) if cat_tags else ""
    summary = f"{league} 실배당·샤프괴리 분석 (북메이커 {analysis.get('bookmaker_count', 0)}곳){summary_tags}"

    is_value = sharp_edge >= 2.0
    is_consensus4 = (
        not is_cup
        and sharp_edge >= 2.0
        and bool(pred_analysis)
        and pred_analysis.get(f"p_{best_side}", 0.0) >= 45.0
        and pick_odds >= MIN_PICK_ODDS
    )

    return {
        "id": f"odds-{odds_ev['id'][:12]}",
        "league": league,
        "dateLabel": date_label,
        "kickoff": kickoff,
        "homeTeam": home,
        "awayTeam": away,
        "summary": summary,
        "picks": [{
            "id": f"p-{odds_ev['id'][:8]}-{best_side[0]}",
            "label": pick_label,
            "odds": pick_odds,
            "style": classify_style(pick_odds, pick_label),
            "note": " · ".join(note_parts),
            "risk": " · ".join(risk_parts),
        }],
        "_meta": {
            "source_tier": 1,
            "dt_utc": dt_utc.isoformat(),
            "af_fixture_id": ((af_item or {}).get("fixture") or {}).get("id"),
            "is_value": is_value,
            "is_consensus4": is_consensus4,
            "pick_side": best_side,
        },
    }


def build_worldwide_af_match(
    af_item: dict,
    dt_utc: datetime,
    pred_analysis: dict[str, Any],
) -> dict:
    fx = af_item.get("fixture") or {}
    fid = str(fx.get("id", ""))
    lg = af_item.get("league") or {}
    league_label = format_af_league_name(lg)
    league_round = str(lg.get("round") or "")
    teams = af_item.get("teams") or {}
    home = (teams.get("home") or {}).get("name") or "Home"
    away = (teams.get("away") or {}).get("name") or "Away"
    date_label, kickoff, _ = to_kst_labels(dt_utc)

    cat_tags = detect_category_tags(league_label, league_round, home, away)
    tag_str = " ".join(cat_tags)

    if pred_analysis:
        p_map = {
            "home": pred_analysis.get("p_home", 0.0),
            "draw": pred_analysis.get("p_draw", 0.0),
            "away": pred_analysis.get("p_away", 0.0),
        }
        best_side = max(p_map, key=lambda k: p_map[k])
        best_pct = p_map[best_side]
        pick_label = {"home": f"{home} 승", "draw": "무", "away": f"{away} 승"}[best_side]
        ref_odds = round(max(MIN_PICK_ODDS, min(6.50, 100.0 / best_pct)), 2) if best_pct > 5.0 else 1.90
        note_parts = list(cat_tags) + ["API-Football 예측 참고(실배당 확인 필요)"]
        if best_pct > 0:
            note_parts.append(f"예측확률 {best_pct:.0f}%")
        if pred_analysis.get("advice"):
            note_parts.append(pred_analysis["advice"])
        if pred_analysis.get("xg_tag"):
            note_parts.append(pred_analysis["xg_tag"])
        if pred_analysis.get("alt_hint"):
            note_parts.append(pred_analysis["alt_hint"])
        note = " · ".join(note_parts)
        summary = f"{league_label} API-Football 예측 연동{(' ' + tag_str) if tag_str else ''}"
        risk = "참고용 예측 배당 — 실제 북메이커 배당·라인업 확인 필수"
        tier = 2
    else:
        pick_label = f"{home} 승"
        ref_odds = 1.90
        note = " · ".join(list(cat_tags) + ["일정만(실배당 확인 필요)"])
        summary = f"{league_label} 전 세계 일정{(' ' + tag_str) if tag_str else ''}"
        risk = "predictions 한도(55회/일) 외 일정 — 배당/전력 직접 확인 필요"
        tier = 3

    return {
        "id": f"af-{fid}",
        "league": league_label,
        "dateLabel": date_label,
        "kickoff": kickoff,
        "homeTeam": home,
        "awayTeam": away,
        "summary": summary,
        "picks": [{
            "id": f"p-af-{fid}-1",
            "label": pick_label,
            "odds": ref_odds,
            "style": classify_style(ref_odds, pick_label),
            "note": note,
            "risk": risk,
        }],
        "_meta": {
            "source_tier": tier,
            "dt_utc": dt_utc.isoformat(),
            "af_fixture_id": fx.get("id"),
            "is_value": False,
            "is_consensus4": False,
            "pick_side": best_side if pred_analysis else "home",
        },
    }


# ---------------------------------------------------------------------------
# data/scorecard.json 누적 정산 (all / value / consensus4)
# ---------------------------------------------------------------------------

def _empty_bucket() -> dict[str, Any]:
    return {"wins": 0, "losses": 0, "pushes": 0, "pending": 0, "hitRate": 0.0, "roi": 0.0, "profit": 0.0}


def load_scorecard() -> dict[str, Any]:
    if SCORECARD_PATH.exists():
        try:
            data = json.loads(SCORECARD_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("updatedAt", "")
                data.setdefault("summary", {})
                for b in ("all", "value", "consensus4"):
                    data["summary"].setdefault(b, _empty_bucket())
                data.setdefault("entries", [])
                return data
        except Exception as e:
            print(f"[Scorecard] 기존 파일 로드 실패(초기화): {e}", file=sys.stderr)
    return {
        "updatedAt": "",
        "summary": {"all": _empty_bucket(), "value": _empty_bucket(), "consensus4": _empty_bucket()},
        "entries": [],
    }


def _recompute_bucket(entries: list[dict], predicate) -> dict[str, Any]:
    wins = losses = pushes = pending = 0
    staked = profit = 0.0
    for e in entries:
        if not predicate(e):
            continue
        res = e.get("result", "pending")
        odds = safe_float(e.get("odds"), 0.0)
        if res == "win":
            wins += 1
            staked += 1.0
            profit += max(0.0, odds - 1.0)
        elif res == "loss":
            losses += 1
            staked += 1.0
            profit -= 1.0
        elif res == "push":
            pushes += 1
        else:
            pending += 1
    graded = wins + losses
    return {
        "wins": wins, "losses": losses, "pushes": pushes, "pending": pending,
        "hitRate": round((wins / graded) * 100.0, 1) if graded > 0 else 0.0,
        "roi": round((profit / staked) * 100.0, 1) if staked > 0 else 0.0,
        "profit": round(profit, 2),
    }


def update_scorecard(yesterday_fixtures: list[dict], new_matches: list[dict], now_kst: datetime) -> None:
    sc = load_scorecard()
    entries: list[dict] = sc.get("entries") or []
    existing_ids = {e.get("matchId") for e in entries}

    graded_now = 0
    results_by_fid: dict[int, tuple[int, int]] = {}
    for fx_item in yesterday_fixtures:
        fx = fx_item.get("fixture") or {}
        st = ((fx.get("status") or {}).get("short") or "").upper()
        if st not in FINISHED_STATUS_SHORT:
            continue
        fid = fx.get("id")
        goals = fx_item.get("goals") or {}
        hg, ag = goals.get("home"), goals.get("away")
        if fid is not None and isinstance(hg, int) and isinstance(ag, int):
            results_by_fid[int(fid)] = (hg, ag)

    for entry in entries:
        if entry.get("result", "pending") != "pending":
            continue
        af_fid = entry.get("afFixtureId")
        matched_score = results_by_fid.get(int(af_fid)) if (af_fid is not None and int(af_fid) in results_by_fid) else None
        if matched_score is None:
            for fx_item in yesterday_fixtures:
                fx = fx_item.get("fixture") or {}
                if ((fx.get("status") or {}).get("short") or "").upper() not in FINISHED_STATUS_SHORT:
                    continue
                t = fx_item.get("teams") or {}
                if teams_match(
                    entry.get("homeTeam", ""), entry.get("awayTeam", ""),
                    (t.get("home") or {}).get("name", ""), (t.get("away") or {}).get("name", ""),
                ):
                    g = fx_item.get("goals") or {}
                    if isinstance(g.get("home"), int) and isinstance(g.get("away"), int):
                        matched_score = (g["home"], g["away"])
                        break
        if matched_score is None:
            continue
        hg, ag = matched_score
        side = entry.get("pickSide", "")
        won = (side == "home" and hg > ag) or (side == "draw" and hg == ag) or (side == "away" and ag > hg)
        entry["score"] = f"{hg}-{ag}"
        entry["result"] = "win" if won else "loss"
        graded_now += 1

    added_now = 0
    for m in new_matches:
        meta = m.get("_meta") or {}
        if meta.get("source_tier") != 1:
            continue
        mid = m["id"]
        if mid in existing_ids:
            continue
        p0 = m["picks"][0]
        entries.append({
            "matchId": mid,
            "afFixtureId": meta.get("af_fixture_id"),
            "date": m.get("dateLabel", ""),
            "league": m.get("league", ""),
            "homeTeam": m.get("homeTeam", ""),
            "awayTeam": m.get("awayTeam", ""),
            "pickLabel": p0["label"],
            "pickSide": meta.get("pick_side", "home"),
            "odds": p0["odds"],
            "isValue": bool(meta.get("is_value")),
            "isConsensus4": bool(meta.get("is_consensus4")),
            "result": "pending",
        })
        existing_ids.add(mid)
        added_now += 1

    sc["updatedAt"] = now_kst.strftime("%Y-%m-%d %H:%M KST")
    sc["entries"] = entries[-500:]
    sc["summary"] = {
        "all": _recompute_bucket(sc["entries"], lambda _: True),
        "value": _recompute_bucket(sc["entries"], lambda e: bool(e.get("isValue"))),
        "consensus4": _recompute_bucket(sc["entries"], lambda e: bool(e.get("isConsensus4"))),
    }
    SCORECARD_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCORECARD_PATH.write_text(json.dumps(sc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[Scorecard] 정산 {graded_now}건, 신규 등록 {added_now}건 | all={sc['summary']['all']}")


# ---------------------------------------------------------------------------
# 메인 실행 파이프라인
# ---------------------------------------------------------------------------

def main() -> int:
    odds_key = os.environ.get("THE_ODDS_API_KEY", "").strip()
    af_key = os.environ.get("API_FOOTBALL_KEY", "").strip()

    now_utc = datetime.now(UTC)
    now_kst = now_utc.astimezone(KST)
    cutoff_utc = now_utc + timedelta(hours=WINDOW_HOURS)

    print(f"=== SportsPickPro fetch_matches v5.7 ({now_kst.strftime('%Y-%m-%d %H:%M KST')}) ===")
    print(f"설정: WINDOW_HOURS={WINDOW_HOURS}, MAX_TOTAL_MATCHES={MAX_TOTAL_MATCHES}, MIN_PICK_ODDS={MIN_PICK_ODDS}, MAX_ODDS_CREDITS={MAX_ODDS_API_CREDITS_PER_RUN}")

    matches: list[dict] = []
    source = "hybrid-v5.7"

    # 1) The Odds API: 핵심 8개 리그 h2h 단독 (실배당 + [샤프괴리])
    odds_events = fetch_odds_api_events(odds_key, now_utc)

    # 2) API-Football (선택 사항 — 첫 호출에서 계정 정지/차단 시 즉시 스킵)
    yesterday_fixtures: list[dict] = []
    upcoming_af_items: list[tuple[dict, datetime]] = []
    seen_fids: set[str] = set()

    if af_key:
        y_str = (now_kst - timedelta(days=1)).strftime("%Y-%m-%d")
        t0_str = now_kst.strftime("%Y-%m-%d")
        t1_str = (now_kst + timedelta(days=1)).strftime("%Y-%m-%d")

        yesterday_fixtures, blocked = fetch_af_fixtures_for_date(af_key, y_str)
        if blocked:
            print("[API-Football] 계정 정지/키 오류 감지 -> 나머지 호출 즉시 스킵하고 무키 공개 소스로 전환합니다.")
        else:
            raw_today, blocked_t0 = fetch_af_fixtures_for_date(af_key, t0_str)
            raw_tomorrow: list[dict] = []
            if not blocked_t0:
                raw_tomorrow, _ = fetch_af_fixtures_for_date(af_key, t1_str)
            for item in raw_today + raw_tomorrow:
                fx = item.get("fixture") or {}
                fid = str(fx.get("id", ""))
                if not fid or fid in seen_fids:
                    continue
                if ((fx.get("status") or {}).get("short") or "").upper() in EXCLUDED_STATUS_SHORT:
                    continue
                dt_utc = parse_iso_utc(fx.get("date", ""))
                if dt_utc is None or dt_utc < now_utc or dt_utc > cutoff_utc:
                    continue
                seen_fids.add(fid)
                upcoming_af_items.append((item, dt_utc))
            upcoming_af_items.sort(key=lambda x: x[1])
            print(f"[API-Football] 윈도우({WINDOW_HOURS}h) 내 전 세계 예정 경기: {len(upcoming_af_items)}건")
    else:
        print("[API-Football] API_FOOTBALL_KEY 미설정 -> 스킵 (무키 공개 소스 사용)")

    # 3) Odds API ↔ API-Football 매칭 및 core_matches 생성
    matched_fids: set[str] = set()
    odds_to_af: dict[str, dict] = {}
    for ev in odds_events:
        for af_item, _ in upcoming_af_items:
            t = af_item.get("teams") or {}
            if teams_match(
                ev["home"], ev["away"],
                (t.get("home") or {}).get("name", ""), (t.get("away") or {}).get("name", ""),
            ):
                fid = str((af_item.get("fixture") or {}).get("id", ""))
                odds_to_af[ev["id"]] = af_item
                if fid:
                    matched_fids.add(fid)
                break

    pred_map: dict[int, dict[str, Any]] = {}
    if af_key and upcoming_af_items:
        priority_fids: list[int] = []
        seen_pf: set[int] = set()
        for ev in sorted(odds_events, key=lambda x: x["dt_utc"]):
            af_item = odds_to_af.get(ev["id"])
            if af_item:
                fid = (af_item.get("fixture") or {}).get("id")
                if fid is not None and int(fid) not in seen_pf:
                    priority_fids.append(int(fid))
                    seen_pf.add(int(fid))
        for af_item, _ in upcoming_af_items:
            fid_str = str((af_item.get("fixture") or {}).get("id", ""))
            if fid_str in matched_fids:
                continue
            fid = (af_item.get("fixture") or {}).get("id")
            if fid is not None and int(fid) not in seen_pf:
                priority_fids.append(int(fid))
                seen_pf.add(int(fid))
        pred_calls = 0
        for fid in priority_fids:
            if pred_calls >= MAX_PREDICTIONS_CALLS:
                break
            raw_pred = fetch_af_prediction(af_key, fid)
            pred_calls += 1
            if raw_pred:
                pred_map[fid] = analyze_af_prediction(raw_pred)
        print(f"[Summary] predictions 호출 {pred_calls}/{MAX_PREDICTIONS_CALLS}회 (분석 확보 {len(pred_map)}건)")

    core_matches: list[dict] = []
    for ev in sorted(odds_events, key=lambda x: x["dt_utc"]):
        af_item = odds_to_af.get(ev["id"])
        fid = (af_item.get("fixture") or {}).get("id") if af_item else None
        pred_info = pred_map.get(int(fid), {}) if fid is not None else {}
        m = build_core_odds_match(ev, af_item, pred_info)
        if m:
            core_matches.append(m)

    world_matches: list[dict] = []
    world_source_tag = ""

    if upcoming_af_items:
        world_pred: list[dict] = []
        world_sched: list[dict] = []
        for af_item, dt_utc in upcoming_af_items:
            fid_str = str((af_item.get("fixture") or {}).get("id", ""))
            if fid_str in matched_fids:
                continue
            fid = (af_item.get("fixture") or {}).get("id")
            pred_info = pred_map.get(int(fid), {}) if fid is not None else {}
            m = build_worldwide_af_match(af_item, dt_utc, pred_info)
            (world_pred if pred_info else world_sched).append(m)
        world_matches = world_pred + world_sched
        world_source_tag = "api-football-worldwide"
    else:
        # 4) Priority 2: 라이브맨 실시간 평균 1X2 배당 -> 실패 시 Priority 3(LiveScore → TheSportsDB → ESPN)
        print("[PublicChain] Priority 2: LiveMan 평균 배당 조회 (실패 시 LiveScore → TheSportsDB → ESPN 폴백)")
        public_raw: list[dict] = []

        lm_raw = fetch_from_liveman(now_utc)
        if lm_raw:
            public_raw = lm_raw
            world_source_tag = "liveman"
        else:
            ls_raw = fetch_from_livescore(now_utc, days_ahead=2)
            if ls_raw:
                public_raw = ls_raw
                world_source_tag = "livescore"
            else:
                tsdb_raw = fetch_from_thesportsdb(now_utc, days_ahead=2)
                if tsdb_raw:
                    public_raw = tsdb_raw
                    world_source_tag = "thesportsdb"
                else:
                    espn_raw = fetch_from_espn_all(now_utc, days_ahead=2)
                    if espn_raw:
                        public_raw = espn_raw
                        world_source_tag = "espn-all"

        if public_raw:
            skipped_dup = 0
            for pm in public_raw:
                is_dup = any(
                    teams_match(cm["homeTeam"], cm["awayTeam"], pm["homeTeam"], pm["awayTeam"])
                    for cm in core_matches
                )
                if is_dup:
                    skipped_dup += 1
                    continue
                world_matches.append(pm)
            if world_source_tag == "liveman":
                print(f"[LiveMan] 수집 {len(world_matches)}경기 (중복 제외 {skipped_dup}건)")
            print(
                f"[PublicChain] {world_source_tag} 채택: 추가 {len(world_matches)}경기 "
                f"(OddsAPI 중복 제외 {skipped_dup}경기)"
            )

    matches = (core_matches + world_matches)[:MAX_TOTAL_MATCHES]
    print(
        f"[Summary] 최종 생성 {len(matches)}경기 "
        f"(핵심 OddsAPI: {len(core_matches)}, 전세계({world_source_tag or 'none'}): {len(world_matches)}, 상한 {MAX_TOTAL_MATCHES})"
    )

    # 5) 빈 피드 덮어쓰기 방지 가드
    if not matches:
        print(
            "[WARNING] 모든 소스에서 수집된 경기가 0건입니다. 기존 data/matches.json을 보존합니다.",
            file=sys.stderr,
        )
        if yesterday_fixtures:
            try:
                update_scorecard(yesterday_fixtures, [], now_kst)
            except Exception as e:
                print(f"[Scorecard] 정산 중 오류(무시): {e}", file=sys.stderr)
        return 0

    # 6) scorecard.json 누적 정산
    if yesterday_fixtures or core_matches:
        try:
            update_scorecard(yesterday_fixtures, matches, now_kst)
        except Exception as e:
            print(f"[Scorecard] 업데이트 실패(계속 진행): {e}", file=sys.stderr)

    # 7) _meta 제거 및 모든 경기 picks 필수 필드 무결성 보장
    clean_matches = []
    for m in matches:
        item = dict(m)
        item.pop("_meta", None)
        picks = item.get("picks")
        if not isinstance(picks, list) or not picks:
            mid_fallback = str(item.get("id") or "unknown")
            item["picks"] = [{
                "id": f"p-{mid_fallback}-1",
                "label": "홈 승",
                "odds": 1.90,
                "style": "BALANCED",
                "note": "공개 일정(실배당 확인 필요)",
                "risk": "참고용 기본값 — 실제 북메이커 배당·라인업 확인 필수",
            }]
        else:
            p0 = dict(picks[0])
            odds_val = safe_float(p0.get("odds"), 1.90)
            p0["id"] = str(p0.get("id") or f"p-{item.get('id', 'x')}-1").strip()
            p0["label"] = str(p0.get("label") or "홈 승").strip()
            p0["odds"] = round(odds_val if odds_val > 1.01 else 1.90, 2)
            p0["style"] = str(p0.get("style") or "BALANCED").strip()
            p0["note"] = str(p0.get("note") or "공개 일정(실배당 확인 필요)").strip()
            p0["risk"] = str(p0.get("risk") or "참고용 기본값 — 실제 배당 확인 필수").strip()
            item["picks"] = [p0]
        clean_matches.append(item)

    if core_matches and world_matches:
        source = f"the-odds-api+{world_source_tag}-v5.7"
    elif core_matches:
        source = "the-odds-api-v5.7"
    else:
        source = f"{world_source_tag}-v5.7"

    payload = {
        "updatedAt": now_kst.strftime("%Y-%m-%d %H:%M KST"),
        "source": source,
        "matchCount": len(clean_matches),
        "matches": clean_matches,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {OUT_PATH} ({len(clean_matches)} matches, source={source})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
