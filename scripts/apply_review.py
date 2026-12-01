"""검수 결과 반영 — 앱 #/review '검수 결과 내보내기' CSV 를 읽어 다음 단계로 넘긴다 (2026-11-29).

    python3 scripts/apply_review.py ~/Downloads/review_results_2026-11-29.csv
    python3 scripts/apply_review.py 파일.csv --dry-run      # 아무것도 쓰지 않고 요약만
    pbpaste | python3 scripts/apply_review.py --paste        # 채팅에 붙여 넣은 글(앱 '결과 복사')을 그대로 — 인사말·코드 울타리가 섞여도 읽음
    python3 scripts/apply_review.py 파일.csv --out-dir /tmp/x  # 리허설: 결과를 그 폴더에만 (실제 records/·config/ 는 그대로)

하는 일 (설정 파일은 자동으로 고치지 않는다 — 사람이 고친 값은 근거와 함께 사람이 넣는다):
  (a) 누적      records/review_results/results.csv — 팀·이유마다 가장 최근 판정 (커밋 안 되는 폴더, 메모 포함)
                판정 없이 메모만 남긴 줄은 records/review_results/notes.csv (판단 기준 질문 → scripts/review_learn.py)
  (b) 적용 제안  records/review_results/apply_suggestions.json · .md — 고칠 것이 생긴 판정을 설정 파일별로
        신인 미확인 '틀림' · 기성 의심 '맞음'  → config/debut_overrides.json
        연결 애매 '틀림' · 표본 링크 '틀림'    → config/link_blocklist.json
        중복 의심 '맞음' → config/artist_aliases.json aliases / '틀림'(다른 팀) → distinct
        동명 위험 '맞음'                      → config/artist_aliases.json platform_ids
        장르 '틀림' · 표본 장르 '틀림'         → config/genre_overrides.json
      제안마다 draft(읽어 낸 값)와 needs(사람이 채울 것 — 근거 링크 등)를 적는다. 확인 후 직접 설정에 옮긴다.
  (c) 확인 완료  config/review_confirmed.json — '맞음' 판정(팀|이유 → 확인 날짜, 메모는 넣지 않음).
                scripts/review_queue.py 가 읽어 다음 검수 목록에서 뺀다(핵심 값이 바뀌면 다시 뜬다 — 문장만 바뀐 것은 안 뜬다).
  (d) 표본 정확도 config/quality_sample_results.json — 달·항목별 맞음/틀림/모름 수 → scripts/quality_scorecard.py 정확도.
같은 파일을 여러 번 넣어도 결과가 같다(누적본에서 매번 다시 계산).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quality_tags as qt  # noqa: E402
import review_queue as rq  # noqa: E402

COLUMNS = ["team_key", "display_name", "reason", "reason_label", "verdict", "verdict_label", "memo", "detail", "checked_at",
           "key_hash", "sub_keys"]   # key_hash·sub_keys = 선택 칸(핵심 값 지문 — 옛 내보내기 파일에는 없음)
VERDICTS = {"right": "맞음", "wrong": "틀림", "unsure": "모름"}
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
MEMO_DATE = re.compile(r"((?:19|20)\d{2})(?:[-./년]\s?(\d{1,2}))?(?:[-./월]\s?(\d{1,2}))?")
DETAIL_DATE = re.compile(r"가장 이른 기록 (\d{4}-\d{2}-\d{2})")
HANDLE = re.compile(r"@([A-Za-z0-9_.]+)")
URL = re.compile(r"https?://\S+")
NAMESAKE_IDS = re.compile(r"\b(melon|spotify)[: ]([A-Za-z0-9]+(?:, ?[A-Za-z0-9]+)*)")   # 'melon:895389' · 'melon 2190397, 5213636'
OTHER_KEY = re.compile(r"'[^']*'\(([^)]+)\)와 같은 팀")
PLATFORM_HOSTS = (("melon.com", "melon"), ("spotify.com", "spotify"), ("youtube.com", "youtube"), ("instagram.com", "instagram"))

# (이유, 판정) → (설정 파일, 할 일, 사람이 채울 것)
RULES: Dict[Tuple[str, str], Tuple[str, str, Tuple[str, ...]]] = {
    ("newcomer_unverified", "wrong"): ("config/debut_overrides.json", "확인한 데뷔일 적기", ("debut", "evidence")),
    ("established", "right"): ("config/debut_overrides.json", "기성 팀 — 확인한 데뷔일 적기", ("evidence",)),
    ("sample_debut", "wrong"): ("config/debut_overrides.json", "표본에서 데뷔일이 틀림 — 맞는 날짜 적기", ("debut", "evidence")),
    ("link_mid", "wrong"): ("config/link_blocklist.json", "틀린 연결 막기", ("reason",)),
    ("sample_link", "wrong"): ("config/link_blocklist.json", "표본에서 연결이 틀림 — 막기", ("reason",)),
    ("duplicate", "right"): ("config/artist_aliases.json#aliases", "같은 팀으로 묶기", ("main", "evidence")),
    ("duplicate", "wrong"): ("config/artist_aliases.json#distinct", "다른 팀으로 표시(다시 안 뜨게)", ("evidence",)),
    ("namesake", "right"): ("config/artist_aliases.json#platform_ids", "동명이인 — 맞는 플랫폼 번호 고정", ("id", "evidence")),
    ("display_name", "right"): ("config/artist_aliases.json#aliases", "화면 이름을 공식 표기로(display)", ("main", "evidence")),
    ("genre", "wrong"): ("config/genre_overrides.json", "확인한 장르 갈래 적기", ("genre", "evidence")),
    ("sample_genre", "wrong"): ("config/genre_overrides.json", "표본에서 장르가 틀림 — 맞는 갈래 적기", ("genre", "evidence")),
    ("sample_lineup", "wrong"): ("data/raw 공연 원본·수집 규칙", "출연 기록이 틀림 — 원본 줄과 수집기 규칙 확인", ("원인",)),
    ("sample_outcome", "wrong"): ("data/raw 정답 원본", "정답 기록이 틀림 — 원본 줄(프로그램·결과·발표일) 확인", ("원인",)),
    ("venue", "right"): ("config/venue_aliases.json", "같은 공연장 — 다른 표기로 묶기 (넣은 뒤 kopis_venue_link --redo --apply, "
                         "collect_kopis --rebuild)", ()),
    ("venue", "wrong"): ("config/venues_kr.json (kopis_venue_link)", "다른 공연장 — KOPIS 시설을 새 공연장으로 넣게 표시", ()),
    ("venue_type", "wrong"): ("config/venues_kr.json · config/venue_capacity.json",
                              "공연장 종류·수용 인원 고치기 — type 에 '수동:' 근거로, 수용 인원은 venue_capacity(출처·확인 날짜·확신도)", ("type", "capacity")),
}


@dataclass(frozen=True)
class Paths:
    store: Path = qt.ROOT / "records" / "review_results"
    confirmed: Path = rq.CONFIRMED
    sample: Path = qt.CONFIG / "quality_sample_results.json"
    yt_search: Path = rq.STATE / "yt_search.json"   # 보류한 유튜브 검색 채널 (yt_channel_search) — 확인 줄에 채널 번호를 붙일 때 읽음


# ---------- 순수 함수 (tests/test_apply_review.py) ----------
def parse_reason(reason: str) -> Tuple[str, str, str]:
    """'sample_debut@2026-11' → ('sample', 'debut', '2026-11') · 'genre' → ('queue', 'genre', '')."""
    m = re.fullmatch(r"sample_([a-z_]+)@(\d{4}-\d{2})", reason or "")
    return ("sample", m.group(1), m.group(2)) if m else ("queue", reason or "", "")


def clean_rows(rows: Iterable[Mapping], today: str) -> Tuple[List[dict], int]:
    """쓸 수 있는 줄만 — 팀·이유가 있고 판정이 맞음/틀림/모름. 날짜 꼴이 아니면 오늘로. (줄들, 버린 수)"""
    out, dropped = [], 0
    for r in rows:
        if not (r.get("team_key") or "").strip() or not (r.get("reason") or "").strip() or r.get("verdict") not in VERDICTS:
            dropped += 1
            continue
        at = r.get("checked_at") or ""
        out.append({**{c: str(r.get(c) or "") for c in COLUMNS}, "verdict_label": VERDICTS[r["verdict"]],
                    "checked_at": at if DATE.fullmatch(at) else today})
    return out, dropped


def note_rows(rows: Iterable[Mapping], today: str) -> List[dict]:
    """판정 없이 메모만 남긴 줄 — 판단 기준 질문일 때가 많다(예: '데뷔는 됐지만 안 뜬 팀은 신인인가?'). 버리지 않고 따로 쌓는다."""
    out = []
    for r in rows:
        if r.get("verdict") or not (r.get("memo") or "").strip():
            continue
        if not (r.get("team_key") or "").strip() or not (r.get("reason") or "").strip():
            continue
        at = r.get("checked_at") or ""
        out.append({**{c: str(r.get(c) or "") for c in COLUMNS}, "checked_at": at if DATE.fullmatch(at) else today})
    return out


def merge_results(old: Iterable[Mapping], new: Iterable[Mapping]) -> List[dict]:
    """팀·이유마다 한 줄 — 확인 날짜가 더 늦은 쪽(같으면 새로 넣은 쪽)."""
    by: Dict[Tuple[str, str], dict] = {}
    for r in old:
        by[(r["team_key"], r["reason"])] = dict(r)
    for r in new:
        k = (r["team_key"], r["reason"])
        if k not in by or r["checked_at"] >= by[k]["checked_at"]:
            by[k] = dict(r)
    return sorted(by.values(), key=lambda r: (r["team_key"], r["reason"]))


def _memo_date(memo: str) -> str:
    m = MEMO_DATE.search(memo or "")
    return f"{m.group(1)}-{int(m.group(2) or 1):02d}-{int(m.group(3) or 1):02d}" if m else ""


def _link_ref(detail: str) -> Tuple[str, str]:
    """근거 문장에서 (플랫폼, 계정·주소) 읽기 — 못 읽으면 ('', '')."""
    url = URL.search(detail or "")
    if url:
        ref = url.group(0).rstrip(").,")
        return next((p for host, p in PLATFORM_HOSTS if host in ref), ""), ref
    h = HANDLE.search(detail or "")
    return ("instagram", h.group(1)) if h else ("", "")


def _draft(base: str, r: Mapping) -> dict:
    draft: dict = {"team_key": r["team_key"], "checked": r["checked_at"]}
    if base in ("newcomer_unverified", "sample_debut"):
        draft["debut"] = _memo_date(r["memo"])
    elif base == "established":
        m = DETAIL_DATE.search(r["detail"])
        draft["debut"] = _memo_date(r["memo"]) or (m.group(1) if m else "")
    elif base in ("link_mid", "sample_link"):
        draft["platform"], draft["ref"] = _link_ref(r["detail"])
    elif base == "namesake":                              # 붙어 있던 번호 = 막을(not) 후보. 맞는 번호(id)와 근거는 사람이 채운다
        m = NAMESAKE_IDS.search(r["detail"])
        if m:
            draft["platform"], draft["not"] = m.group(1), re.findall(r"[A-Za-z0-9]{5,}", m.group(2))
    elif base == "duplicate":
        m = OTHER_KEY.search(r["detail"])
        draft["other_key"] = m.group(1) if m else ""
    elif base in ("genre", "sample_genre"):
        draft["genre_hint"] = r["memo"]
    elif base == "venue_type":
        draft.update({"venue": str(r["team_key"]).split(":", 1)[-1], "memo": r.get("memo", "")})
    elif base == "venue":
        kopis, _, ours = (r.get("display_name") or "").partition(" ↔ ")
        draft.update({"venue": ours.strip(), "variants": [kopis.strip()] if kopis.strip() else [],
                      "reason": f"KOPIS 공연시설 '{kopis.strip()}'와 주소 같음 — 사람 확인 {r['checked_at']}"})
    return draft


def suggestions(rows: Iterable[Mapping]) -> List[dict]:
    """고칠 것이 생긴 판정 → 설정 파일별 적용 제안. 읽어 낸 값은 draft 에, 사람이 채울 것은 needs 에."""
    out = []
    for r in rows:
        kind, item, _month = parse_reason(r["reason"])
        base = f"sample_{item}" if kind == "sample" else item
        rule = RULES.get((base, r["verdict"]))
        if not rule:
            continue
        target, todo, needs = rule
        draft = _draft(base, r)
        missing = [n for n in needs if not draft.get(n)]
        out.append({"target": target, "todo": todo, "team_key": r["team_key"], "display_name": r["display_name"],
                    "reason": r["reason"], "reason_label": r["reason_label"], "verdict": r["verdict"], "memo": r["memo"],
                    "detail": r["detail"], "checked_at": r["checked_at"], "draft": draft, "needs": missing})
    return out


def _sub_keys(raw: str) -> List[dict]:
    try:
        items = json.loads(raw) if raw else []
    except ValueError:
        return []
    return [x for x in items if isinstance(x, dict) and x.get("reason") and x.get("key_hash")] if isinstance(items, list) else []


def _youtube_channel(row: Mapping, yt_pending: Optional[Mapping[str, Mapping]]) -> str:
    """'연결 애매' 줄의 근거 문장에 그 팀의 지금 보류 채널 이름이 적혀 있으면 그 채널 번호, 아니면 ''."""
    e = (yt_pending or {}).get(row.get("team_key") or "") or {}
    cid = str(e.get("channel_id") or "")
    if not (cid and e.get("pending")) or parse_reason(row.get("reason") or "")[1] != "link_mid":
        return ""
    return cid if f"유튜브 채널 '{e.get('title') or cid}'" in str(row.get("detail") or "") else ""


def confirmed_entries(rows: Iterable[Mapping], yt_pending: Optional[Mapping[str, Mapping]] = None) -> Dict[str, dict]:
    """'맞음'으로 확인된 검수 목록 줄 → {팀|이유: {checked, key_hash, detail_hash}} (표본 줄·메모는 넣지 않음).
    key_hash = 핵심 값 지문(문장이 바뀌어도 같음), detail_hash = 옛 방식(문장 지문, 옛 내보내기 파일용으로 같이 적음).
    합쳐 보이던 줄(sub_keys)은 담긴 이유마다 따로 적는다."""
    out: Dict[str, dict] = {}
    for r in rows:
        if r["verdict"] != "right" or parse_reason(r["reason"])[0] != "queue":
            continue
        entry = {"checked": r["checked_at"]}
        if r.get("key_hash"):
            entry["key_hash"] = r["key_hash"]
        cid = _youtube_channel(r, yt_pending)
        if cid:
            entry["youtube"] = cid                 # 다른 연결 애매와 합쳐져 지문이 달라도 collect_yt_channels 가 이 채널을 다시 쓰게
        out[f"{r['team_key']}|{r['reason']}"] = {**entry, "detail_hash": rq.detail_hash(r["detail"])}
        for sub in _sub_keys(r.get("sub_keys") or ""):
            out.setdefault(f"{r['team_key']}|{sub['reason']}", {"checked": r["checked_at"], "key_hash": sub["key_hash"]})
    return out


def sample_summary(rows: Iterable[Mapping]) -> Dict[str, Dict[str, Dict[str, int]]]:
    """표본 검사 줄 → {달: {항목: {right, wrong, unsure}}}."""
    out: Dict[str, Dict[str, Dict[str, int]]] = {}
    for r in rows:
        kind, item, month = parse_reason(r["reason"])
        if kind == "sample":
            out.setdefault(month, {}).setdefault(item, {"right": 0, "wrong": 0, "unsure": 0})[r["verdict"]] += 1
    return out


def render_md(items: Sequence[Mapping], today: str) -> str:
    lines = [f"# 검수 결과 적용 제안 ({today})", "",
             "> scripts/apply_review.py 가 만든 목록입니다. 설정 파일은 자동으로 바뀌지 않습니다 — 근거를 확인한 뒤 직접 옮깁니다.", ""]
    if not items:
        lines.append("적용할 것이 없습니다.")
    for target in sorted({s["target"] for s in items}):
        group = [s for s in items if s["target"] == target]
        lines += [f"## {target} ({len(group)}건)", "", "| 팀 | 이유 · 판정 | 할 일 | 읽어 낸 값 | 채울 것 | 메모 |", "|---|---|---|---|---|---|"]
        for s in group:
            draft = ", ".join(f"{k}={v}" for k, v in s["draft"].items() if v and k not in ("team_key", "checked"))
            cells = [f"{s['display_name']} (`{s['team_key']}`)", f"{s['reason_label']} · {VERDICTS[s['verdict']]}", s["todo"],
                     draft or "—", ", ".join(s["needs"]) or "—", s["memo"] or "—"]
            lines.append("| " + " | ".join(c.replace("|", "\\|").replace("\n", " ") for c in cells) + " |")
        lines.append("")
    return "\n".join(lines) + "\n"


# ---------- 실행 ----------
def parse_pasted(text: str) -> List[dict]:
    """채팅에 붙여 넣은 글 → 검수 줄. 앞뒤 인사말·코드 울타리(```)·BOM·CRLF·둥근 따옴표·탭 구분을 견딘다.
    머리글(team_key 로 시작하는 줄)부터 읽고, 머리글이 없으면 빈 목록. 칸 안의 쉼표·따옴표·줄바꿈은 CSV 규칙 그대로."""
    body = (text or "").replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")
    body = body.replace("“", '"').replace("”", '"')
    lines = body.split("\n")
    start = next((i for i, line in enumerate(lines) if line.strip().startswith("team_key")), None)
    if start is None:
        return []
    lines = [line for line in lines[start:] if not line.strip().startswith("```")]
    sep = "\t" if "\t" in lines[0] and "," not in lines[0] else ","
    rows = list(csv.DictReader(io.StringIO("\n".join(lines)), delimiter=sep))
    return [{str(k).strip(): (v or "").strip() for k, v in r.items() if k} for r in rows
            if (r.get("team_key") or "").strip() and (r.get("reason") or "").strip()]   # 뒤에 붙은 인사말 줄은 칸이 모자라 빠진다


def apply(src: Path, paths: Paths, today: str, dry_run: bool = False) -> dict:
    return apply_rows(qt.read_csv(src), paths, today, dry_run)


def apply_rows(raw_rows: Iterable[Mapping], paths: Paths, today: str, dry_run: bool = False) -> dict:
    raw_rows = list(raw_rows)
    new, dropped = clean_rows(raw_rows, today)
    notes_new = note_rows(raw_rows, today)
    dropped -= len(notes_new)                      # 메모만 남긴 줄은 버린 게 아니라 notes.csv 로 간다
    notes = merge_results(qt.read_csv(paths.store / "notes.csv"), notes_new)
    results = merge_results(qt.read_csv(paths.store / "results.csv"), new)
    items = suggestions(results)
    old_conf = qt.read_json(paths.confirmed, {})
    # 누적본(records/)은 내 컴퓨터에만 있다 — 없어져도 예전 확인·표본 결과가 지워지지 않게 옛 값 위에 덮는다
    undone = {f"{r['team_key']}|{r['reason']}" for r in results if r["verdict"] != "right"}
    confirmed = {k: v for k, v in {**old_conf.get("confirmed", {}), **confirmed_entries(results, qt.read_json(paths.yt_search, {}))}.items() if k not in undone}
    months = {**qt.read_json(paths.sample, {}).get("months", {}), **sample_summary(results)}
    summary = {"rows": len(new), "dropped": dropped, "notes": len(notes_new),
               "memos": sum(1 for r in new if r["memo"].strip()) + len(notes_new), "total": len(results), "suggestions": len(items),
               "confirmed": len(confirmed), "sample": months}
    if dry_run:
        return summary
    qt.write_csv(results, paths.store / "results.csv", COLUMNS)
    if notes:
        qt.write_csv(notes, paths.store / "notes.csv", COLUMNS)   # 메모만 남긴 줄 (판단 기준 질문 → scripts/review_learn.py '사람이 정할 기준')
    qt.write_json({"generated": today, "suggestions": items}, paths.store / "apply_suggestions.json")
    (paths.store / "apply_suggestions.md").write_text(render_md(items, today), encoding="utf-8")
    qt.write_json({"_설명": old_conf.get("_설명") or CONFIRMED_NOTE, "updated": today,
                   "confirmed": dict(sorted(confirmed.items()))}, paths.confirmed)
    qt.write_json({"_설명": SAMPLE_NOTE, "updated": today, "months": summary["sample"]}, paths.sample)
    return summary


CONFIRMED_NOTE = ("사람이 #/review 에서 '맞음'으로 확인한 검수 줄 (scripts/apply_review.py 가 씀, scripts/review_queue.py 가 읽어 "
                  "다음 검수 목록에서 뺌). 키 = 팀 키|이유 코드, checked = 확인 날짜, key_hash = 확인 당시 핵심 값 지문(문장이 바뀌어도 같음), detail_hash = 옛 방식(근거 문장 지문) — "
                  "핵심 값(첫 포착일·대표 장르·계정·번호 등)이 바뀌면 다시 검수 목록에 뜬다. 메모는 넣지 않는다(공개 저장소).")
SAMPLE_NOTE = ("정확도 표본 검사 결과 (scripts/apply_review.py 가 누적본에서 매번 다시 계산, scripts/quality_scorecard.py 가 읽음). "
               "months = 달 → 항목(debut·genre·link·lineup·outcome) → 맞음(right)·틀림(wrong)·모름(unsure) 수. "
               "정확도 = right / (right + wrong).")


def rehearsal_paths(out_dir: Path) -> Paths:
    """리허설·시험용 — 결과를 모두 그 폴더에 쓴다(실제 records/·config/ 는 건드리지 않음)."""
    return Paths(store=out_dir / "review_results", confirmed=out_dir / "review_confirmed.json", sample=out_dir / "quality_sample_results.json")


def _shown(path: Path) -> str:
    try:
        return str(path.relative_to(qt.ROOT))
    except ValueError:
        return path.name


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="#/review 검수 결과 반영 (내려받은 CSV 또는 채팅에 붙인 글)")
    ap.add_argument("csv", type=Path, nargs="?", help="앱에서 내려받은 검수 결과 CSV")
    ap.add_argument("--paste", action="store_true", help="표준 입력으로 받은 글(앱 '결과 복사'를 붙인 것)을 읽는다")
    ap.add_argument("--out-dir", type=Path, help="리허설: 결과를 모두 이 폴더에 쓴다 (실제 records/·config/ 는 그대로)")
    ap.add_argument("--dry-run", action="store_true", help="쓰지 않고 요약만")
    args = ap.parse_args(argv)
    if args.paste:
        rows = parse_pasted(sys.stdin.read())
    elif args.csv and args.csv.exists():
        rows = qt.read_csv(args.csv)
    else:
        print("❌ 읽을 것이 없어요 — CSV 파일 경로를 주거나, --paste 로 붙여 넣은 글을 표준 입력에 넣어 주세요", file=sys.stderr)
        return 1
    paths = rehearsal_paths(args.out_dir) if args.out_dir else Paths()
    s = apply_rows(rows, paths, date.today().isoformat(), dry_run=args.dry_run)
    if not s["rows"] and not s["notes"]:
        print("❌ 읽을 수 있는 검수 줄이 없어요 (첫 줄이 칸 이름이어야 해요: " + ", ".join(COLUMNS[:9]) + ")", file=sys.stderr)
        return 1
    print(f"{'(미리 보기) ' if args.dry_run else '✅ '}검수 {s['rows']}줄 반영 (버린 줄 {s['dropped']}) · 누적 {s['total']}줄 · "
          f"적용 제안 {s['suggestions']}건 · 확인 완료 {s['confirmed']}건 · 메모만 {s['notes']}줄{' · 리허설 폴더' if args.out_dir else ''}")
    if not args.dry_run and s["suggestions"]:
        print(f"   → 적용 제안: {_shown(paths.store / 'apply_suggestions.md')} (확인 후 설정 파일에 직접 옮기기)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
