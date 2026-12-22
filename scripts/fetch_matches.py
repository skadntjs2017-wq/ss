#!/usr/bin/env python3
from __future__ import annotations

import json
import math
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
SCORECARD_PATH = ROOT / "data" / "scorecard.json"
KST = timezone(timedelta(hours=9))

# 100% 무료 장기 유지 설정
WINDOW_HOURS = 24          # 앞으로 24시간(하루치) 경기만 표시
MAX_TOTAL_MATCHES = 120    # 전 세계 일정 최대 표시 수
MAX_AF_PREDICTIONS = 55    # 어제결과(1) + 오늘내일일정(2) + 예측(55) = 일 58/100회
MIN_PICK_ODDS = 1.15       # 극정배(1.15 미만) 실제 배당 픽 자동 제외
ODDS_MARKETS = "h2h"       # 8리그 × 1마켓 = 1회 8크레딧 (월 240/500 무료)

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
        headers=headers or {"User-Agent": "SportsPickPro-Bot/3.1", "Accept": "application/json"},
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


def parse_pct(val: object) -> float:
    try:
        return float(str(val).replace("%", "").strip()) / 100.0
    except Exception:
        return 0.0


def parse_float(val: object, default: float = 0.0) -> float:
    try:
        return float(str(val).strip())
    except Exception:
        return default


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


def _poisson_pmf(lam: float, k: int) -> float:
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


def poisson_probs(lam_home: float, lam_away: float, max_goals: int = 6) -> tuple[float, float, float]:
    lam_h = max(0.25, min(4.2, lam_home))
    lam_a = max(0.25, min(4.2, lam_away))
    ph = pd = pa = 0.0
    for gh in range(max_goals + 1):
        p_gh = _poisson_pmf(lam_h, gh)
        for ga in range(max_goals + 1):
            p = p_gh * _poisson_pmf(lam_a, ga)
            if gh > ga:
                ph += p
            elif gh == ga:
                pd += p
            else:
                pa += p
    s = ph + pd + pa or 1.0
    return ph / s, pd / s, pa / s


def normalize_triplet(h: float, d: float, a: float) -> tuple[float, float, float]:
    s = h + d + a
    if s <= 0:
        return 0.40, 0.28, 0.32
    return h / s, d / s, a / s


def best_side(probs: tuple[float, float, float]) -> str:
    h, d, a = probs
    if h >= a and h >= d:
        return "home"
    if a >= h and a >= d:
        return "away"
    return "draw"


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


def _calc_stats(entries: list[dict]) -> dict:
    settled = [e for e in entries if e.get("status") in ("WIN", "LOSS")]
    wins = sum(1 for e in settled if e.get("status") == "WIN")
    total = len(settled)
    profit = sum((float(e.get("odds", 1.0)) - 1.0) if e.get("status") == "WIN" else -1.0 for e in settled)
    return {
        "total": total,
        "wins": wins,
        "hitRate": round((wins / total) * 100, 1) if total else 0.0,
        "roi": round((profit / total) * 100, 1) if total else 0.0,
    }


def load_and_grade_scorecard(api_key: str, req_count: list[int], now_kst: datetime) -> dict:
    if SCORECARD_PATH.exists():
        try:
            card = json.loads(SCORECARD_PATH.read_text(encoding="utf-8"))
        except Exception:
            card = {"updatedAt": "", "summary": {}, "records": []}
    else:
        card = {"updatedAt": "", "summary": {}, "records": []}

    records: list[dict] = card.get("records") or []
    pending_ids = {str(r.get("fixtureId")) for r in records if r.get("status") == "PENDING" and r.get("fixtureId")}

    if pending_ids:
        finished: dict[str, str] = {}
        for day_back in (1, 0):
            day_str = (now_kst - timedelta(days=day_back)).strftime("%Y-%m-%d")
            try:
                data = _af_get(f"/fixtures?date={day_str}&timezone=Asia/Seoul", api_key, req_count)
                for item in data.get("response") or []:
                    fx = item.get("fixture") or {}
                    fid = str(fx.get("id", ""))
                    if fid not in pending_ids:
                        continue
                    short = ((fx.get("status") or {}).get("short") or "")
                    if short not in ("FT", "AET", "PEN"):
                        continue
                    goals = item.get("goals") or {}
                    gh, ga = goals.get("home"), goals.get("away")
                    if gh is None or ga is None:
                        continue
                    finished[fid] = "home" if gh > ga else ("away" if ga > gh else "draw")
            except Exception as e:
                print(f"[Scorecard] {day_str} check skip: {e}", file=sys.stderr)

        graded_now = 0
        for r in records:
            if r.get("status") == "PENDING" and str(r.get("fixtureId")) in finished:
                outcome = finished[str(r.get("fixtureId"))]
                r["actual"] = outcome
                r["status"] = "WIN" if r.get("side") == outcome else "LOSS"
                graded_now += 1
        if graded_now:
            print(f"[Scorecard] 신규 채점 완료: {graded_now}경기")

    card["updatedAt"] = now_kst.strftime("%Y-%m-%d %H:%M KST")
    card["summary"] = {
        "all": _calc_stats(records),
        "value": _calc_stats([r for r in records if r.get("tag") == "★가치"]),
        "consensus4": _calc_stats([r for r in records if r.get("agree") == 4]),
    }
    card["records"] = records[-400:]
    s_all = card["summary"]["all"]
    s_val = card["summary"]["value"]
    print(f"[Scorecard] 누적 전체 {s_all['wins']}/{s_all['total']} ({s_all['hitRate']}%, ROI {s_all['roi']}%) | ★가치 {s_val['wins']}/{s_val['total']} ({s_val['hitRate']}%, ROI {s_val['roi']}%)")
    return card


def _parse_af_models(pred_data: dict) -> dict:
    resp = pred_data.get("response") or []
    if not resp:
        return {}
    item = resp[0]
    pred = item.get("predictions") or {}
    pct = pred.get("percent") or {}
    advice = (pred.get("advice") or "").strip()

    m_af = normalize_triplet(
        parse_pct(pct.get("home")),
        parse_pct(pct.get("draw")),
        parse_pct(pct.get("away")),
    )

    teams = item.get("teams") or {}
    h_l5 = ((teams.get("home") or {}).get("last_5") or {}).get("goals") or {}
    a_l5 = ((teams.get("away") or {}).get("last_5") or {}).get("goals") or {}
    h_for = parse_float((h_l5.get("for") or {}).get("average"), 1.35)
    h_agt = parse_float((h_l5.get("against") or {}).get("average"), 1.25)
    a_for = parse_float((a_l5.get("for") or {}).get("average"), 1.15)
    a_agt = parse_float((a_l5.get("against") or {}).get("average"), 1.35)
    lam_h = (h_for + a_agt) / 2.0 + 0.18
    lam_a = (a_for + h_agt) / 2.0
    m_poisson = poisson_probs(lam_h, lam_a)

    comp = item.get("comparison") or {}
    tot = comp.get("total") or {}
    ch = parse_pct(tot.get("home"))
    ca = parse_pct(tot.get("away"))
    if ch + ca > 0:
        rh = ch / (ch + ca)
        ra = ca / (ch + ca)
        draw_p = max(0.16, 0.30 - abs(rh - ra) * 0.35)
        rem = 1.0 - draw_p
        m_elo = normalize_triplet(rem * rh, draw_p, rem * ra)
    else:
        m_elo = m_af

    return {
        "m_af": m_af,
        "m_poisson": m_poisson,
        "m_elo": m_elo,
        "lam_h": round(lam_h, 2),
        "lam_a": round(lam_a, 2),
        "advice": advice,
    }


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
            by_side: dict[str, float] = {}
            for mkt in bms[0].get("markets") or []:
                if mkt.get("key") == "h2h":
                    for o in mkt.get("outcomes") or []:
                        price = float(o.get("price", 0))
                        if price <= 1.01:
                            continue
                        name = o.get("name", "")
                        if name == home:
                            by_side["home"] = round(price, 2)
                        elif name == away:
                            by_side["away"] = round(price, 2)
                        else:
                            by_side["draw"] = round(price, 2)
            if by_side:
                pool.append({"league": league_name, "home": home, "away": away, "bm": bm_title, "odds": by_side})
    print(f"[OddsAPI] 24시간 내 실제 배당 확보: {len(pool)}경기")
    return pool


def build_ensemble_pick(fid: str, league_name: str, home: str, away: str, odds_hit: dict | None, models: dict) -> tuple[dict | None, str, float, dict | None]:
    odds_map = odds_hit["odds"] if odds_hit else {}
    bm = odds_hit["bm"] if odds_hit else "기본값"

    m_mkt = None
    if odds_map.get("home") and odds_map.get("draw") and odds_map.get("away"):
        m_mkt = normalize_triplet(1.0 / odds_map["home"], 1.0 / odds_map["draw"], 1.0 / odds_map["away"])

    if models:
        m_af, m_poi, m_elo = models["m_af"], models["m_poisson"], models["m_elo"]
        if m_mkt:
            ens = normalize_triplet(
                0.30 * m_af[0] + 0.25 * m_poi[0] + 0.20 * m_elo[0] + 0.25 * m_mkt[0],
                0.30 * m_af[1] + 0.25 * m_poi[1] + 0.20 * m_elo[1] + 0.25 * m_mkt[1],
                0.30 * m_af[2] + 0.25 * m_poi[2] + 0.20 * m_elo[2] + 0.25 * m_mkt[2],
            )
            votes = [best_side(m_af), best_side(m_poi), best_side(m_elo), best_side(m_mkt)]
            total_models = 4
        else:
            ens = normalize_triplet(
                0.40 * m_af[0] + 0.35 * m_poi[0] + 0.25 * m_elo[0],
                0.40 * m_af[1] + 0.35 * m_poi[1] + 0.25 * m_elo[1],
                0.40 * m_af[2] + 0.35 * m_poi[2] + 0.25 * m_elo[2],
            )
            votes = [best_side(m_af), best_side(m_poi), best_side(m_elo)]
            total_models = 3

        side = best_side(ens)
        agree = votes.count(side)
        side_idx = {"home": 0, "draw": 1, "away": 2}[side]
        ens_prob = ens[side_idx]
        odd = odds_map.get(side)

        # 극정배(1.15 미만) 자동 제외
        if odd is not None and odd < MIN_PICK_ODDS:
            return None, "", 0.0, None

        label_base = f"{home} 승" if side == "home" else (f"{away} 승" if side == "away" else "무")
        if odd:
            ev = (ens_prob * odd) - 1.0
            ev_txt = f"EV {ev*100:+.1f}%"
            note = f"{agree}/{total_models} 모델 일치 | 합의 {ens_prob*100:.0f}% | {ev_txt} ({bm})"
            final_odd = odd
        else:
            ev = -0.5
            ev_txt = "실배당 미연동"
            note = f"{agree}/{total_models} 모델 일치 | 합의 {ens_prob*100:.0f}% | 기본값(실배당 수정 권장)"
            final_odd = 1.95 if side != "draw" else 3.30

        rank_score = (10.0 if odd else 0.0) + agree * 2.0 + (ev * 10.0 if odd else ens_prob)
        tag = "★가치" if (odd and ev >= 0.03 and agree >= 3) else "★추천"
        pick = {
            "id": f"p-af-{fid}-ens",
            "label": f"{tag} {label_base}",
            "odds": final_odd,
            "style": "HIGH_VALUE" if final_odd >= 2.35 else "BALANCED",
            "note": note,
            "risk": "단일 방향 픽(양방·극정배 제외) · 라인업 변동 주의",
        }
        summary = (
            f"{league_name} · 앙상블 {round(ens[0]*100)}%/{round(ens[1]*100)}%/{round(ens[2]*100)}% "
            f"| {agree}/{total_models}일치 | {ev_txt} | 푸아송 λ {models['lam_h']}:{models['lam_a']}"
        )
        track = {
            "fixtureId": fid,
            "league": league_name,
            "home": home,
            "away": away,
            "side": side,
            "odds": final_odd,
            "hasRealOdds": bool(odd),
            "agree": agree,
            "totalModels": total_models,
            "tag": tag,
            "status": "PENDING",
        } if odd else None
        return pick, summary, rank_score, track

    if odds_map:
        best_s, best_odd = min(odds_map.items(), key=lambda x: x[1])
        if best_odd < MIN_PICK_ODDS:
            return None, "", 0.0, None
        label_base = f"{home} 승" if best_s == "home" else (f"{away} 승" if best_s == "away" else "무")
        pick = {
            "id": f"p-af-{fid}-fav",
            "label": f"★배당우세 {label_base}",
            "odds": best_odd,
            "style": "BALANCED",
            "note": f"{bm} 실제 배당 (정배 단일 픽)",
            "risk": "AI 예측 미수집 경기",
        }
        return pick, f"{league_name} · {bm} 실제 배당 (단일 정배)", 1.0, None

    pick = {
        "id": f"p-af-{fid}-def",
        "label": f"{home} 승",
        "odds": 1.95,
        "style": "BALANCED",
        "note": "전 세계 일정 기본값(직접 수정 가능)",
        "risk": "실배당 확인 권장",
    }
    return pick, f"{league_name} · 전 세계 일정 (배당 편집 가능)", 0.0, None


def main() -> int:
    af_key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    odds_key = os.environ.get("THE_ODDS_API_KEY", "").strip()
    if not af_key:
        print("API_FOOTBALL_KEY가 필요합니다.", file=sys.stderr)
        return 1

    now_kst = datetime.now(KST)
    req_count = [0]

    # 1) 어제 추천 픽 자동 채점 (성적표 갱신)
    scorecard = load_and_grade_scorecard(af_key, req_count, now_kst)
    existing_fids = {str(r.get("fixtureId")) for r in (scorecard.get("records") or [])}

    # 2) 핵심 리그 실제 배당 (The Odds API, 8크레딧)
    odds_pool = fetch_odds_pool(odds_key) if odds_key else []

    # 3) 전 세계 하루치 일정 (API-Football, 2회 호출)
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
            prio = PRIORITY_LEAGUES[lid][0] if lid in PRIORITY_LEAGUES else 3
            candidates.append((prio, dt, item))

    candidates.sort(key=lambda x: (x[0], x[1]))
    selected = candidates[:MAX_TOTAL_MATCHES]
    print(f"[API-Football] 전 세계 24시간 후보 {len(candidates)}경기 중 상위 {len(selected)}경기 선택")

    ranked_matches: list[tuple[float, dict]] = []
    pred_count = 0
    odds_matched = 0
    value_count = 0
    skipped_low = 0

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

        odds_hit = next((o for o in odds_pool if teams_match(home, away, o["home"], o["away"])), None)
        if odds_hit:
            odds_matched += 1

        models: dict = {}
        if pred_count < MAX_AF_PREDICTIONS:
            try:
                pred_data = _af_get(f"/predictions?fixture={fid}", af_key, req_count)
                models = _parse_af_models(pred_data)
                if models:
                    pred_count += 1
            except Exception as e:
                print(f"[API-Football] pred {fid} skip: {e}", file=sys.stderr)

        pick, summary, rank_score, track = build_ensemble_pick(fid, league_name, home, away, odds_hit, models)
        if pick is None:
            skipped_low += 1
            continue

        if pick["label"].startswith("★가치"):
            value_count += 1
        if track and fid not in existing_fids:
            track["date"] = now_kst.strftime("%Y-%m-%d")
            scorecard["records"].append(track)
            existing_fids.add(fid)

        ranked_matches.append((rank_score, {
            "id": f"af-{fid}",
            "league": league_name,
            "dateLabel": date_label,
            "kickoff": kickoff,
            "homeTeam": home,
            "awayTeam": away,
            "summary": summary,
            "picks": [pick],
        }))

    ranked_matches.sort(key=lambda x: -x[0])
    matches = [m for _, m in ranked_matches]
    if not matches:
        print("수집 0경기(일일 한도 등) - 기존 data/matches.json 유지")
        return 0
    

    print(f"[Ensemble v3.1] 총 {len(matches)}경기 | 배당매칭 {odds_matched} | 예측 {pred_count} | ★가치픽 {value_count} | 극정배제외 {skipped_low} | AF 호출 {req_count[0]}회")
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        json.dumps({
            "updatedAt": now_kst.strftime("%Y-%m-%d %H:%M KST"),
            "source": "ensemble-v3.1-final",
            "matchCount": len(matches),
            "matches": matches,
        }, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    SCORECARD_PATH.write_text(json.dumps(scorecard, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
