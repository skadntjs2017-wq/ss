#!/usr/bin/env python3
"""
SportsPickPro 무료 서버 경기/배당 자동 수집 스크립트 (v6.0 LiveMan-Only / Playwright)

특징:
- API 키 0개, 외부 크레딧 0원 (The Odds API / API-Football / LiveScore 완전 제거)
- Playwright Headless Chromium으로 liveman.co.kr/livesports/odd_live.php 렌더링
  (실패 시 liveman.net 미러 자동 시도)
- 메인 페이지 + 모든 자식 iframe(page.frames, 예: odso-6.php)을 전수 검사
- 커뮤니티/게시판 노이즈('등록일', '자기소개', '전체게시물', '머니흐름 최근글', '댓글' 등) 필터링
- WINDOW_HOURS = 24, MAX_TOTAL_MATCHES = 150, MIN_PICK_ODDS = 1.50, 경기당 1픽(양방금지)
- 0건 파싱 시 기존 data/matches.json 보존 (exit 0) + [LiveMan-FrameDebug] 1줄 진단 출력
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "matches.json"

KST = timezone(timedelta(hours=9))
UTC = timezone.utc

# 핵심 설정 (v6.0 LiveMan-Only)
WINDOW_HOURS = 24
MAX_TOTAL_MATCHES = 150
MIN_PICK_ODDS = 1.50
SOURCE_TAG = "liveman-playwright-v6"

LIVEMAN_URLS = [
    "https://liveman.co.kr/livesports/odd_live.php",
    "https://liveman.net/livesports/odd_live.php",
]

DESKTOP_CHROME_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

# 커뮤니티/게시판/로그인 노이즈 차단 키워드
FORUM_NOISE_KEYWORDS = (
    "등록일",
    "자기소개",
    "전체게시물",
    "머니흐름 최근글",
    "댓글",
    "보증업체",
    "먹튀",
    "슬롯",
    "최근글",
    "분석글",
    "아이디 필수",
    "비밀번호 필수",
    "자동로그인",
    "회원가입",
    "정보찾기",
    "공지사항",
    "제휴문의",
    "1:1문의",
    "자유게시판",
    "잡담게시판",
    "후방움짤",
    "안구정화",
    "꽁머니",
)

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

_DATE_FULL_RE = re.compile(r"(20\d{2})년\s*(\d{1,2})월\s*(\d{1,2})일")
_DATE_MD_RE = re.compile(r"(\d{1,2})월\s*(\d{1,2})일\s*\([월화수목금토일]\)")
_TIME_TOKEN_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
_NUM_TOKEN_RE = re.compile(r"^\d+(?:\.\d{1,2})?$")
_OU_LINE_RE = re.compile(r"^\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)?$")
_ROW_PREFIX_RE = re.compile(r"^(?P<league>.+?)\s+(?P<hour>[01]?\d|2[0-3]):(?P<minute>[0-5]\d)\s+(?P<rest>.+)$")


# ---------------------------------------------------------------------------
# 공통 유틸
# ---------------------------------------------------------------------------

def to_kst_labels(dt_utc: datetime) -> tuple[str, str]:
    dt_kst = dt_utc.astimezone(KST)
    h = dt_kst.hour
    period = "새벽" if h < 8 else ("오전" if h < 12 else ("오후" if h < 18 else "밤"))
    return f"{dt_kst.strftime('%Y-%m-%d')} {period}", dt_kst.strftime("%H:%M")


def normalize_team_name(name: str) -> str:
    s = (name or "").lower().strip()
    s = re.sub(r"[^a-z0-9가-힣\s]", " ", s)
    tokens = [t for t in s.split() if t and t not in TEAM_STOPWORDS]
    if not tokens:
        tokens = [t for t in s.split() if t]
    return " ".join(tokens)


def detect_category_tags(league_name: str, home: str = "", away: str = "") -> list[str]:
    text = league_name.lower()
    combined = f"{text} {home.lower()} {away.lower()}"
    tags: list[str] = []
    if any(k in text for k in CUP_KEYWORDS):
        tags.append("[컵/로테이션주의]")
    if any(k in combined for k in YOUTH_KEYWORDS) or re.search(r"\b(u[- ]?(1[5-9]|2[0-3])|yl)\b", combined):
        tags.append("[유스]")
    if (
        any(k in text for k in WOMEN_KEYWORDS)
        or re.search(r"\b(w|women)\b", home.lower())
        or home.lower().endswith(" w")
        or away.lower().endswith(" w")
    ):
        tags.append("[여자]")
    if (
        any(k in combined for k in RESERVE_KEYWORDS)
        or re.search(r"\b(ii|iii|b)\s*$", home.lower().strip())
        or re.search(r"\b(ii|iii|b)\s*$", away.lower().strip())
    ):
        tags.append("[리저브]")
    return tags


def classify_style(odds: float) -> str:
    return "HIGH_VALUE" if odds >= 2.35 else "BALANCED"


def is_forum_noise(line: str) -> bool:
    return any(kw in line for kw in FORUM_NOISE_KEYWORDS)


def extract_date_tuple(line: str, now_kst: datetime) -> tuple[int, int, int] | None:
    m = _DATE_FULL_RE.search(line)
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3))
    m_md = _DATE_MD_RE.search(line)
    if m_md:
        mo, dy = int(m_md.group(1)), int(m_md.group(2))
        yr = now_kst.year
        if now_kst.month == 12 and mo == 1:
            yr += 1
        elif now_kst.month == 1 and mo == 12:
            yr -= 1
        return yr, mo, dy
    return None


def is_valid_odds_triplet(t0: str, t1: str, t2: str) -> tuple[float, float, float] | None:
    if not (_NUM_TOKEN_RE.match(t0) and _NUM_TOKEN_RE.match(t1) and _NUM_TOKEN_RE.match(t2)):
        return None
    v0, v1, v2 = float(t0), float(t1), float(t2)
    if not (1.01 <= v0 <= 30.0 and 1.01 <= v1 <= 30.0 and 1.01 <= v2 <= 30.0):
        return None
    overround = (1.0 / v0) + (1.0 / v1) + (1.0 / v2)
    if not (0.88 <= overround <= 1.45):
        return None
    return round(v0, 2), round(v1, 2), round(v2, 2)


# ---------------------------------------------------------------------------
# 렌더링된 텍스트/행 파서 (순수 Python — 단위 테스트 가능)
# ---------------------------------------------------------------------------

def parse_match_row(line: str) -> dict[str, Any] | None:
    """
    예시:
      UKR YL 19:00 Kolos Kovalivka (U21) 1.75 4 3.45 FC 조랴 루한시크 (U21) 분석
      TUR U19 19:00 가지안테프 FK (U19) 4.33 3.89 1.57 1.85 3 1.95 베식타스 JK (U19) 분석 3.92 3.72 1.68 2 3 1.8
    """
    if not line or is_forum_noise(line):
        return None

    # '분석' 이후는 2차/초기배당 행이므로 제거
    core = line.split("분석", 1)[0].strip()
    if not core:
        return None

    m = _ROW_PREFIX_RE.match(core)
    if not m:
        return None

    league = " ".join(m.group("league").split()).strip()
    if not league or len(league) > 36:
        return None
    hour = int(m.group("hour"))
    minute = int(m.group("minute"))
    tokens = m.group("rest").split()
    if len(tokens) < 5:
        return None

    # 홈팀명 뒤의 유효한 1X2 배당 3연속 토큰 탐색
    found_idx = -1
    triplet: tuple[float, float, float] | None = None
    for i in range(1, len(tokens) - 3):
        cand = is_valid_odds_triplet(tokens[i], tokens[i + 1], tokens[i + 2])
        if cand is not None:
            found_idx = i
            triplet = cand
            break

    if found_idx < 1 or triplet is None:
        return None

    home = " ".join(tokens[:found_idx]).strip()
    after = tokens[found_idx + 3:]

    # 선택적 오버/기준/언더 3토큰 스킵
    if len(after) >= 4:
        o0, o1, o2 = after[0], after[1], after[2]
        if _NUM_TOKEN_RE.match(o0) and _OU_LINE_RE.match(o1) and _NUM_TOKEN_RE.match(o2):
            if 1.10 <= float(o0) <= 5.0 and 1.10 <= float(o2) <= 5.0:
                after = after[3:]

    away = " ".join(after).strip()
    away = re.sub(r"\s*(상세|비교|분석|배당).*$", "", away).strip()

    if not home or not away or len(home) > 60 or len(away) > 60:
        return None

    return {
        "league": league,
        "hour": hour,
        "minute": minute,
        "home": home,
        "away": away,
        "home_odds": triplet[0],
        "draw_odds": triplet[1],
        "away_odds": triplet[2],
    }


def parse_liveman_rendered_lines(
    lines: list[str],
    now_utc: datetime,
) -> tuple[list[dict[str, Any]], int, int]:
    """
    Playwright로 추출한 렌더링 텍스트 라인 리스트에서 경기 및 1X2 배당을 추출합니다.
    (matches_list, date_headers_count, parsed_rows_count) 반환.
    """
    now_kst = now_utc.astimezone(KST)
    cutoff_utc = now_utc + timedelta(hours=WINDOW_HOURS)

    current_date: tuple[int, int, int] | None = None
    date_headers = 0
    parsed_rows = 0
    by_key: dict[str, tuple[datetime, dict[str, Any]]] = {}

    for raw_line in lines:
        line = " ".join(str(raw_line or "").split()).strip()
        if not line or is_forum_noise(line):
            continue

        # 날짜 헤더 감지 (단독 라인 또는 날짜 뒤에 경기 행이 붙은 라인 모두 대응)
        dt_pair = extract_date_tuple(line, now_kst)
        if dt_pair is not None:
            current_date = dt_pair
            date_headers += 1
            m_full = _DATE_FULL_RE.search(line)
            m_md = _DATE_MD_RE.search(line)
            end_pos = m_full.end() if m_full else (m_md.end() if m_md else len(line))
            rest = re.sub(r"^\s*\([^)]*\)\s*", "", line[end_pos:]).strip()
            if len(rest) < 12:
                continue
            line = rest

        if current_date is None:
            continue

        row = parse_match_row(line)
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
        candidates = [
            ("home", f"{home} 승", "홈 승", row["home_odds"]),
            ("draw", "무", "무", row["draw_odds"]),
            ("away", f"{away} 승", "원정 승", row["away_odds"]),
        ]
        eligible = [c for c in candidates if c[3] >= MIN_PICK_ODDS]
        if not eligible:
            continue

        best_side, full_label, short_label, best_odds = min(eligible, key=lambda x: x[3])
        pick_label = full_label if len(full_label) <= 22 else short_label

        cat_tags = detect_category_tags(league, home, away)
        tag_str = " ".join(cat_tags)
        is_cup = "[컵/로테이션주의]" in cat_tags

        note_parts = list(cat_tags)
        note_parts.append("라이브맨 실시간 평균 배당 (코벳 실배당 대조 권장)")
        risk_parts = ["전세계 평균 배당 기준 — 코벳 실배당 및 라인업 대조 권장"]
        if is_cup:
            risk_parts.append("컵대회 로테이션/이변 변수")

        mid = f"lm-{hashlib.md5(dedup_key.encode('utf-8')).hexdigest()[:10]}"
        date_label, kickoff = to_kst_labels(dt_utc)

        by_key[dedup_key] = (
            dt_utc,
            {
                "id": mid,
                "league": league,
                "dateLabel": date_label,
                "kickoff": kickoff,
                "homeTeam": home,
                "awayTeam": away,
                "summary": f"{league} 라이브맨 평균 배당{(' ' + tag_str) if tag_str else ''}",
                "picks": [
                    {
                        "id": f"p-{mid}-{best_side[0]}",
                        "label": pick_label,
                        "odds": round(best_odds, 2),
                        "style": classify_style(best_odds),
                        "note": " · ".join(note_parts),
                        "risk": " · ".join(risk_parts),
                    }
                ],
            },
        )

    matches = [m for _, m in sorted(by_key.values(), key=lambda x: x[0])][:MAX_TOTAL_MATCHES]
    return matches, date_headers, parsed_rows


def _build_frame_debug_snippet(lines: list[str]) -> str:
    """게시판 노이즈('등록일' 등)를 제외하고 배당/시간이 있는 첫 스니펫을 반환합니다."""
    clean = [ln for ln in (" ".join(str(x).split()).strip() for x in lines) if ln and not is_forum_noise(ln)]
    for ln in clean:
        toks = ln.split()
        for i in range(len(toks) - 2):
            if is_valid_odds_triplet(toks[i], toks[i + 1], toks[i + 2]) is not None:
                return ln[:200]
    for ln in clean:
        if re.search(r"\b([01]?\d|2[0-3]):[0-5]\d\b", ln) and re.search(r"\d+\.\d{1,2}", ln):
            return ln[:200]
    for ln in clean:
        if re.search(r"\b([01]?\d|2[0-3]):[0-5]\d\b", ln):
            return ln[:200]
    return (" | ".join(clean[:4]))[:200]


# ---------------------------------------------------------------------------
# Playwright 수집 (메인 페이지 + 모든 자식 iframe)
# ---------------------------------------------------------------------------

def _extract_lines_from_frame(frame: Any) -> list[str]:
    """frame에서 tr 행 텍스트와 innerText 라인을 모두 추출합니다."""
    lines: list[str] = []
    try:
        tr_rows = frame.evaluate(
            """() => Array.from(document.querySelectorAll('tr'))
                .map(tr => (tr.innerText || '').replace(/\\s+/g, ' ').trim())
                .filter(Boolean)"""
        )
        if isinstance(tr_rows, list):
            lines.extend(str(r) for r in tr_rows if r)
    except Exception:
        pass

    try:
        body_text = frame.evaluate("() => (document.body && document.body.innerText) ? document.body.innerText : ''")
        if isinstance(body_text, str) and body_text.strip():
            lines.extend(x.strip() for x in body_text.splitlines() if x.strip())
    except Exception:
        pass
    return lines


def fetch_with_playwright(now_utc: datetime) -> list[dict[str, Any]]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        print(f"[Playwright] 미설치 상태입니다: {e}", file=sys.stderr)
        return []

    debug_logs: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            context = browser.new_context(
                locale="ko-KR",
                timezone_id="Asia/Seoul",
                user_agent=DESKTOP_CHROME_UA,
                viewport={"width": 1440, "height": 900},
            )
            page = context.new_page()

            for target_url in LIVEMAN_URLS:
                print(f"[LiveMan-PW] 이동: {target_url}")
                try:
                    page.goto(target_url, wait_until="domcontentloaded", timeout=30000)
                except Exception as e:
                    print(f"[LiveMan-PW] 페이지 이동 실패({target_url}): {e}", file=sys.stderr)
                    continue

                try:
                    page.wait_for_load_state("networkidle", timeout=15000)
                except Exception:
                    pass
                page.wait_for_timeout(3500)

                frames = list(page.frames)
                print(f"[LiveMan-PW] 프레임 수: {len(frames)}")

                best_matches: list[dict[str, Any]] = []
                best_meta = ("", 0, 0)

                for fr in frames:
                    fr_url = str(getattr(fr, "url", "") or "")
                    lines = _extract_lines_from_frame(fr)
                    text_len = sum(len(x) for x in lines)
                    matches, dh, pr = parse_liveman_rendered_lines(lines, now_utc)
                    snippet = _build_frame_debug_snippet(lines)
                    debug_logs.append(
                        f"[LiveMan-FrameDebug] url={fr_url} lines={len(lines)} len={text_len} "
                        f"dh={dh} pr={pr} kept={len(matches)} sample={repr(snippet)}"
                    )
                    if pr > best_meta[2] or (pr == best_meta[2] and len(matches) > len(best_matches)):
                        best_matches = matches
                        best_meta = (fr_url, dh, pr)

                if best_matches:
                    print(
                        f"[LiveMan-PW] 파싱 성공({best_meta[0]}): 날짜 헤더 {best_meta[1]}개, "
                        f"전체 행 {best_meta[2]}건, 윈도우({WINDOW_HOURS}h, >={MIN_PICK_ODDS}) 채택 {len(best_matches)}경기"
                    )
                    return best_matches

                for dl in debug_logs:
                    print(dl)
                debug_logs.clear()
        finally:
            browser.close()

    return []


# ---------------------------------------------------------------------------
# 메인 실행 및 무결성 가드
# ---------------------------------------------------------------------------

def sanitize_matches(matches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    clean: list[dict[str, Any]] = []
    for m in matches:
        item = dict(m)
        picks = item.get("picks")
        if not isinstance(picks, list) or not picks:
            continue
        p0 = dict(picks[0])
        odds_val = float(p0.get("odds") or 0.0)
        if odds_val < MIN_PICK_ODDS:
            continue
        p0["id"] = str(p0.get("id") or f"p-{item.get('id', 'x')}-1").strip()
        p0["label"] = str(p0.get("label") or "홈 승").strip()
        p0["odds"] = round(odds_val, 2)
        p0["style"] = str(p0.get("style") or classify_style(odds_val)).strip()
        p0["note"] = str(p0.get("note") or "라이브맨 실시간 평균 배당 (코벳 실배당 대조 권장)").strip()
        p0["risk"] = str(p0.get("risk") or "전세계 평균 배당 기준 — 코벳 실배당 및 라인업 대조 권장").strip()
        item["picks"] = [p0]
        clean.append(item)
    return clean


def main() -> int:
    now_utc = datetime.now(UTC)
    now_kst = now_utc.astimezone(KST)

    print(f"=== SportsPickPro fetch_matches v6.0 LiveMan-Only (Playwright) ({now_kst.strftime('%Y-%m-%d %H:%M KST')}) ===")
    print(f"설정: WINDOW_HOURS={WINDOW_HOURS}, MAX_TOTAL_MATCHES={MAX_TOTAL_MATCHES}, MIN_PICK_ODDS={MIN_PICK_ODDS} (API 키 0개 / 크레딧 0원)")

    matches = sanitize_matches(fetch_with_playwright(now_utc))

    if not matches:
        print(
            "[WARNING] 라이브맨 수집 결과가 0건입니다. 기존 data/matches.json을 보존합니다.",
            file=sys.stderr,
        )
        return 0

    payload = {
        "updatedAt": now_kst.strftime("%Y-%m-%d %H:%M KST"),
        "source": SOURCE_TAG,
        "matchCount": len(matches),
        "matches": matches,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {OUT_PATH} ({len(matches)} matches, source={SOURCE_TAG})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
