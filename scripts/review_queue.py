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
사람이 '맞음'으로 확인한 줄(config/review_confirmed.json — scripts/apply_review.py)은 근거 문장이 그대로인 동안 다시 넣지 않는다.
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
}
COLUMNS = ["priority", "reason", "reason_label", "team_key", "display_name", "rank", "is_outcome", "detail", "evidence_url"]
GUESSED_GENRE = {"inferred", "inferred_low", "review"}
LINK_ORDER = ("melon", "spotify", "youtube", "instagram", "bugs", "genie")
WEAK_DUP_KINDS = {"한 글자 차이", "짧은 이름 표기 흔들림"}   # 목록만 보는 낮음 등급 — 검수 목록엔 안 넣음
MELON_ARTIST = "https://www.melon.com/artist/detail.htm?artistId={}"


CONFIRMED = ROOT / "config" / "review_confirmed.json"   # 사람이 '맞음'으로 확인한 줄 (scripts/apply_review.py 가 씀)


# ---------- 순수 함수 (tests/test_review_queue.py) ----------
def detail_hash(detail: str) -> str:
    """근거 문장 지문 — 확인한 뒤 근거가 바뀌었는지 보는 데 쓴다."""
    return hashlib.sha1(str(detail or "").encode("utf-8")).hexdigest()[:8]


def drop_confirmed(rows: Iterable[Mapping], confirmed: Mapping[str, Mapping]) -> List[dict]:
    """사람이 이미 '맞음'으로 확인한 줄(팀|이유)을 뺀다 — 확인 뒤 근거 문장이 바뀐 줄은 다시 보여 준다."""
    out = []
    for r in rows:
        c = confirmed.get(f"{r.get('team_key')}|{r.get('reason')}")
        if c and c.get("detail_hash") in (None, "", detail_hash(r.get("detail", ""))):
            continue
        out.append(dict(r))
    return out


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


def build_queue(scope: Mapping[str, Optional[int]], teams: Mapping[str, Mapping], outcomes: Set[str],
                links: Mapping[str, str], artists: Iterable[Mapping], review: Iterable[Mapping],
                dups: Iterable[Tuple[str, str, str, str]], old: Mapping[str, str],
                key_of: Callable[[str], str]) -> List[dict]:
    """scope = {팀 키: 상위 순위 또는 None(정답 팀만)}. 같은 팀·같은 이유는 한 줄로(근거 문장을 ' · '로 잇는다)."""
    rows: Dict[Tuple[str, str], dict] = {}

    def add(key: str, reason: str, detail: str, evidence: str = "") -> None:
        if key not in scope:
            return
        t = teams.get(key) or {}
        k = (key, reason)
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
        if t.get("newcomer_check") == "unverified":
            add(key, "newcomer_unverified", "신인 확인 안 됨 — 첫 발매·데뷔 날짜 근거가 부족")
        elif t.get("profile_status") == "unknown":
            add(key, "newcomer_unverified", "멜론·스포티파이 프로필 없음 — 신인인지 확인 못 함")
        if not (t.get("primary_genre") or "").strip():
            add(key, "genre", "대표 장르 빈칸")
        elif t.get("genre_confidence") in GUESSED_GENRE:
            add(key, "genre", f"장르 '{t.get('primary_genre')}'는 짐작(같은 무대 팀·리뷰로 추정)")
        why = display_name_issue(t.get("display_name") or "")
        if why:
            add(key, "display_name", f"'{t.get('display_name')}' — {why}")
    for a in artists:
        key = str(a.get("artist_key") or "")
        if a.get("confidence") == "mid":
            add(key, "link_mid", "여러 표기를 한 팀으로 묶은 확신이 보통(mid)")
        for ig in a.get("instagram") or []:
            if ig.get("confidence") == "mid" and ig.get("handle"):
                h = str(ig["handle"]).lstrip("@")
                add(key, "link_mid", f"인스타 @{h} 연결 확신 보통(mid)", f"https://www.instagram.com/{h}/")
    for item in review:
        subj = review_subject(item)
        if not subj:
            continue
        name, reason, melon_id = subj
        key = key_of(name)
        detail = f"{item.get('reason') or ''} ({item.get('detail') or ''})".strip()
        add(key, reason, detail, MELON_ARTIST.format(melon_id) if melon_id else "")
    for kind, a, b, note in dups:
        if kind in WEAK_DUP_KINDS:
            continue
        for me, other in ((a, b), (b, a)):
            name = (teams.get(other) or {}).get("display_name") or other
            add(me, "duplicate", f"'{name}'({other})와 같은 팀일 수 있음 — {kind}{f' · {note}' if note else ''}")
    for key, detail in old.items():
        add(key, "established", detail)

    big = 10 ** 9
    return sorted(rows.values(), key=lambda r: (int(r["priority"]), r["is_outcome"] != "1",
                                                int(r["rank"]) if r["rank"] else big, r["team_key"], r["reason"]))


def write_csv(rows: Sequence[dict], path: Path = OUT) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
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


def old_flags(scope: Iterable[str], as_of: str, key_of: Callable[[str], str]) -> Dict[str, str]:
    """기성 의심 — newcomer_audit 의 출처별 가장 이른 날짜 규칙을 그대로 쓴다. 원본이 없으면 빈 결과."""
    try:
        import newcomer_audit as na
        ev = na.earliest_by_source(na.gather_rows(key_of))
    except (OSError, ValueError, KeyError):
        return {}
    out = {}
    for key in scope:
        flag = na.flag_old(ev.get(key, {}), as_of) if ev.get(key) else None
        if flag:
            srcs = "·".join(flag["old_sources"])
            sure = "출처 2곳 이상" if flag["sure"] else "출처 1곳"
            out[key] = f"가장 이른 기록 {flag['earliest']} ({srcs}) — {na.YEARS}년보다 이름, {sure}"
    return out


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
    old = old_flags(ranked, as_of or "2026-01-01", key_of) if (STATE / "itunes.json").exists() else {}
    rows = build_queue(scope, teams, outcomes, best_links(links_rows), artists, review, dups, old, key_of)
    found = len(rows)
    rows = drop_confirmed(rows, _json(CONFIRMED, {}).get("confirmed", {}))
    write_csv(rows)
    counts: Dict[str, int] = {}
    for r in rows:
        counts[r["reason_label"]] = counts.get(r["reason_label"], 0) + 1
    print(f"✅ 검수 목록 {len(rows)}줄 · 팀 {len({r['team_key'] for r in rows})} / 대상 {len(scope)} "
          f"({', '.join(f'{k} {v}' for k, v in counts.items())})"
          f"{f' · 사람이 확인해 뺀 줄 {found - len(rows)}' if found != len(rows) else ''} → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
