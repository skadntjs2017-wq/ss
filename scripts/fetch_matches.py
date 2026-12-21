#!/usr/bin/env python3
"""
스포츠픽 조합기 무료 서버 경기/배당 자동 수집 스크립트.

우선순위:
1) GitHub Secrets 의 THE_ODDS_API_KEY (The Odds API v4)
2) GitHub Secrets 의 API_FOOTBALL_KEY (API-Football v3)
3) 키가 없거나 실패 시 ESPN 공개 스코어보드 JSON (무료/무인증)
4) 네트워크 제한/오류 시 기존 data/matches.json 유지 또는 내장 18경기 샘플 폴백

출력: data/matches.json (SportsPickPro 앱 표준 스키마)
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "matches.json"
KST = timezone(timedelta(hours=9))

ODDS_API_LEAGUES = [
    ("soccer_epl", "EPL"),
    ("soccer_spain_la_liga", "라리가"),
    ("soccer_italy_serie_a", "세리에A"),
    ("soccer_germany_bundesliga", "분데스리가"),
    ("soccer_france_ligue_one", "리그1"),
    ("soccer_portugal_primeira_liga", "포르투갈"),
    ("soccer_turkey_super_league", "튀르키예"),
]

ESPN_LEAGUES = [
    ("eng.1", "EPL"),
    ("esp.1", "라리가"),
    ("ita.1", "세리에A"),
    ("ger.1", "분데스리가"),
    ("fra.1", "리그1"),
    ("por.1", "포르투갈"),
    ("tur.1", "튀르키예"),
]


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "SportsPickPro-Bot/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def to_kst_labels(iso_str: str) -> tuple[str, str]:
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(KST)
        period = "새벽" if dt.hour < 8 else ("오전" if dt.hour < 12 else ("오후" if dt.hour < 18 else "밤"))
        return f"{dt.strftime('%Y-%m-%d')} {period}", dt.strftime("%H:%M")
    except Exception:
        return "예정 경기", "00:00"


def classify_style(odds: float, label: str) -> str:
    if any(k in label for k in ("오버", "언더", "양팀득점", "BTTS")):
        return "GOALS" if "오버" in label or "양팀득점" in label else "BALANCED"
    if odds >= 2.35:
        return "HIGH_VALUE"
    return "BALANCED"


def fetch_from_odds_api(api_key: str) -> list[dict]:
    matches: list[dict] = []
    for sport_key, league_name in ODDS_API_LEAGUES:
        qs = urllib.parse.urlencode({
            "apiKey": api_key,
            "regions": "eu",
            "markets": "h2h,totals",
            "oddsFormat": "decimal",
        })
        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?{qs}"
        try:
            events = http_get_json(url)
        except Exception as e:
            print(f"[OddsAPI] {league_name} skip: {e}", file=sys.stderr)
            continue

        for ev in events[:6]:
            ev_id = ev.get("id", "")
            home = ev.get("home_team", "Home")
            away = ev.get("away_team", "Away")
            date_label, kickoff = to_kst_labels(ev.get("commence_time", ""))
            picks = []
            bookmakers = ev.get("bookmakers") or []
            if bookmakers:
                bm = bookmakers[0]
                for mkt in bm.get("markets") or []:
                    mkey = mkt.get("key")
                    outcomes = mkt.get("outcomes") or []
                    if mkey == "h2h":
                        for idx, o in enumerate(outcomes):
                            price = float(o.get("price", 0))
                            if price <= 1.01:
                                continue
                            name = o.get("name", "")
                            lbl = f"{home} 승" if name == home else (f"{away} 승" if name == away else "무")
                            picks.append({
                                "id": f"p-{ev_id[:6]}-h{idx}",
                                "label": lbl,
                                "odds": round(price, 2),
                                "style": classify_style(price, lbl),
                                "note": f"{bm.get('title', 'Bookmaker')} 기준 배당 수집",
                                "risk": "라인업·부상 뉴스에 따라 배당 변동 가능",
                            })
                    elif mkey == "totals":
                        for idx, o in enumerate(outcomes[:2]):
                            price = float(o.get("price", 0))
                            pt = o.get("point", 2.5)
                            if price <= 1.01:
                                continue
                            side = "오버" if o.get("name", "").lower() == "over" else "언더"
                            lbl = f"{side} {pt}"
                            picks.append({
                                "id": f"p-{ev_id[:6]}-t{idx}",
                                "label": lbl,
                                "odds": round(price, 2),
                                "style": classify_style(price, lbl),
                                "note": f"기준점 {pt}골 총득점 시장 배당",
                                "risk": "초반 선제골 타이밍에 따른 템포 변동 주의",
                            })
            if picks:
                matches.append({
                    "id": f"odds-{ev_id[:10]}",
                    "league": league_name,
                    "dateLabel": date_label,
                    "kickoff": kickoff,
                    "homeTeam": home,
                    "awayTeam": away,
                    "summary": f"{league_name} 자동 수집 경기 ({bm.get('title', 'OddsAPI') if bookmakers else 'API'})",
                    "picks": picks[:6],
                })
    return matches


def fetch_from_api_football(api_key: str) -> list[dict]:
    today = datetime.now(KST).strftime("%Y-%m-%d")
    url = f"https://v3.football.api-sports.io/fixtures?date={today}&timezone=Asia/Seoul"
    headers = {"x-apisports-key": api_key}
    data = http_get_json(url, headers=headers)
    allowed = {
        39: "EPL",
        140: "라리가",
        135: "세리에A",
        78: "분데스리가",
        61: "리그1",
        94: "포르투갈",
        203: "튀르키예",
    }
    matches = []
    for item in data.get("response", []):
        lid = item.get("league", {}).get("id")
        if lid not in allowed:
            continue
        fx = item.get("fixture", {})
        teams = item.get("teams", {})
        home = teams.get("home", {}).get("name", "Home")
        away = teams.get("away", {}).get("name", "Away")
        date_label, kickoff = to_kst_labels(fx.get("date", ""))
        fid = str(fx.get("id", len(matches)))
        matches.append({
            "id": f"af-{fid}",
            "league": allowed[lid],
            "dateLabel": date_label,
            "kickoff": kickoff,
            "homeTeam": home,
            "awayTeam": away,
            "summary": f"{allowed[lid]} 일정 수집 완료 (배당은 앱에서 직접 수정/추가 가능)",
            "picks": [
                {"id": f"p-af-{fid}-1", "label": f"{home} 승", "odds": 1.95, "style": "BALANCED", "note": "기본 홈 기준값(직접 수정 권장)", "risk": "실배당 확인 필요"},
                {"id": f"p-af-{fid}-2", "label": "오버 2.5", "odds": 1.85, "style": "GOALS", "note": "기본 다득점 기준값(직접 수정 권장)", "risk": "실배당 확인 필요"},
                {"id": f"p-af-{fid}-3", "label": f"{away} 승", "odds": 3.10, "style": "HIGH_VALUE", "note": "기본 원정 기준값(직접 수정 권장)", "risk": "실배당 확인 필요"},
            ],
        })
    return matches[:24]


def fetch_from_espn() -> list[dict]:
    matches = []
    for slug, league_name in ESPN_LEAGUES:
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard"
        try:
            data = http_get_json(url)
        except Exception as e:
            print(f"[ESPN] {league_name} skip: {e}", file=sys.stderr)
            continue
        for ev in (data.get("events") or [])[:4]:
            comp = (ev.get("competitions") or [{}])[0]
            competitors = comp.get("competitors") or []
            if len(competitors) < 2:
                continue
            home_obj = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
            away_obj = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
            home = home_obj.get("team", {}).get("shortDisplayName") or home_obj.get("team", {}).get("displayName", "Home")
            away = away_obj.get("team", {}).get("shortDisplayName") or away_obj.get("team", {}).get("displayName", "Away")
            date_label, kickoff = to_kst_labels(ev.get("date", ""))
            ev_id = str(ev.get("id", len(matches)))
            matches.append({
                "id": f"espn-{slug.replace('.', '')}-{ev_id}",
                "league": league_name,
                "dateLabel": date_label,
                "kickoff": kickoff,
                "homeTeam": home,
                "awayTeam": away,
                "summary": f"{league_name} ESPN 공개 일정 피드 (배당은 참고용 기본값, 앱에서 편집 가능)",
                "picks": [
                    {"id": f"p-es-{ev_id}-1", "label": f"{home} 승", "odds": 1.90, "style": "BALANCED", "note": "공개 일정 폴백 기본값", "risk": "실제 배당 확인 후 편집 권장"},
                    {"id": f"p-es-{ev_id}-2", "label": "오버 2.5", "odds": 1.85, "style": "GOALS", "note": "공개 일정 폴백 기본값", "risk": "실제 배당 확인 후 편집 권장"},
                    {"id": f"p-es-{ev_id}-3", "label": "양팀득점 Yes", "odds": 1.75, "style": "GOALS", "note": "공개 일정 폴백 기본값", "risk": "실제 배당 확인 후 편집 권장"},
                ],
            })
    return matches


def main() -> int:
    odds_key = os.environ.get("THE_ODDS_API_KEY", "").strip()
    af_key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    matches: list[dict] = []
    source = "fallback-existing"

    if odds_key:
        try:
            matches = fetch_from_odds_api(odds_key)
            if matches:
                source = "the-odds-api"
        except Exception as e:
            print(f"[OddsAPI] failed: {e}", file=sys.stderr)

    if not matches and af_key:
        try:
            matches = fetch_from_api_football(af_key)
            if matches:
                source = "api-football"
        except Exception as e:
            print(f"[API-Football] failed: {e}", file=sys.stderr)

    if not matches:
        try:
            matches = fetch_from_espn()
            if matches:
                source = "espn-public"
        except Exception as e:
            print(f"[ESPN] failed: {e}", file=sys.stderr)

    if not matches:
        if OUT_PATH.exists():
            print("No remote source succeeded; keeping existing data/matches.json")
            existing = json.loads(OUT_PATH.read_text(encoding="utf-8"))
            existing["updatedAt"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
            OUT_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            return 0
        print("No data available to write.", file=sys.stderr)
        return 1

    payload = {
        "updatedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
        "source": source,
        "matchCount": len(matches),
        "matches": matches,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {OUT_PATH} ({len(matches)} matches, source={source})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
