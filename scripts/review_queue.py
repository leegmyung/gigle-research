"""사람 검수 목록 — 상위 300 후보·정답 팀 중 사람이 봐야 할 것을 이유별로 모은다 (2026-11-29).

    python3 scripts/review_queue.py            # → docs/lab/data/review_queue.csv

이유(우선순위 1이 가장 먼저):
  기성 의심(1)        scripts/newcomer_audit.py — 기준일 5년보다 이른 발매·활동 기록
  동명 위험(1)        연결표 확인 목록(대형 기획사 프로필인데 인디 공연 · 한 팀에 플랫폼 번호 여러 개)
  중복 의심(2)        scripts/data_checks.py duplicate_candidates — 같은 팀일 수 있는 두 키(낮음 등급은 뺌)
  연결 애매(2)        연결표 확신 mid · 인스타 연결 확신 mid · 같은 별칭이 여러 팀에 · 인스타 계정 여러 개
  신인 미확인(3)      teams.csv newcomer_check=unverified 또는 멜론·스포티파이 프로필 없음
  표시 이름 이상(3)   계정 모양·괄호 짝 안 맞음·역할 말(프로듀서 등)이 붙은 이름
  장르 추정·빈칸(4)   대표 장르 빈칸 또는 같은 무대 팀으로 짐작한 장르

앱 #/review 가 이 파일을 읽어 이유별 목록·'맞음/틀림/모름+메모'(브라우저 저장)·검수 결과 내보내기를 보여 준다.
사람이 보기 전에 데이터로 풀 수 있는 것은 먼저 푼다(scripts/review_assist.py): 두 번째 출처가 확인한 인스타 연결은 빼고,
프로필 없는 팀의 신인·장르 두 줄은 한 줄로, 줄마다 한 줄 요약(summary)·링크 묶음(links)을 붙인다.
같이 만드는 파일: review_today.csv(오늘 먼저 볼 20개) · review_auto.json(줄어든 수·데뷔일 제안 후보).
사람에게 넘기기 전에 웹 검색으로 먼저 확인한다 — 그 기록(config/review_web_checks.json: 날짜·결과 한 줄·링크)을 줄마다
web_checked·web_note·web_links 로 붙이고, '오늘 먼저 볼 20개'는 검색해도 못 푼(web_checked 가 있는) 줄만 올린다.
사람이 '맞음'으로 확인한 줄(config/review_confirmed.json — scripts/apply_review.py)은 근거 문장이 그대로인 동안 다시 넣지 않는다.
사람 판정에서 배운 규칙(config/review_rules.json — scripts/review_learn.py)에 맞는 줄은 자동으로 풀고(review_auto.json rule_auto),
규칙마다 10%(최소 1줄)는 '점검용'(auto_rule 칸)으로 남겨 사람이 다시 본다.
연결표 원본(data/raw/state/)이 없으면 그 이유들은 건너뛴다(공개 저장소엔 결과 CSV만 올라감).
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "docs" / "lab" / "data"
STATE = ROOT / "data" / "raw" / "state"
OUT = LAB / "review_queue.csv"
TOP_N = 300

REASONS: Dict[str, Tuple[str, int]] = {   # 이유 코드 → (이름, 우선순위)
    "established": ("기성 의심", 1),
    "namesake": ("동명 위험", 1),
    "duplicate": ("중복 의심", 2),
    "link_mid": ("연결 애매", 2),
    "newcomer_unverified": ("신인 미확인", 3),
    "display_name": ("표시 이름 이상", 3),
    "genre": ("장르 추정·빈칸", 4),
    "venue": ("공연장 짝 확인", 2),   # KOPIS 공연시설이 우리 공연장과 주소만 같음 (scripts/kopis_venue_link.py)
    "venue_type": ("공연장 종류·크기 확인", 3),   # 공연 밤 많은 인디 공연장 중 종류 미정·크기 모름·확신도 낮음 (2026-11-29)
}
VENUE_TYPE_TOP = 20      # #/review 에 올릴 공연장 수 (공연 밤 많은 순)
COLUMNS = ["priority", "reason", "reason_label", "team_key", "display_name", "rank", "is_outcome", "detail", "evidence_url",
           "summary", "links", "key_hash", "sub_keys", "web_checked", "web_note", "web_links", "auto_rule"]   # auto_rule = 배운 규칙이 푼 점검용 줄(scripts/review_learn.py) · summary·links = 선택 칸(판단 근거 — scripts/review_assist.py), 없어도 앱이 그대로 돈다
TODAY_COLUMNS = COLUMNS + ["today_order", "today_group"]
TODAY_OUT = LAB / "review_today.csv"     # 오늘 먼저 볼 20개 (앱 #/review 맨 위)
AUTO_OUT = LAB / "review_auto.json"      # 데이터로 먼저 푼 것·데뷔일 제안 후보
GUESSED_GENRE = {"inferred", "inferred_low", "review"}
LINK_ORDER = ("melon", "spotify", "youtube", "instagram", "bugs", "genie")
WEAK_DUP_KINDS = {"한 글자 차이", "짧은 이름 표기 흔들림"}   # 목록만 보는 낮음 등급 — 검수 목록엔 안 넣음
# 사람이 보라고 일부러 남긴 쌍(config/artist_aliases.json review_pairs, scripts/cobill_name_pairs.py) — 순위 밖 팀이어도 넣는다
ALWAYS_DUP_KINDS = {"같은 날·같은 공연장 한영 표기"}
MAX_ALIASES_SHOWN = 6      # '연결 애매' 줄에 보여 줄 묶인 표기 수
MELON_ARTIST = "https://www.melon.com/artist/detail.htm?artistId={}"


WEB_CHECKS = ROOT / "config" / "review_web_checks.json"   # 사람에게 넘기기 전에 웹 검색으로 먼저 확인한 기록 (날짜·결과 한 줄·링크)
CONFIRMED = ROOT / "config" / "review_confirmed.json"   # 사람이 '맞음'으로 확인한 줄 (scripts/apply_review.py 가 씀)


# ---------- 순수 함수 (tests/test_review_queue.py) ----------
def detail_hash(detail: str) -> str:
    """근거 문장 지문 — 확인한 뒤 근거가 바뀌었는지 보는 데 쓴다."""
    return hashlib.sha1(str(detail or "").encode("utf-8")).hexdigest()[:8]


def key_hash(reason: str, core: str) -> str:
    """핵심 값 지문 — 이유마다 정한 핵심 값(첫 포착일·대표 장르·계정·번호 등)이 그대로면 문장이 바뀌어도 같다.
    신인 미확인 = 첫 포착일·첫 발매일 중 이른 날 · 장르 = 대표 장르 · 기성 의심 = 가장 이른 기록 날짜|출처 종류
    연결 애매 = 플랫폼:계정(또는 묶인 표기 키) · 동명 = 플랫폼:번호 · 중복 = 두 키(정렬) · 공연장 = 공연장 표기."""
    return hashlib.sha1(f"{reason}|{core}".encode("utf-8")).hexdigest()[:8]


def _is_confirmed(row: Mapping, c: Optional[Mapping]) -> bool:
    if not c:
        return False
    kh, dh = c.get("key_hash"), c.get("detail_hash")
    if not kh and not dh:
        return True                                        # 지문 없이 확인만 적힌 줄
    return bool(kh and kh == row.get("key_hash")) or bool(dh and dh == detail_hash(row.get("detail", "")))


def drop_confirmed(rows: Iterable[Mapping], confirmed: Mapping[str, Mapping]) -> List[dict]:
    """사람이 이미 '맞음'으로 확인한 줄(팀|이유)을 뺀다. 핵심 값 지문(key_hash)이 같으면 문장이 바뀌어도 빼고,
    옛 문장 지문(detail_hash)만 있는 줄도 둘 중 하나가 맞으면 뺀다. 핵심 값이 바뀐 줄은 다시 보여 준다."""
    return [dict(r) for r in rows if not _is_confirmed(r, confirmed.get(f"{r.get('team_key')}|{r.get('reason')}"))]


def upgrade_confirmed(confirmed: Mapping[str, Mapping], rows: Iterable[Mapping]) -> Tuple[Dict[str, dict], int]:
    """옛 확인 줄(문장 지문만 있음)에 지금 줄의 핵심 값 지문을 붙인다 — 한 번만(이미 key_hash 가 있으면 그대로).
    문장이 바뀌어 다시 뜨던 확인 줄을 되살리는 용도(2026-11-29: 확인 90여 줄). 합쳐 보이던 '신인 미확인+장르' 줄을 확인했던
    팀은 장르 줄도 같이 확인된 것으로 적는다. (새 확인 표, 바꾼 수)"""
    by = {f"{r.get('team_key')}|{r.get('reason')}": r for r in rows if r.get("key_hash")}
    out = {k: dict(v) for k, v in confirmed.items()}
    changed = 0
    for k, c in confirmed.items():
        if c.get("key_hash") or k not in by:
            continue
        out[k]["key_hash"] = by[k]["key_hash"]
        changed += 1
        team, reason = k.rsplit("|", 1)
        g = f"{team}|genre"
        if reason == "newcomer_unverified" and g in by and g not in out:
            out[g] = {"checked": c.get("checked", ""), "key_hash": by[g]["key_hash"]}
            changed += 1
    return out, changed


def display_name_issue(name: str) -> str:
    """화면 이름이 공식 표기로 안 보이는 이유('' = 괜찮음). 멜론도 그렇게 쓰는 소문자·숫자 이름(D82·neverandno)은 그대로."""
    n = str(name or "").strip()
    if not n:
        return "이름 없음"
    if n.startswith("@"):
        return "인스타 계정 표기(@)"
    if re.fullmatch(r"[a-z]{3,}[0-9]{2,}", n):
        return "개인 계정 모양(영문 소문자+숫자)"
    if re.fullmatch(r"[a-z0-9]+(?:[._][a-z0-9]+)+_?", n):
        return "계정 모양(점·밑줄)"
    if n.count("(") != n.count(")"):
        return "괄호 짝이 안 맞음"
    if re.match(r"(프로듀서|래퍼|싱어송라이터)\s", n):
        return "역할 말이 이름 앞에 붙음"
    return ""


def review_subject(item: Mapping) -> Optional[Tuple[str, str, str]]:
    """연결표 확인 목록 한 줄 → (팀 이름, 이유 코드, 멜론 번호) — 팀이 정해지지 않은 줄이면 None."""
    kind, detail = str(item.get("kind") or ""), str(item.get("detail") or "")
    if kind == "major_agency_indie":
        m = re.match(r"(.*?) melon:(\d+)", detail)
        return (m.group(1).strip(), "namesake", m.group(2)) if m else None
    if kind == "multiple_platform_ids":
        m = re.match(r"(.*?) (melon|spotify) ([\w]+)", detail)
        if not m:
            return None
        return m.group(1).strip(), "namesake", m.group(3) if m.group(2) == "melon" else ""
    if kind == "alias_conflict":
        name = detail.split(" ← ")[0].strip()
        return (name, "link_mid", "") if name else None
    if kind == "ig_multiple_handles":
        m = re.match(r"(.*?) @", detail)
        return (m.group(1).strip(), "link_mid", "") if m else None
    return None


VENUE_REVIEW = STATE / "kopis_venue_review.json"


def venue_rows(items: Iterable[Mapping]) -> List[dict]:
    """kopis_venue_link 사람 확인 목록 → 검수 줄 (팀 칸 = 'venue:<KOPIS 시설 ID>', 이름 = 'KOPIS 이름 ↔ 우리 공연장')."""
    label, pri = REASONS["venue"]
    rows = []
    for it in items:
        cands = [c for c in it.get("candidates") or [] if c]
        if not cands:
            continue
        rows.append({**{c: "" for c in COLUMNS}, "priority": str(pri), "reason": "venue", "reason_label": label,
                     "team_key": f"venue:{it.get('id', '')}", "display_name": f"{it.get('kopis_name', '')} ↔ {cands[0]}",
                     "key_hash": key_hash("venue", f"{it.get('kopis_name', '')}|{cands[0]}"),
                     "detail": (f"KOPIS 공연시설 '{it.get('kopis_name', '')}'({it.get('address', '')}, 공연 {it.get('nights', 0)}일)과 "
                                f"같은 주소의 우리 공연장 {', '.join(cands)} — 같은 공연장이면 맞음, 다른 곳이면 틀림"),
                     "evidence_url": it.get("url", "")})
    return rows


def venue_type_rows(profiles: Mapping[str, Mapping], limit: int = VENUE_TYPE_TOP) -> Tuple[List[dict], Dict[str, int]]:
    """공연장 프로필(venue_profiles.json venues) → 종류·크기 '확인 필요' 검수 줄(공연 밤 많은 순 limit 곳)과 남은 수.
    대상 = 인디 공연장(scene indie, 인스타 계정 표기 '@…' 뺌) 중 종류 미정 · 크기(체급) 모름 · 종류 확신도 낮음.
    팀 칸 = 'venue_type:<공연장 이름>' (앱은 공연장 페이지로 연결), 근거 링크 = 공식 계정·누리집 첫 번째."""
    label, pri = REASONS["venue_type"]
    need = []
    for v, p in profiles.items():
        if p.get("scene") != "indie" or str(v).startswith("@") or p.get("map_only"):   # map_only = 지도용 가벼운 프로필(venue_profiles)
            continue
        miss_type, miss_size, low = not p.get("type"), not p.get("tier"), bool(p.get("type")) and p.get("type_confidence") == "low"
        if miss_type or miss_size or low:
            need.append((int(p.get("nights") or 0), v, miss_type, miss_size, low))
    need.sort(key=lambda x: (-x[0], x[1]))
    counts = {"need": len(need), "type_missing": sum(1 for x in need if x[2]), "size_missing": sum(1 for x in need if x[3]),
              "low_confidence": sum(1 for x in need if x[4])}
    rows = []
    for nights, v, miss_type, miss_size, low in need[:limit]:
        p = profiles[v]
        what = [w for w, on in (("종류 미정", miss_type), ("크기 모름", miss_size), ("종류 확신도 낮음", low)) if on]
        src = next((s.get("url") for s in p.get("sources") or [] if str(s.get("url") or "").startswith("http")), "")
        rows.append({**{c: "" for c in COLUMNS}, "priority": str(pri), "reason": "venue_type", "reason_label": label,
                     "team_key": f"venue_type:{v}", "display_name": v, "key_hash": key_hash("venue_type", v),
                     "detail": f"{' · '.join(what)} — 공연 {nights}밤. 아는 공연장이면 메모에 종류(라이브클럽·카페·바·소극장·홀)와 수용 인원(스탠딩/좌석)",
                     "evidence_url": src})
    counts["shown"] = len(rows)
    return rows, counts


def build_queue(scope: Mapping[str, Optional[int]], teams: Mapping[str, Mapping], outcomes: Set[str],
                links: Mapping[str, str], artists: Iterable[Mapping], review: Iterable[Mapping],
                dups: Iterable[Tuple[str, str, str, str]], old: Mapping[str, object],
                key_of: Callable[[str], str], ig_confirmed: Iterable[Tuple[str, str]] = (),
                debut_known: Iterable[str] = (), yt_pending: Optional[Mapping[str, Mapping]] = None) -> List[dict]:
    """scope = {팀 키: 상위 순위 또는 None(정답 팀만)}. 같은 팀·같은 이유는 한 줄로(근거 문장을 ' · '로 잇는다).
    ig_confirmed = 두 번째 출처가 같은 계정을 적은 (팀, 인스타 계정 소문자) — 그 연결은 확인된 것으로 보고 넣지 않는다."""
    ig_ok = set(ig_confirmed)
    debut_ok = set(debut_known)      # 데뷔일을 사람이 근거와 함께 적은 팀(config/debut_overrides.json) — 프로필이 없어도 다시 묻지 않는다
    rows: Dict[Tuple[str, str], dict] = {}

    cores: Dict[Tuple[str, str], Set[str]] = {}

    def add(key: str, reason: str, detail: str, evidence: str = "", core: str = "", any_scope: bool = False) -> None:
        if key not in scope and not any_scope:
            return
        t = teams.get(key) or {}
        k = (key, reason)
        cores.setdefault(k, set()).add(core or detail)       # 핵심 값을 안 주면 문장 자체가 핵심 값
        if k in rows:
            if detail and detail not in rows[k]["detail"]:
                rows[k]["detail"] += f" · {detail}"
            if evidence and not rows[k]["evidence_url"]:
                rows[k]["evidence_url"] = evidence
            return
        label, pri = REASONS[reason]
        rank = scope.get(key)
        rows[k] = {"priority": str(pri), "reason": reason, "reason_label": label, "team_key": key,
                   "display_name": t.get("display_name") or key, "rank": "" if rank is None else str(rank),
                   "is_outcome": "1" if key in outcomes else "0", "detail": detail,
                   "evidence_url": evidence or links.get(key, "")}

    for key in scope:
        t = teams.get(key)
        if not t:
            continue
        first_day = min([d for d in ((t.get("first_seen") or "").strip(), (t.get("first_release") or "").strip()) if d],
                        default="(날짜 없음)")
        if t.get("newcomer_check") == "unverified":
            add(key, "newcomer_unverified", "신인 확인 안 됨 — 첫 발매·데뷔 날짜 근거가 부족", core=first_day)
        elif t.get("profile_status") == "unknown" and key not in debut_ok:
            add(key, "newcomer_unverified", "멜론·스포티파이 프로필 없음 — 신인인지 확인 못 함", core=first_day)
        genre = (t.get("primary_genre") or "").strip()
        if not genre:
            add(key, "genre", "대표 장르 빈칸", core="(빈칸)")
        elif t.get("genre_confidence") in GUESSED_GENRE:
            add(key, "genre", f"장르 '{t.get('primary_genre')}'는 짐작(같은 무대 팀·리뷰로 추정)", core=genre)
        why = display_name_issue(t.get("display_name") or "")
        if why:
            add(key, "display_name", f"'{t.get('display_name')}' — {why}", core=str(t.get("display_name") or ""))
    for a in artists:
        key = str(a.get("artist_key") or "")
        if a.get("confidence") == "mid":
            names = [str(n) for n in (a.get("aliases") or [])[:MAX_ALIASES_SHOWN]]
            add(key, "link_mid", "여러 표기를 한 팀으로 묶은 확신이 보통(mid)" + (f" — 묶인 표기: {' / '.join(names)}" if names else ""),
                core="keys:" + ",".join(sorted(str(x) for x in (a.get("keys") or a.get("aliases") or []))))
        for ig in a.get("instagram") or []:
            if ig.get("confidence") == "mid" and ig.get("handle"):
                h = str(ig["handle"]).lstrip("@")
                if (key, h.lower()) in ig_ok:
                    continue
                add(key, "link_mid", f"인스타 @{h} 연결 확신 보통(mid)", f"https://www.instagram.com/{h}/", core=f"instagram:{h.lower()}")
    for key, e in sorted((yt_pending or {}).items()):        # 채널 검색으로 찾았지만 두 번째 근거가 없어 보류한 유튜브 채널
        cid = str((e or {}).get("channel_id") or "")
        if not (e or {}).get("pending") or not cid:
            continue
        add(key, "link_mid", f"유튜브 채널 '{(e or {}).get('title') or cid}' 연결 확신 낮음 — 검색으로만 찾음, {(e or {}).get('why') or '두 번째 근거 없음'}",
            f"https://www.youtube.com/channel/{cid}", core=f"youtube:{cid.lower()}")
    for item in review:
        subj = review_subject(item)
        if not subj:
            continue
        name, reason, melon_id = subj
        key = key_of(name)
        detail = f"{item.get('reason') or ''} ({item.get('detail') or ''})".strip()
        add(key, reason, detail, MELON_ARTIST.format(melon_id) if melon_id else "",
            core=f"melon:{melon_id}" if melon_id else f"{item.get('kind') or ''}:{item.get('detail') or ''}")
    for kind, a, b, note in dups:
        if kind in WEAK_DUP_KINDS:
            continue
        for me, other in ((a, b), (b, a)):
            name = (teams.get(other) or {}).get("display_name") or other
            add(me, "duplicate", f"'{name}'({other})와 같은 팀일 수 있음 — {kind}{f' · {note}' if note else ''}",
                core="|".join(sorted((a, b))), any_scope=kind in ALWAYS_DUP_KINDS)
    for key, note in old.items():          # 값 = 근거 문장, 또는 {detail, core(가장 이른 날짜|출처 종류)}
        if isinstance(note, Mapping):
            add(key, "established", str(note.get("detail") or ""), core=str(note.get("core") or ""))
        else:
            add(key, "established", note)
    for k, row in rows.items():
        row["key_hash"] = key_hash(k[1], ";".join(sorted(cores[k])))

    big = 10 ** 9
    return sorted(rows.values(), key=lambda r: (int(r["priority"]), r["is_outcome"] != "1",
                                                int(r["rank"]) if r["rank"] else big, r["team_key"], r["reason"]))


def apply_learned_rules(rows: Sequence[Mapping], teams: Mapping[str, Mapping], signals: Iterable[Mapping],
                        rules: Optional[Mapping] = None) -> Tuple[List[dict], dict]:
    """사람 판정에서 배운 규칙(config/review_rules.json — scripts/review_learn.py)에 맞는 줄을 자동으로 푼다.
    규칙마다 10%(최소 1줄)는 점검용으로 남기고 auto_rule 칸에 이유를 적는다. (남길 줄, {resolved, audit})"""
    import review_learn as rl
    return rl.auto_resolve(rows, rl.load_rules() if rules is None else rules, teams, rl.team_context(signals))


def write_csv(rows: Sequence[dict], path: Path = OUT, columns: Sequence[str] = COLUMNS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(columns), extrasaction="ignore", restval="")
        w.writeheader()
        w.writerows(rows)


# ---------- 읽기·실행 ----------
def _csv(path: Path) -> List[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def latest_snapshot(snap_dir: Path = LAB / "snapshots") -> Tuple[str, Dict[str, int]]:
    files = sorted(p for p in snap_dir.glob("*.csv") if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.csv", p.name))
    if not files:
        return "", {}
    ranks = {r["team_key"]: int(r["rank"]) for r in _csv(files[-1]) if (r.get("rank") or "").isdigit()}
    return files[-1].stem, ranks


def best_links(rows: Iterable[dict]) -> Dict[str, str]:
    by: Dict[str, Dict[str, str]] = {}
    for r in rows:
        by.setdefault(r.get("team_key", ""), {}).setdefault(r.get("platform", ""), r.get("url", ""))
    return {k: next((v[p] for p in LINK_ORDER if v.get(p)), "") for k, v in by.items()}


def old_notes(scope: Iterable[str], as_of: str, key_of: Callable[[str], str]) -> Dict[str, dict]:
    """기성 의심 — newcomer_audit 의 출처별 가장 이른 날짜를 독립 출처 묶음으로 센다(review_assist.established_notes).
    원본이 없으면 빈 결과."""
    try:
        import newcomer_audit as na
        import review_assist as ra
        return ra.established_notes(na.earliest_by_source(na.gather_rows(key_of)), scope, as_of, na.YEARS)
    except (OSError, ValueError, KeyError):
        return {}


def _bugs_releases(key_of: Callable[[str], str]) -> List[dict]:
    rows: List[dict] = []
    for f in sorted((ROOT / "data" / "raw").glob("raw_kr_release_*bugs*.csv")):
        rows += [{**r, "artist_key": key_of(r.get("artist_text") or "") or r.get("artist_key", "")} for r in _csv(f)]
    return rows


def main(argv: Optional[Sequence[str]] = None) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import artist_xref as ax
    import data_checks as dc

    as_of, ranks = latest_snapshot()
    teams = {r["team_key"]: r for r in _csv(LAB / "teams.csv")}
    outcomes = {r["team_key"] for r in _csv(LAB / "outcomes.csv") if r.get("counted") == "true"}
    scope: Dict[str, Optional[int]] = {k: r for k, r in ranks.items() if r <= TOP_N}
    for k in outcomes:
        scope.setdefault(k, ranks.get(k))
    links_rows = _csv(LAB / "links.csv")
    artists = _json(STATE / "artist_xref.json", [])
    review = _json(STATE / "artist_xref_review.json", [])
    index = ax.load_xref() if (STATE / "artist_xref.json").exists() else None
    key_of = (lambda n: ax.canonical_key(n, index)) if index else ax.name_key
    dups = dc.duplicate_candidates(list(teams), links_rows, _json(ROOT / "config" / "artist_aliases.json", {}))
    # 기성 의심은 지금 후보(상위 순위)에만 뜻이 있다 — 정답 팀은 원래 활동이 오래된 팀이 많음
    ranked = [k for k, r in scope.items() if r is not None and r <= TOP_N]
    import review_assist as ra
    notes = old_notes(ranked, as_of or "2026-01-01", key_of) if (STATE / "itunes.json").exists() else {}
    old = {k: {"detail": n["detail"], "core": f"{n['earliest']}|{'+'.join(sorted(n['sources']))}"} for k, n in notes.items()}
    ig_ok = ra.confirmed_instagram({s: _json(STATE / f"{s}_sns.json", {}) for s in ("indiego", "indistreet")},
                                   _json(STATE / "musicbrainz.json", {}))
    args = (scope, teams, outcomes, best_links(links_rows), artists, review, dups, old, key_of)
    before = len(build_queue(*args))                       # 데이터로 풀기 전 줄 수 (비교용)
    debut_known = set((_json(ROOT / "config" / "debut_overrides.json", {}).get("teams") or {}))
    yt_pending = _json(STATE / "yt_search.json", {})        # yt_channel_search: 두 번째 근거 없이 보류한 채널
    rows = build_queue(*args, ig_confirmed=ig_ok, debut_known=debut_known, yt_pending=yt_pending)
    after_links = len(rows)
    rows += venue_rows(_json(VENUE_REVIEW, []))   # 공연장 짝 확인 (팀이 아니라 공연장 — 앱은 공연장으로 연결)
    vt_rows, vt_counts = venue_type_rows((_json(LAB / "venue_profiles.json", {}) or {}).get("venues", {}))
    rows += vt_rows                                # 공연장 종류·크기 확인 (공연 밤 많은 인디 공연장 상위 20곳)
    found = len(rows)
    conf_file = _json(CONFIRMED, {})
    confirmed, upgraded = upgrade_confirmed(conf_file.get("confirmed", {}), rows)
    if upgraded:                                   # 옛 확인 줄에 핵심 값 지문을 한 번 붙여 둔다 (문장이 바뀌어도 다시 안 뜨게)
        CONFIRMED.write_text(json.dumps({**conf_file, "confirmed": dict(sorted(confirmed.items()))}, ensure_ascii=False, indent=1) + "\n",
                             encoding="utf-8")
        print(f"ℹ️ 확인 완료 표의 옛 줄 {upgraded}개에 핵심 값 지문(key_hash)을 붙였습니다 → {CONFIRMED.relative_to(ROOT)}")
    rows = drop_confirmed(rows, confirmed)
    by_human = found - len(rows)
    rows, folded = ra.fold_profileless(rows)
    bugs_first = ra.bugs_first_releases(_bugs_releases(key_of)) if (ROOT / "data" / "raw").exists() else {}
    rows = ra.add_newcomer_hints(rows, bugs_first)
    hinted = sum(1 for r in rows if r["reason"] == "newcomer_unverified" and r["team_key"] in bugs_first)
    sample = _csv(LAB / "quality_sample.csv")
    keys = {r["team_key"] for r in rows} | {r["team_key"] for r in sample} | set(teams) & set(scope)
    link_map = ra.links_by_team(links_rows)
    counts = ra.branch_counts(_csv(LAB / "signals.csv"), keys)
    won: Dict[str, int] = {}
    for o in _csv(LAB / "outcomes.csv"):
        won[o["team_key"]] = won.get(o["team_key"], 0) + 1
    rows = ra.annotate(rows, teams, link_map, counts, won)
    rows = ra.add_web_checks(rows, _json(WEB_CHECKS, {}).get("checks", {}))
    rows, rule_auto = apply_learned_rules(rows, teams, _csv(LAB / "signals.csv"))   # 사람 판정에서 배운 규칙으로 자동 판정
    web_done = sum(1 for r in rows if r["web_checked"])
    write_csv(rows)
    today = ra.pick_today(rows, ra.annotate(sample, teams, link_map, counts, won))
    write_csv(today, TODAY_OUT, TODAY_COLUMNS)
    candidates = ra.debut_candidates(notes, teams, ranks)
    AUTO_OUT.write_text(json.dumps({
        "as_of": as_of, "counts": {"before": before, "after": len(rows), "instagram_confirmed": before - after_links,
                                   "confirmed_by_human": by_human, "folded_profileless": folded, "newcomer_hints": hinted,
                                   "established": len(notes), "established_sure": len(candidates), "today": len(today),
                                   "web_checked": web_done, "web_unchecked": len(rows) - web_done,
                                   "auto_by_rule": len(rule_auto["resolved"]), "auto_rule_audit": len(rule_auto["audit"]),
                                   "venue_type_need": vt_counts["need"], "venue_type_missing": vt_counts["type_missing"],
                                   "venue_size_missing": vt_counts["size_missing"], "venue_type_low": vt_counts["low_confidence"]},
        "debut_candidates": candidates,
        # 사람 판정에서 배운 규칙이 푼 줄(resolved — 목록에서 뺌)·점검용으로 남긴 줄(audit) — 사람이 뒤집으면 review_learn 이 그 규칙을 끈다
        "rule_auto": rule_auto,
        # 첫 발매가 빈 팀 중 press 급 출처 2곳이 같은 해를 말하는 데뷔 힌트 (scripts/debut_hints.py) — 적용은 사람이
        "debut_hint_candidates": ra.debut_hint_candidates(_csv(LAB / "debut_hints.csv"), teams, ranks)}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    counts: Dict[str, int] = {}
    for r in rows:
        counts[r["reason_label"]] = counts.get(r["reason_label"], 0) + 1
    print(f"✅ 검수 목록 {len(rows)}줄 · 팀 {len({r['team_key'] for r in rows})} / 대상 {len(scope)} "
          f"({', '.join(f'{k} {v}' for k, v in counts.items())})"
          f" · 풀기 전 {before}줄 → 인스타 확인 {before - after_links} · 한 줄로 합침 {folded} · 사람이 확인 {by_human}"
          f" · 배운 규칙으로 자동 판정 {len(rule_auto['resolved'])}(점검용 {len(rule_auto['audit'])})"
          f" · 기성 확실 {len(candidates)} · 웹 검색으로 먼저 확인 {web_done}줄(아직 {len(rows) - web_done}줄) · 오늘 먼저 볼 {len(today)}줄 → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
