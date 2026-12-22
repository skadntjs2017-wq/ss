#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "matches.json"
KST = timezone(timedelta(hours=9))

# 100% 무료 장기 유지 설정
WINDOW_HOURS = 24          # 앞으로 24시간(하루치) 경기만 표시
MAX_TOTAL_MATCHES = 120    # 전 세계 일정 최대 표시 수
MAX_AF_PREDICTIONS = 55    # 일정 2회 + 예측 55회 = 일 57/100회 안전선
ODDS_MARKETS = "h2h"       # 8리그 × 1마켓 = 1회 8크레딧 (월 240/500 무료)

# 핵심 리그 실제 배당 수집 대상 (월 500회 무료 한도 내)
ODDS_API_LEAGUES = [
    ("soccer_epl", "EPL"),
    ("soccer_spain_la_liga", "라리가"),
    ("soccer_italy_serie_a", "세리에A"),
    ("soccer_germany_bundesliga", "분데스리가"),
    ("soccer_france_ligue_one", "리그1"),
    ("soccer_efl_champ", "EFL 챔피언십"),
    ("soccer_portugal_primeira_liga", "포르투갈"),
    ("soccer_turkey_super_league", "튀르키예"),
]

# 우선 정렬할 리그 ID (나머지 전 세계 리그도 모두 포함됨!)
PRIORITY_LEAGUES = {
    39: (1, "EPL"), 140: (1, "라리가"), 135: (1, "세리에A"),
    78: (1, "분데스리가"), 61: (1, "리그1"), 2: (1, "UCL"), 3: (1, "UEL"),
    40: (2, "EFL 챔피언십"), 141: (2, "라리가2"), 136: (2, "세리에B"),
    79: (2, "분데스리가2"), 62: (2, "리그2"), 848: (2, "UECL"),
    94: (2, "포르투갈"), 203: (2, "튀르키예"), 88: (2, "네덜란드"),
    144: (2, "벨기에"), 179: (2, "스코틀랜드"), 197: (2, "그리스"),
    218: (2, "오스트리아"), 207: (2, "스위스"), 119: (2, "덴마크"),
    292: (2, "K리그1"), 98: (2, "J1리그"), 307: (2, "사우디"),
    45: (2, "FA컵"), 48: (2, "카라바오컵"), 143: (2, "코파 델 레이"),
    81: (2, "DFB 포칼"), 66: (2, "쿠프 드 프랑스"), 137: (2, "코파 이탈리아"),
}

NOISE_TOKENS = {
    "fc", "cf", "sc", "ac", "as", "sv", "vfb", "vfl", "tsg", "rc", "cd",
    "ud", "sd", "ss", "us", "afc", "cfc", "fk", "sk", "bc", "de", "la",
    "the", "club", "calcio", "sporting", "athletic",
}


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15):
    req = urllib.request.Request(
        url,
        headers=headers or {"User-Agent": "SportsPickPro-Bot/2.5", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def to_kst_dt(iso_str: str) -> datetime | None:
    try:
        return datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(KST)
    except Exception:
        return None


def kst_labels(dt: datetime) -> tuple[str, str]:
    period = "새벽" if dt.hour < 8 else ("오전" if dt.hour < 12 else ("오후" if dt.hour < 18 else "밤"))
    return f"{dt.strftime('%Y-%m-%d')} {period}", dt.strftime("%H:%M")


def classify_style(odds: float, label: str) -> str:
    if any(k in label for k in ("오버", "언더", "양팀득점", "BTTS")):
        return "GOALS" if ("오버" in label or "양팀득점" in label) else "BALANCED"
    return "HIGH_VALUE" if odds >= 2.35 else "BALANCED"


def norm_team(name: str) -> set[str]:
    s = re.sub(r"[^a-z0-9\s]", " ", name.lower())
    s = s.replace("united", "utd").replace("saint", "st").replace("munchen", "munich")
    tokens = {t for t in s.split() if len(t) >= 2 and t not in NOISE_TOKENS}
    return tokens or {t for t in s.split() if t}


def teams_match(a_home: str, a_away: str, b_home: str, b_away: str) -> bool:
    ah, aa = norm_team(a_home), norm_team(a_away)
    bh, ba = norm_team(b_home), norm_team(b_away)
    home_ok = bool(ah & bh) or (a_home.lower() in b_home.lower()) or (b_home.lower() in a_home.lower())
    away_ok = bool(aa & ba) or (a_away.lower() in b_away.lower()) or (b_away.lower() in a_away.lower())
    return home_ok and away_ok


def _af_get(path: str, api_key: str, req_count: list[int]) -> dict:
    if req_count[0] > 0 and req_count[0] % 9 == 0:
        print("[API-Football] 분당 10회 제한 대기 중 (61초)...")
        time.sleep(61)
    url = f"https://v3.football.api-sports.io{path}"
    data = http_get_json(url, headers={"x-apisports-key": api_key})
    req_count[0] += 1
    errs = data.get("errors")
    if errs:
        print(f"[API-Football] {path} notice: {errs}", file=sys.stderr)
    return data


def _parse_af_prediction(pred_data: dict) -> tuple[str, str]:
    resp = pred_data.get("response") or []
    if not resp:
        return "", ""
    pred = resp[0].get("predictions") or {}
    pct = pred.get("percent") or {}
    hp, dp, ap = pct.get("home") or "-", pct.get("draw") or "-", pct.get("away") or "-"
    advice = (pred.get("advice") or "").strip()
    goals = pred.get("goals") or {}
    gh, ga = goals.get("home"), goals.get("away")
    goal_txt = f" | 예상골 {gh}:{ga}" if gh is not None and ga is not None else ""
    return f"예측 승·무·패 {hp}/{dp}/{ap}{goal_txt}", advice


def fetch_odds_pool(api_key: str) -> list[dict]:
    now_kst = datetime.now(KST)
    pool: list[dict] = []
    for sport_key, league_name in ODDS_API_LEAGUES:
        qs = urllib.parse.urlencode({
            "apiKey": api_key,
            "regions": "eu",
            "markets": ODDS_MARKETS,
            "oddsFormat": "decimal",
        })
        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?{qs}"
        try:
            events = http_get_json(url)
        except Exception as e:
            print(f"[OddsAPI] {league_name} skip: {e}", file=sys.stderr)
            continue
        for ev in events:
            dt = to_kst_dt(ev.get("commence_time", ""))
            if not dt or dt < now_kst - timedelta(minutes=15) or dt > now_kst + timedelta(hours=WINDOW_HOURS):
                continue
            home = ev.get("home_team", "Home")
            away = ev.get("away_team", "Away")
            bms = ev.get("bookmakers") or []
            if not bms:
                continue
            bm_title = bms[0].get("title", "OddsAPI")
            picks = []
            for mkt in bms[0].get("markets") or []:
                if mkt.get("key") == "h2h":
                    for idx, o in enumerate(mkt.get("outcomes") or []):
                        price = float(o.get("price", 0))
                        if price <= 1.01:
                            continue
                        name = o.get("name", "")
                        lbl = f"{home} 승" if name == home else (f"{away} 승" if name == away else "무")
                        picks.append({
                            "id": f"p-{ev.get('id', '')[:6]}-h{idx}",
                            "label": lbl,
                            "odds": round(price, 2),
                            "style": classify_style(price, lbl),
                            "note": f"{bm_title} 실제 배당",
                            "risk": "라인업·배당 변동 주의",
                        })
            if picks:
                pool.append({"league": league_name, "home": home, "away": away, "bm": bm_title, "picks": picks})
    print(f"[OddsAPI] 24시간 내 실제 배당 확보: {len(pool)}경기")
    return pool


def main() -> int:
    af_key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    odds_key = os.environ.get("THE_ODDS_API_KEY", "").strip()
    if not af_key:
        print("API_FOOTBALL_KEY가 필요합니다.", file=sys.stderr)
        return 1

    now_kst = datetime.now(KST)
    req_count = [0]

    # 1) 핵심 리그 실제 배당 (The Odds API, 8크레딧)
    odds_pool = fetch_odds_pool(odds_key) if odds_key else []

    # 2) 전 세계 하루치 일정 (API-Football, 2회 호출)
    candidates: list[tuple[int, datetime, dict]] = []
    seen = set()
    for offset in range(2):
        day_str = (now_kst + timedelta(days=offset)).strftime("%Y-%m-%d")
        data = _af_get(f"/fixtures?date={day_str}&timezone=Asia/Seoul", af_key, req_count)
        for item in data.get("response") or []:
            fx = item.get("fixture") or {}
            if ((fx.get("status") or {}).get("short") or "") not in ("NS", "TBD"):
                continue
            dt = to_kst_dt(fx.get("date", ""))
            if not dt or dt < now_kst - timedelta(minutes=15) or dt > now_kst + timedelta(hours=WINDOW_HOURS):
                continue
            fid = str(fx.get("id", ""))
            if not fid or fid in seen:
                continue
            seen.add(fid)
            lg = item.get("league") or {}
            lid = lg.get("id")
            if lid in PRIORITY_LEAGUES:
                prio = PRIORITY_LEAGUES[lid][0]
            else:
                prio = 3
            candidates.append((prio, dt, item))

    candidates.sort(key=lambda x: (x[0], x[1]))
    selected = candidates[:MAX_TOTAL_MATCHES]
    print(f"[API-Football] 전 세계 24시간 후보 {len(candidates)}경기 중 상위 {len(selected)}경기 선택")

    matches: list[dict] = []
    pred_count = 0
    odds_matched = 0

    for _, dt, item in selected:
        fx = item.get("fixture") or {}
        fid = str(fx.get("id", ""))
        lg = item.get("league") or {}
        lid = lg.get("id")
        if lid in PRIORITY_LEAGUES:
            league_name = PRIORITY_LEAGUES[lid][1]
        else:
            country = lg.get("country") or ""
            lname = lg.get("name") or "World"
            league_name = f"{country} {lname}".strip() if country else lname

        teams = item.get("teams") or {}
        home = (teams.get("home") or {}).get("name", "Home")
        away = (teams.get("away") or {}).get("name", "Away")
        date_label, kickoff = kst_labels(dt)

        # 배당 매칭
        odds_hit = next((o for o in odds_pool if teams_match(home, away, o["home"], o["away"])), None)
        if odds_hit:
            picks = odds_hit["picks"]
            odds_matched += 1
        else:
            picks = [
                {"id": f"p-af-{fid}-1", "label": f"{home} 승", "odds": 1.95, "style": "BALANCED", "note": "전 세계 일정 기본값(편집 가능)", "risk": "실배당 확인 권장"},
                {"id": f"p-af-{fid}-2", "label": "오버 2.5", "odds": 1.85, "style": "GOALS", "note": "전 세계 일정 기본값(편집 가능)", "risk": "실배당 확인 권장"},
            ]

        # 예측 붙이기 (최대 MAX_AF_PREDICTIONS경기)
        pred_summary, advice = "", ""
        if pred_count < MAX_AF_PREDICTIONS:
            try:
                pred_data = _af_get(f"/predictions?fixture={fid}", af_key, req_count)
                pred_summary, advice = _parse_af_prediction(pred_data)
                if pred_summary:
                    pred_count += 1
                    if advice and picks:
                        picks[0]["note"] = f"{advice} | {picks[0]['note']}"
            except Exception as e:
                print(f"[API-Football] pred {fid} skip: {e}", file=sys.stderr)

        if pred_summary:
            summary = f"{league_name} · {pred_summary}" + (f" ({advice})" if advice else "")
        elif odds_hit:
            summary = f"{league_name} · {odds_hit['bm']} 실제 배당"
        else:
            summary = f"{league_name} · 전 세계 일정 (배당 편집 가능)"

        matches.append({
            "id": f"af-{fid}",
            "league": league_name,
            "dateLabel": date_label,
            "kickoff": kickoff,
            "homeTeam": home,
            "awayTeam": away,
            "summary": summary,
            "picks": picks[:6],
        })

    print(f"[FreeMax] 총 {len(matches)}경기 | 배당 매칭 {odds_matched}경기 | 예측 {pred_count}경기 | AF 호출 {req_count[0]}회")
    payload = {
        "updatedAt": now_kst.strftime("%Y-%m-%d %H:%M KST"),
        "source": "free-max-worldwide",
        "matchCount": len(matches),
        "matches": matches,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
