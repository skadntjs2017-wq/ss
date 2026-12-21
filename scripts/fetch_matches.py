#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "matches.json"
KST = timezone(timedelta(hours=9))

ODDS_API_LEAGUES = [
    ("soccer_epl", "EPL"),
    ("soccer_efl_champ", "EFL 챔피언십"),
    ("soccer_spain_la_liga", "라리가"),
    ("soccer_spain_segunda_division", "라리가2"),
    ("soccer_italy_serie_a", "세리에A"),
    ("soccer_germany_bundesliga", "분데스리가"),
    ("soccer_germany_bundesliga2", "분데스리가2"),
    ("soccer_france_ligue_one", "리그1"),
    ("soccer_portugal_primeira_liga", "포르투갈"),
    ("soccer_turkey_super_league", "튀르키예"),
    ("soccer_netherlands_eredivisie", "네덜란드"),
    ("soccer_belgium_first_div", "벨기에"),
    ("soccer_spl", "스코틀랜드"),
    ("soccer_greece_super_league", "그리스"),
    ("soccer_uefa_champs_league", "UCL"),
    ("soccer_uefa_europa_league", "UEL"),
]

ESPN_LEAGUES = [
    ("eng.1", "EPL"),
    ("eng.2", "EFL 챔피언십"),
    ("esp.1", "라리가"),
    ("esp.2", "라리가2"),
    ("ita.1", "세리에A"),
    ("ita.2", "세리에B"),
    ("ger.1", "분데스리가"),
    ("ger.2", "분데스리가2"),
    ("fra.1", "리그1"),
    ("fra.2", "리그2"),
    ("por.1", "포르투갈"),
    ("tur.1", "튀르키예"),
    ("ned.1", "네덜란드"),
    ("bel.1", "벨기에"),
    ("sco.1", "스코틀랜드"),
    ("gre.1", "그리스"),
    ("cyp.1", "키프로스"),
    ("aut.1", "오스트리아"),
    ("sui.1", "스위스"),
    ("den.1", "덴마크"),
    ("uefa.champions", "UCL"),
    ("uefa.europa", "UEL"),
    ("uefa.europa.conf", "UECL"),
    ("eng.fa", "FA컵"),
    ("eng.league_cup", "카라바오컵"),
    ("esp.copa_del_rey", "코파 델 레이"),
    ("ksa.1", "사우디"),
    ("mex.1", "멕시코"),
    ("bra.1", "브라질"),
    ("arg.1", "아르헨티나"),
    ("usa.1", "MLS"),
]


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 12):
    req = urllib.request.Request(
        url,
        headers=headers or {"User-Agent": "SportsPickPro-Bot/2.2", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def to_kst_labels(iso_str: str) -> tuple[str, str, str]:
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(KST)
        period = "새벽" if dt.hour < 8 else ("오전" if dt.hour < 12 else ("오후" if dt.hour < 18 else "밤"))
        return f"{dt.strftime('%Y-%m-%d')} {period}", dt.strftime("%H:%M"), dt.strftime("%Y-%m-%d")
    except Exception:
        return "예정 경기", "00:00", "unknown"


def american_to_decimal(val) -> float | None:
    try:
        num = float(str(val).strip())
    except Exception:
        return None
    if num == 0:
        return None
    if num > 0:
        return round(1.0 + (num / 100.0), 2)
    return round(1.0 + (100.0 / abs(num)), 2)


def classify_style(odds: float, label: str) -> str:
    if any(k in label for k in ("오버", "언더", "양팀득점", "BTTS")):
        return "GOALS" if ("오버" in label or "양팀득점" in label) else "BALANCED"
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

        count = 0
        for ev in events[:15]:
            ev_id = ev.get("id", "")
            home = ev.get("home_team", "Home")
            away = ev.get("away_team", "Away")
            date_label, kickoff, _ = to_kst_labels(ev.get("commence_time", ""))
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
                count += 1
        if count:
            print(f"[OddsAPI] {league_name}: {count}경기")
    return matches


def fetch_from_api_football(api_key: str) -> list[dict]:
    allowed = {
        39: "EPL", 40: "EFL 챔피언십",
        140: "라리가", 141: "라리가2",
        135: "세리에A", 136: "세리에B",
        78: "분데스리가", 79: "분데스리가2",
        61: "리그1", 62: "리그2",
        94: "포르투갈", 203: "튀르키예",
        88: "네덜란드", 144: "벨기에", 179: "스코틀랜드",
        2: "UCL", 3: "UEL", 848: "UECL",
        307: "사우디", 292: "K리그1",
    }
    matches = []
    seen = set()
    now_kst = datetime.now(KST)
    for offset in range(3):
        day_str = (now_kst + timedelta(days=offset)).strftime("%Y-%m-%d")
        url = f"https://v3.football.api-sports.io/fixtures?date={day_str}&timezone=Asia/Seoul"
        try:
            data = http_get_json(url, headers={"x-apisports-key": api_key})
        except Exception as e:
            print(f"[API-Football] {day_str} skip: {e}", file=sys.stderr)
            continue

        day_count = 0
        for item in data.get("response", []):
            lid = item.get("league", {}).get("id")
            if lid not in allowed:
                continue
            fx = item.get("fixture", {})
            fid = str(fx.get("id", ""))
            if not fid or fid in seen:
                continue
            seen.add(fid)
            teams = item.get("teams", {})
            home = teams.get("home", {}).get("name", "Home")
            away = teams.get("away", {}).get("name", "Away")
            date_label, kickoff, _ = to_kst_labels(fx.get("date", ""))
            matches.append({
                "id": f"af-{fid}",
                "league": allowed[lid],
                "dateLabel": date_label,
                "kickoff": kickoff,
                "homeTeam": home,
                "awayTeam": away,
                "summary": f"{allowed[lid]} 일정 수집 (배당은 앱에서 수정/추가 가능)",
                "picks": [
                    {"id": f"p-af-{fid}-1", "label": f"{home} 승", "odds": 1.95, "style": "BALANCED", "note": "기본 홈 기준값(편집 권장)", "risk": "실배당 확인 필요"},
                    {"id": f"p-af-{fid}-2", "label": "오버 2.5", "odds": 1.85, "style": "GOALS", "note": "기본 다득점 기준값(편집 권장)", "risk": "실배당 확인 필요"},
                    {"id": f"p-af-{fid}-3", "label": f"{away} 승", "odds": 3.10, "style": "HIGH_VALUE", "note": "기본 원정 기준값(편집 권장)", "risk": "실배당 확인 필요"},
                ],
            })
            day_count += 1
        print(f"[API-Football] {day_str}: {day_count}경기")
    return matches[:120]


def _extract_espn_picks(ev_id: str, home: str, away: str, comp: dict) -> tuple[list[dict], bool]:
    picks: list[dict] = []
    has_real_odds = False
    odds_list = comp.get("odds") or []
    if odds_list and isinstance(odds_list[0], dict):
        o0 = odds_list[0]
        provider = (o0.get("provider") or {}).get("name", "ESPN")
        home_ml = american_to_decimal((o0.get("homeTeamOdds") or {}).get("moneyLine"))
        away_ml = american_to_decimal((o0.get("awayTeamOdds") or {}).get("moneyLine"))
        draw_ml = american_to_decimal((o0.get("drawOdds") or {}).get("moneyLine"))
        ou_line = o0.get("overUnder")

        if home_ml and home_ml > 1.01:
            lbl = f"{home} 승"
            picks.append({"id": f"p-es-{ev_id}-h", "label": lbl, "odds": home_ml, "style": classify_style(home_ml, lbl), "note": f"{provider} 공개 배당", "risk": "라인업 확정 후 변동 가능"})
            has_real_odds = True
        if draw_ml and draw_ml > 1.01:
            picks.append({"id": f"p-es-{ev_id}-d", "label": "무", "odds": draw_ml, "style": "HIGH_VALUE", "note": f"{provider} 공개 배당", "risk": "접전 변수 주의"})
            has_real_odds = True
        if away_ml and away_ml > 1.01:
            lbl = f"{away} 승"
            picks.append({"id": f"p-es-{ev_id}-a", "label": lbl, "odds": away_ml, "style": classify_style(away_ml, lbl), "note": f"{provider} 공개 배당", "risk": "원정 변수 주의"})
            has_real_odds = True
        if ou_line:
            picks.append({"id": f"p-es-{ev_id}-o", "label": f"오버 {ou_line}", "odds": 1.85, "style": "GOALS", "note": f"{provider} 기준점 {ou_line}골", "risk": "기준 배당 참고용(직접 편집 가능)"})
            picks.append({"id": f"p-es-{ev_id}-u", "label": f"언더 {ou_line}", "odds": 1.92, "style": "BALANCED", "note": f"{provider} 기준점 {ou_line}골", "risk": "기준 배당 참고용(직접 편집 가능)"})

    if not picks:
        picks = [
            {"id": f"p-es-{ev_id}-1", "label": f"{home} 승", "odds": 1.90, "style": "BALANCED", "note": "공개 일정 기본값(편집 가능)", "risk": "실제 배당 확인 권장"},
            {"id": f"p-es-{ev_id}-2", "label": "오버 2.5", "odds": 1.85, "style": "GOALS", "note": "공개 일정 기본값(편집 가능)", "risk": "실제 배당 확인 권장"},
            {"id": f"p-es-{ev_id}-3", "label": "양팀득점 Yes", "odds": 1.75, "style": "GOALS", "note": "공개 일정 기본값(편집 가능)", "risk": "실제 배당 확인 권장"},
            {"id": f"p-es-{ev_id}-4", "label": f"{away} X2", "odds": 1.95, "style": "HIGH_VALUE", "note": "공개 일정 기본값(편집 가능)", "risk": "실제 배당 확인 권장"},
        ]
    return picks[:6], has_real_odds


def _fetch_one_espn(slug: str, league_name: str, yyyymmdd: str) -> tuple[str, str, list[dict]]:
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={yyyymmdd}"
    try:
        data = http_get_json(url, timeout=10)
    except Exception as e:
        print(f"[ESPN] {league_name} ({yyyymmdd}) skip: {e}", file=sys.stderr)
        return league_name, yyyymmdd, []

    out: list[dict] = []
    for ev in (data.get("events") or []):
        comp = (ev.get("competitions") or [{}])[0]
        status_type = ((comp.get("status") or {}).get("type") or {})
        if status_type.get("completed") is True:
            continue

        competitors = comp.get("competitors") or []
        if len(competitors) < 2:
            continue
        home_obj = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
        away_obj = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
        home = home_obj.get("team", {}).get("shortDisplayName") or home_obj.get("team", {}).get("displayName", "Home")
        away = away_obj.get("team", {}).get("shortDisplayName") or away_obj.get("team", {}).get("displayName", "Away")
        date_label, kickoff, kst_date = to_kst_labels(ev.get("date", ""))
        ev_id = str(ev.get("id", ""))
        if not ev_id:
            continue

        picks, has_real_odds = _extract_espn_picks(ev_id, home, away, comp)
        summary = f"{league_name} ESPN 공개 배당 연동" if has_real_odds else f"{league_name} ESPN 공개 일정 (배당은 앱에서 수정 가능)"
        out.append({
            "id": f"espn-{slug.replace('.', '')}-{ev_id}",
            "league": league_name,
            "dateLabel": date_label,
            "kickoff": kickoff,
            "homeTeam": home,
            "awayTeam": away,
            "summary": summary,
            "picks": picks,
            "_sortKey": (kst_date, kickoff, league_name, home),
        })
    return league_name, yyyymmdd, out


def fetch_from_espn(days_ahead: int = 4) -> list[dict]:
    now_kst = datetime.now(KST)
    dates = [(now_kst + timedelta(days=i)).strftime("%Y%m%d") for i in range(days_ahead)]
    tasks = [(slug, name, d) for slug, name in ESPN_LEAGUES for d in dates]

    by_id: dict[str, dict] = {}
    league_counts: dict[str, int] = {}
    date_counts: dict[str, int] = {}

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(_fetch_one_espn, slug, name, d) for slug, name, d in tasks]
        for fut in as_completed(futures):
            league_name, yyyymmdd, items = fut.result()
            for it in items:
                mid = it["id"]
                if mid not in by_id:
                    by_id[mid] = it
                    league_counts[league_name] = league_counts.get(league_name, 0) + 1
                    date_counts[yyyymmdd] = date_counts.get(yyyymmdd, 0) + 1

    print("=== ESPN 날짜별 수집 현황 ===")
    for d in sorted(dates):
        print(f"  - {d}: {date_counts.get(d, 0)}경기")
    print("=== ESPN 리그별 수집 현황 ===")
    for lg, cnt in sorted(league_counts.items(), key=lambda x: -x[1]):
        print(f"  - {lg}: {cnt}경기")

    sorted_matches = sorted(by_id.values(), key=lambda m: m.pop("_sortKey", ("", "", "", "")))
    return sorted_matches[:150]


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
            matches = fetch_from_espn(days_ahead=4)
            if matches:
                source = "espn-public"
        except Exception as e:
            print(f"[ESPN] failed: {e}", file=sys.stderr)

    if not matches:
        if OUT_PATH.exists():
            print("원격 소스가 모두 0건/실패하여 기존 data/matches.json을 유지합니다.")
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
