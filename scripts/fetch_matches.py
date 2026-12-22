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

# 무료 한도 절약 설정
# - API-Football: 일정(2회) + 예측(최대 60회) = 하루 62회 (일 100회 한도 내 여유 확보)
# - The Odds API: 12리그 × 2마켓 = 1회 실행당 24크레딧 (h2h만 쓰면 12크레딧으로 절반 절약)
MAX_AF_PREDICTIONS = 60
WINDOW_HOURS = 24

ODDS_MARKETS = "h2h,totals"  # 크레딧 절반으로 아끼려면 "h2h"

ODDS_API_LEAGUES = [
    ("soccer_epl", "EPL"),
    ("soccer_efl_champ", "EFL 챔피언십"),
    ("soccer_spain_la_liga", "라리가"),
    ("soccer_italy_serie_a", "세리에A"),
    ("soccer_germany_bundesliga", "분데스리가"),
    ("soccer_france_ligue_one", "리그1"),
    ("soccer_portugal_primeira_liga", "포르투갈"),
    ("soccer_turkey_super_league", "튀르키예"),
    ("soccer_netherlands_eredivisie", "네덜란드"),
    ("soccer_belgium_first_div", "벨기에"),
    ("soccer_uefa_champs_league", "UCL"),
    ("soccer_uefa_europa_league", "UEL"),
]

ALLOWED_AF_LEAGUES = {
    39: "EPL", 40: "EFL 챔피언십",
    140: "라리가", 141: "라리가2",
    135: "세리에A", 136: "세리에B",
    78: "분데스리가", 79: "분데스리가2",
    61: "리그1", 62: "리그2",
    94: "포르투갈", 203: "튀르키예",
    88: "네덜란드", 144: "벨기에", 179: "스코틀랜드",
    197: "그리스", 2: "UCL", 3: "UEL", 848: "UECL",
    307: "사우디", 292: "K리그1", 98: "J1리그",
}

NOISE_TOKENS = {
    "fc", "cf", "sc", "ac", "as", "sv", "vfb", "vfl", "tsg", "rc", "cd",
    "ud", "sd", "ss", "us", "afc", "cfc", "fk", "sk", "bc", "de", "la",
    "the", "club", "calcio", "sporting", "athletic",
}


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15):
    req = urllib.request.Request(
        url,
        headers=headers or {"User-Agent": "SportsPickPro-Bot/2.4", "Accept": "application/json"},
    )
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


def fetch_from_odds_api(api_key: str) -> list[dict]:
    matches: list[dict] = []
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

        count = 0
        for ev in events:
            ev_id = ev.get("id", "")
            home = ev.get("home_team", "Home")
            away = ev.get("away_team", "Away")
            date_label, kickoff = to_kst_labels(ev.get("commence_time", ""))
            commence = ev.get("commence_time", "")
            try:
                dt_kst = datetime.fromisoformat(commence.replace("Z", "+00:00")).astimezone(KST)
                now_kst = datetime.now(KST)
                if dt_kst < now_kst - timedelta(minutes=15) or dt_kst > now_kst + timedelta(hours=WINDOW_HOURS):
                    continue
            except Exception:
                pass
            picks = []
            bookmakers = ev.get("bookmakers") or []
            bm_title = bookmakers[0].get("title", "OddsAPI") if bookmakers else "OddsAPI"
            if bookmakers:
                for mkt in bookmakers[0].get("markets") or []:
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
                                "note": f"{bm_title} 실제 배당",
                                "risk": "라인업·부상 뉴스에 따라 변동 가능",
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
                                "note": f"{bm_title} 기준점 {pt}골 배당",
                                "risk": "초반 선제골 타이밍 주의",
                            })
            if picks:
                matches.append({
                    "id": f"odds-{ev_id[:10]}",
                    "league": league_name,
                    "dateLabel": date_label,
                    "kickoff": kickoff,
                    "homeTeam": home,
                    "awayTeam": away,
                    "summary": f"{league_name} · {bm_title} 실제 배당",
                    "picks": picks[:6],
                })
                count += 1
        if count:
            print(f"[OddsAPI] {league_name}: {count}경기")
    return matches


def _af_get(path: str, api_key: str, req_count: list[int]) -> dict:
    # 분당 10회 제한 준수 (9회마다 61초 대기)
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


def fetch_af_fixtures(api_key: str, req_count: list[int], days: int = 3) -> list[dict]:
    now_kst = datetime.now(KST)
    out: list[dict] = []
    seen = set()
    for offset in range(days):
        day_str = (now_kst + timedelta(days=offset)).strftime("%Y-%m-%d")
        data = _af_get(f"/fixtures?date={day_str}&timezone=Asia/Seoul", api_key, req_count)
        for item in data.get("response") or []:
            lid = (item.get("league") or {}).get("id")
            if lid not in ALLOWED_AF_LEAGUES:
                continue
            fx = item.get("fixture") or {}
            if ((fx.get("status") or {}).get("short") or "") not in ("NS", "TBD"):
                continue
            fid = str(fx.get("id", ""))
            if not fid or fid in seen:
                continue
            seen.add(fid)
            teams = item.get("teams") or {}
            date_label, kickoff = to_kst_labels(fx.get("date", ""))
            out.append({
                "fid": fid,
                "league": ALLOWED_AF_LEAGUES[lid],
                "home": (teams.get("home") or {}).get("name", "Home"),
                "away": (teams.get("away") or {}).get("name", "Away"),
                "dateLabel": date_label,
                "kickoff": kickoff,
            })
    print(f"[API-Football] 일정 {len(out)}경기 수집 (요청 {req_count[0]}회)")
    return out


def enrich_with_af_predictions(matches: list[dict], api_key: str) -> int:
    req_count = [0]
    fixtures = fetch_af_fixtures(api_key, req_count, days=2)
    matched_count = 0
    for m in matches:
        if matched_count >= MAX_AF_PREDICTIONS:
            break
        hit = next((f for f in fixtures if teams_match(m["homeTeam"], m["awayTeam"], f["home"], f["away"])), None)
        if not hit:
            continue
        try:
            pred_data = _af_get(f"/predictions?fixture={hit['fid']}", api_key, req_count)
            pred_summary, advice = _parse_af_prediction(pred_data)
            if pred_summary:
                m["summary"] = f"{m['league']} · {pred_summary}" + (f" ({advice})" if advice else "")
                if advice and m.get("picks"):
                    m["picks"][0]["note"] = f"{advice} | {m['picks'][0]['note']}"
                matched_count += 1
        except Exception as e:
            print(f"[API-Football] predictions {hit['fid']} skip: {e}", file=sys.stderr)
    print(f"[Combined] 예측 매칭 {matched_count}/{len(matches)}경기 (API-Football 총 요청 {req_count[0]}회)")
    return matched_count


def main() -> int:
    odds_key = os.environ.get("THE_ODDS_API_KEY", "").strip()
    af_key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    matches: list[dict] = []
    source = "fallback-existing"

    # 1) 배당은 The Odds API에서 리그당 1회씩 대량 수집
    if odds_key:
        try:
            matches = fetch_from_odds_api(odds_key)
            if matches:
                source = "the-odds-api"
        except Exception as e:
            print(f"[OddsAPI] failed: {e}", file=sys.stderr)

    # 2) API-Football 한도는 전부 경기 예측(/predictions)에만 집중
    if matches and af_key:
        try:
            cnt = enrich_with_af_predictions(matches, af_key)
            if cnt > 0:
                source = "combined-odds-af"
        except Exception as e:
            print(f"[API-Football enrich] failed: {e}", file=sys.stderr)
    elif not matches and af_key:
        # The Odds API 키가 없거나 실패 시 API-Football 단독 폴백
        try:
            req_count = [0]
            fixtures = fetch_af_fixtures(af_key, req_count, days=2)[:MAX_AF_PREDICTIONS]
            for f in fixtures:
                pred_summary, advice = "", ""
                try:
                    pred_data = _af_get(f"/predictions?fixture={f['fid']}", af_key, req_count)
                    pred_summary, advice = _parse_af_prediction(pred_data)
                except Exception:
                    pass
                matches.append({
                    "id": f"af-{f['fid']}",
                    "league": f["league"],
                    "dateLabel": f["dateLabel"],
                    "kickoff": f["kickoff"],
                    "homeTeam": f["home"],
                    "awayTeam": f["away"],
                    "summary": f"{f['league']} · {pred_summary}" if pred_summary else f"{f['league']} 일정",
                    "picks": [
                        {"id": f"p-af-{f['fid']}-1", "label": f"{f['home']} 승", "odds": 1.95, "style": "BALANCED", "note": advice or "기본값(편집 가능)", "risk": "실배당 확인 권장"},
                        {"id": f"p-af-{f['fid']}-2", "label": "오버 2.5", "odds": 1.85, "style": "GOALS", "note": "기본값(편집 가능)", "risk": "실배당 확인 권장"},
                    ],
                })
            if matches:
                source = "api-football-pred"
        except Exception as e:
            print(f"[API-Football fallback] failed: {e}", file=sys.stderr)

    if not matches:
        if OUT_PATH.exists():
            print("원격 소스가 모두 0건/실패하여 기존 data/matches.json을 유지합니다.")
            existing = json.loads(OUT_PATH.read_text(encoding="utf-8"))
            existing["updatedAt"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
            OUT_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            return 0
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
