"""사람 판정에서 검수 규칙 배우기 (2026-11-29).

    python3 scripts/review_learn.py             # → config/review_rules.json · docs/review_rules.md
    python3 scripts/review_learn.py --dry-run   # 쓰지 않고 요약만

재료(사람 판정만 규칙을 켤 수 있음):
  사람 판정   records/review_results/results.csv (맞음·틀림·모름 — 내 컴퓨터에만) + config/review_confirmed.json ('맞음' 확인)
  작업자 판정 config/review_web_checks.json (작업자가 웹 검색으로 푼 줄) — 따로 세는 참고 수치, 규칙을 켜지 못하고 어긋나면 '보류'만 건다
줄마다 특징을 뽑는다(review_queue 가 이미 아는 값: 이유, 근거 종류 — 프로필 유무·발매 기록·첫 포착 출처·KOPIS만·짐작 장르·
인스타 이름 일치·같은 이름 공연장 등). 판정 기록에 근거 문장이 없으면 git 에 남은 옛 검수 목록에서 찾는다.
(이유, 특징 하나) · (이유, 특징 묶음 전체)마다 사람 판정 수와 일치율을 세고, 판정 5건 이상 + 일치율 Wilson 95% 하한 0.85 이상이면 '켜짐'.
scripts/review_queue.py 가 켜진 규칙에 맞는 새 줄을 자동으로 푼다(auto_resolve) — 10%(규칙마다 최소 1줄)는 '점검용'으로 남긴다.
점검 줄을 사람이 뒤집으면 그 규칙은 꺼지고(disabled, 날짜·줄 기록) 다시 켜지지 않는다 — 다시 켜는 건 사람이 결정.
메모 원문은 공개 파일에 넣지 않는다. 메모 중 판단 기준을 묻는 것(물음표 등)은 docs/review_rules.md '사람이 정할 기준'에 모은다(연락처·주소는 지움).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "docs" / "lab" / "data"
RULES_JSON = ROOT / "config" / "review_rules.json"
RULES_MD = ROOT / "docs" / "review_rules.md"
STORE = ROOT / "records" / "review_results"
QUEUE_PATH = "docs/lab/data/review_queue.csv"

MIN_N = 5                 # 규칙을 켜려면 사람 판정(맞음+틀림) 5건 이상
MIN_LOWER = 0.85          # 일치율 Wilson 95% 하한
Z = 1.96
AUDIT_SHARE = 0.10        # 자동으로 푼 줄 중 점검용으로 남기는 몫 (규칙마다 최소 1줄)
WORKER_MIN = 5            # 작업자 판정이 이만큼 있고
WORKER_HOLD_RATE = 0.7    # 규칙과 같은 쪽이 이보다 적으면 '보류'
NEWCOMER_YEARS = 3        # 신인 = 최근 3년 안 데뷔 (review_data.js VERDICT_HELP)
ESTABLISHED_YEARS = 5
MAX_HISTORY = 60          # git 에서 읽을 옛 검수 목록 수
QUESTION_MAX = 140

VERDICT_LABEL = {"right": "맞음", "wrong": "틀림", "unsure": "모름"}
REASON_LABEL = {"established": "기성 의심", "namesake": "동명 위험", "duplicate": "중복 의심", "link_mid": "연결 애매",
                "newcomer_unverified": "신인 미확인", "display_name": "표시 이름 이상", "genre": "장르 추정·빈칸",
                "venue": "공연장 짝 확인", "venue_type": "공연장 종류·크기 확인"}
FEATURE_LABEL = {
    ("kind", "profileless"): "프로필 없음", ("kind", "unverified"): "데뷔 근거 부족", ("release", "none"): "발매 기록 없음",
    ("release", "has"): "발매 기록 있음", ("bugs", "yes"): "벅스 발매 기록", ("bugs", "no"): "벅스 기록 없음",
    ("gig_only", "yes"): "공연 신호만", ("gig_only", "no"): "공연 밖 신호도", ("kopis_only", "yes"): "KOPIS만",
    ("kopis_only", "no"): "KOPIS 밖 출처도", ("kind", "instagram"): "인스타 연결", ("kind", "alias_conflict"): "같은 별칭 여러 팀",
    ("kind", "mid_keys"): "여러 표기 묶음", ("kind", "ig_multiple"): "인스타 계정 여러 개", ("ig_name_match", "yes"): "인스타 이름 일치",
    ("ig_name_match", "no"): "인스타 이름 다름", ("name_overlap", "yes"): "같은 이름 공연장", ("name_overlap", "no"): "이름 다른 공연장",
    ("kind", "major_agency"): "대형 기획사 프로필", ("kind", "multi_ids"): "플랫폼 번호 여러 개",
}
FEATURE_NAME = {"first_source": "첫 포착", "confidence": "장르 근거", "genre": "장르", "n_sources": "독립 출처", "first_kind": "가장 이른 기록",
                "missing": "빠진 값", "issue": "이름 문제", "kind": "종류"}
CONFIDENCE_WORDS = {"blank": "빈칸", "inferred": "짐작", "inferred_low": "약한 짐작", "review": "리뷰로 짐작"}
GENRE_FAMILY = {"rock": ("록·밴드",), "metal": ("록·밴드", "메탈"), "punk": ("록·밴드", "펑크"), "hiphop": ("힙합", "힙합·R&B"),
                "rnb": ("R&B·소울", "힙합·R&B"), "folk": ("포크·싱어송라이터",), "electronic": ("일렉트로닉",), "jazz": ("재즈",)}
IG_SUFFIX = re.compile(r"(official|offcl|band|music|kr|_)+$")
SCRUB = [re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), re.compile(r"https?://\S+"), re.compile(r"\d{2,4}-\d{3,4}-\d{4}")]
QUESTION = re.compile(r"[?？]|인가요?|일까|기준|해야 ?하나|맞나요")


# ---------- 특징 ----------
def _norm(s: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]", "", str(s or "").lower())


def _common(a: str, b: str, size: int = 3) -> bool:
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    return any(a[i:i + size] in b for i in range(len(a) - size + 1))


def _ig_match(handle: str, row: Mapping, team: Mapping) -> str:
    h = _norm(IG_SUFFIX.sub("", str(handle).lower()).strip("._"))
    names = [_norm(team.get("display_name") or ""), _norm(row.get("display_name") or ""), _norm(row.get("team_key") or "")]
    return "yes" if h and any(n and min(len(h), len(n)) >= 3 and (h in n or n in h) for n in names) else "no"


def row_features(row: Mapping, team: Mapping, ctx: Mapping) -> Dict[str, str]:
    """검수 줄 하나의 특징 {이름: 값}. 표본 줄·모르는 이유는 {} (규칙 대상 아님)."""
    reason, detail = str(row.get("reason") or ""), str(row.get("detail") or "")
    team, ctx = team or {}, ctx or {}
    if reason == "newcomer_unverified":
        kind = "profileless" if "프로필 없음" in detail else "unverified" if "신인 확인 안 됨" in detail else \
            ("profileless" if team.get("profile_status") == "unknown" else "unverified")
        branches = tuple(ctx.get("branches") or ())
        f = {"kind": kind, "release": "has" if (team.get("first_release") or "").strip() else "none",
             "bugs": "yes" if "벅스 발매 기록" in detail else "no"}
        if branches:
            f["gig_only"] = "yes" if set(branches) == {"공연"} else "no"
        if ctx.get("first_source"):
            f["first_source"] = str(ctx["first_source"])
            f["kopis_only"] = "yes" if ctx.get("kopis_only") else "no"
        return f
    if reason == "genre":
        m = re.search(r"장르 '(.+?)'는 짐작", detail)
        blank = "빈칸" in detail
        return {"confidence": "blank" if blank else (team.get("genre_confidence") or "inferred"),
                "genre": "(빈칸)" if blank else (m.group(1) if m else str(team.get("primary_genre") or ""))}
    if reason == "link_mid":
        m = re.search(r"인스타 @([A-Za-z0-9_.]+)", detail)
        if m and "연결 확신" in detail:
            return {"kind": "instagram", "ig_name_match": _ig_match(m.group(1), row, team)}
        kind = "alias_conflict" if "같은 별칭" in detail else "ig_multiple" if "계정 여러" in detail else "mid_keys"
        return {"kind": kind}
    if reason == "duplicate":
        m = re.search(r"— (.+?)(?: · |$)", detail)
        return {"kind": m.group(1).strip() if m else ""}
    if reason == "established":
        m = re.search(r"독립 출처 (\d+)곳", detail)
        n = int(m.group(1)) if m else 0
        k = re.search(r"— ([^(]+)\(", detail)
        return {"n_sources": "3+" if n >= 3 else str(n), "first_kind": k.group(1).strip() if k else ""}
    if reason == "namesake":
        return {"kind": "major_agency" if "대형 기획사" in detail else "multi_ids"}
    if reason == "venue":
        kopis, _, ours = str(row.get("display_name") or "").partition(" ↔ ")
        return {"name_overlap": "yes" if _common(kopis, ours) else "no"}
    if reason == "venue_type":
        return {"missing": detail.split(" — ")[0].strip()}
    if reason == "display_name":
        return {"issue": detail.split(" — ")[-1].strip()}
    return {}


def team_context(signals: Iterable[Mapping]) -> Dict[str, dict]:
    """signals.csv → 팀마다 {branches(갈래들), first_source(가장 이른 신호 출처), kopis_only}."""
    by: Dict[str, dict] = {}
    for s in signals:
        k = s.get("team_key") or ""
        d = by.setdefault(k, {"branches": set(), "sources": set(), "first": ("9999", "")})
        d["branches"].add(s.get("branch") or "")
        d["sources"].add(s.get("source") or "")
        day = s.get("signal_date") or "9999"
        if day < d["first"][0]:
            d["first"] = (day, s.get("source") or "")
    return {k: {"branches": tuple(sorted(b for b in d["branches"] if b)), "first_source": d["first"][1],
                "kopis_only": d["sources"] == {"kopis"}} for k, d in by.items()}


# ---------- 판정 모으기 ----------
def worker_verdict(reason: str, note: str, today: str, guessed: str = "") -> str:
    """작업자 웹 확인 한 줄 → 그 이유의 판정(right·wrong) — 읽을 수 없으면 ''. guessed = 그 줄의 짐작 장르(장르 줄만)."""
    n, year = str(note or ""), int(today[:4])
    g = re.search(r"풀림 — 장르 ([a-z-]+)", n)
    if reason == "genre" and g and guessed:
        return "right" if guessed in GENRE_FAMILY.get(g.group(1), ()) else "wrong"
    m = re.search(r"데뷔 ((?:19|20)\d{2})", n)
    if reason == "newcomer_unverified":
        if "기성" in n or "해외 팀" in n:
            return "wrong"
        if "신인 맞음" in n or "신인으로 보임" in n:
            return "right"
        if m and ("풀림" in n or "확인" in n):
            return "right" if int(m.group(1)) >= year - NEWCOMER_YEARS else "wrong"
        return ""
    if reason == "established":
        if "신인 맞음" in n or "신인으로" in n:
            return "wrong"
        if "기성 확인" in n:
            return "right"
        if m and "풀림" in n:
            return "right" if int(m.group(1)) < year - ESTABLISHED_YEARS else "wrong"
        return ""
    pairs = {"link_mid": (("맞는 연결",), ("다른 팀", "틀린 연결")), "namesake": (("동명이인 맞음", "다른 사람"), ("동명이인 아님",)),
             "duplicate": (("같은 팀",), ("다른 팀",)), "venue": (("같은 공연장",), ("다른 공연장",)), "genre": (("장르 맞음",), ())}
    right, wrong = pairs.get(reason, ((), ()))
    if any(w in n for w in wrong):
        return "wrong"
    return "right" if any(w in n for w in right) else ""


def _record(key: str, row: Mapping, verdict: str, teams: Mapping, ctx: Mapping) -> Optional[dict]:
    team_key, _, reason = key.rpartition("|")
    if reason not in REASON_LABEL:
        return None
    full = {"team_key": team_key, "reason": reason, "detail": "", "display_name": "", **dict(row)}
    return {"key": key, "reason": reason, "verdict": verdict,
            "features": row_features(full, teams.get(team_key) or {}, ctx.get(team_key) or {})}


def human_records(results: Iterable[Mapping], confirmed: Mapping[str, Mapping], history: Mapping[str, Mapping],
                  teams: Mapping[str, Mapping], ctx: Mapping[str, Mapping]) -> List[dict]:
    """사람 판정 → [{key, reason, verdict, features}]. 누적본(results) 우선, 확인 완료 표의 나머지는 '맞음'."""
    out: Dict[str, dict] = {}
    for r in results:
        if r.get("verdict") not in VERDICT_LABEL:
            continue
        key = f"{r.get('team_key')}|{r.get('reason')}"
        row = {**(history.get(key) or {}), **{k: v for k, v in r.items() if v}}
        rec = _record(key, row, r["verdict"], teams, ctx)
        if rec:
            out[key] = rec
    for key in confirmed:
        if key not in out:
            rec = _record(key, history.get(key) or {}, "right", teams, ctx)
            if rec:
                out[key] = rec
    return [out[k] for k in sorted(out)]


def worker_records(checks: Mapping[str, Mapping], history: Mapping[str, Mapping], teams: Mapping[str, Mapping],
                   ctx: Mapping[str, Mapping], today: str) -> List[dict]:
    recs = []
    for key, c in sorted(checks.items()):
        row = history.get(key) or {}
        reason = key.rpartition("|")[2]
        guessed = row_features({**row, "reason": reason}, teams.get(key.rpartition("|")[0]) or {}, {}).get("genre", "") if reason == "genre" else ""
        rec = _record(key, row, worker_verdict(reason, c.get("note", ""), today, guessed), teams, ctx)
        if rec:
            recs.append(rec)
    return recs


# ---------- 규칙 ----------
def wilson_lower(agree: int, n: int, z: float = Z) -> float:
    if n <= 0:
        return 0.0
    p = agree / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round((centre - margin) / (1 + z * z / n), 3)


def rule_id(reason: str, features: Mapping[str, str]) -> str:
    return f"{reason}:" + "&".join(f"{k}={v}" for k, v in sorted(features.items()))


def _rule_sets(rec: Mapping) -> List[Dict[str, str]]:
    f = rec["features"]
    singles = [{k: v} for k, v in sorted(f.items())]
    return singles + ([dict(f)] if len(f) > 1 else [])


def describe(reason: str, features: Mapping[str, str]) -> str:
    parts = [REASON_LABEL.get(reason, reason)]
    for k, v in sorted(features.items()):
        parts.append(FEATURE_LABEL.get((k, v)) or f"{FEATURE_NAME.get(k, k)} {CONFIDENCE_WORDS.get(v, v)}")
    return " · ".join(parts)


def _needs_fix(reason: str, verdict: str) -> bool:
    """그 판정이 설정 파일 수정을 부르는지 (apply_review.RULES) — 그런 규칙은 자동으로 풀지 않고 사람이 본다."""
    import apply_review as ar
    return (reason, verdict) in ar.RULES


def _status(rid: str, n: int, lower: float, w_n: int, w_rate: Optional[float], disabled: Mapping) -> str:
    if rid in disabled:
        return "disabled"
    if n < MIN_N or lower < MIN_LOWER:
        return "off"
    return "hold" if w_n >= WORKER_MIN and w_rate is not None and w_rate < WORKER_HOLD_RATE else "on"


def _count(records: Sequence[Mapping], worker: Sequence[Mapping]) -> Dict[str, dict]:
    stats: Dict[str, dict] = {}
    for src, recs in (("human", records), ("worker", worker)):
        for rec in recs:
            for feats in _rule_sets(rec):
                rid = rule_id(rec["reason"], feats)
                s = stats.setdefault(rid, {"reason": rec["reason"], "features": feats,
                                           "human": {"right": 0, "wrong": 0, "unsure": 0}, "worker": {"right": 0, "wrong": 0, "unread": 0}})
                v = rec["verdict"] if rec["verdict"] in s[src] else ("unread" if src == "worker" else "unsure")
                s[src][v] += 1
    return stats


def _flips(records: Sequence[Mapping], audits: Iterable[Mapping], disabled: Mapping, today: str) -> Dict[str, dict]:
    """점검(자동으로 푼) 줄을 사람이 다르게 판정했으면 그 규칙을 끈다 — 끈 기록은 계속 남는다."""
    out = dict(disabled)
    human_by_key = {r["key"]: r["verdict"] for r in records}
    for a in audits:
        hv = human_by_key.get(a.get("key", ""))
        if hv in ("right", "wrong") and hv != a.get("verdict") and a.get("rule") not in out:
            out[a["rule"]] = {"date": today, "key": a["key"], "predicted": a.get("verdict"), "human": hv}
    return out


def build_rules(records: Sequence[Mapping], worker: Sequence[Mapping], previous: Mapping, today: str,
                audits: Iterable[Mapping] = ()) -> dict:
    disabled = _flips(records, audits, previous.get("disabled") or {}, today)
    prev_on = {r["id"]: r.get("enabled_on") for r in previous.get("rules") or [] if r.get("status") == "on"}
    rules = []
    for rid, s in _count(records, worker).items():
        h, w = s["human"], s["worker"]
        n = h["right"] + h["wrong"]
        verdict = "right" if h["right"] >= h["wrong"] else "wrong"
        agree, lower = h[verdict], wilson_lower(h[verdict], n)
        w_n = w["right"] + w["wrong"]
        w_rate = round(w[verdict] / w_n, 3) if w_n else None
        status = _status(rid, n, lower, w_n, w_rate, disabled)
        if n + h["unsure"] < 2 and w_n < WORKER_MIN and status == "off":
            continue                                    # 근거가 거의 없는 규칙은 적지 않음
        rule = {"id": rid, "reason": s["reason"], "label": describe(s["reason"], s["features"]), "features": s["features"],
                "verdict": verdict, "n": n, "agree": agree, "rate": round(agree / n, 3) if n else 0.0, "lower": lower,
                "status": status, "needs_fix": _needs_fix(s["reason"], verdict), "human": h, "worker": w, "worker_rate": w_rate}
        if status == "on":
            rule["enabled_on"] = prev_on.get(rid) or today
        rules.append(rule)
    order = {"on": 0, "hold": 1, "disabled": 2, "off": 3}
    rules.sort(key=lambda r: (order[r["status"]], -r["n"], r["id"]))
    counts = {"human": len(records), "human_by_verdict": {v: sum(1 for r in records if r["verdict"] == v) for v in VERDICT_LABEL},
              "worker": len(worker), "worker_read": sum(1 for r in worker if r["verdict"] in ("right", "wrong")),
              "on": sum(1 for r in rules if r["status"] == "on"),
              "auto": sum(1 for r in rules if r["status"] == "on" and not r["needs_fix"]),
              "hold": sum(1 for r in rules if r["status"] == "hold")}
    return {"_설명": NOTE, "updated": today,
            "thresholds": {"min_n": MIN_N, "min_lower": MIN_LOWER, "audit_share": AUDIT_SHARE, "worker_hold_rate": WORKER_HOLD_RATE},
            "counts": counts, "rules": rules, "disabled": dict(sorted(disabled.items()))}


NOTE = ("사람 판정에서 배운 검수 규칙 (scripts/review_learn.py 가 씀, scripts/review_queue.py 가 읽어 맞는 새 줄을 자동으로 풂). "
        "status: on = 켜짐(사람 판정 5건 이상, 일치율 Wilson 95% 하한 0.85 이상) · hold = 작업자 웹 확인과 어긋나 보류 · "
        "disabled = 점검 줄에서 사람이 뒤집어 꺼짐(사람이 다시 켜기 전까지) · off = 근거 부족. needs_fix = 그 판정이 설정 수정을 불러 자동으로 풀지 않음. "
        "human = 사람 판정 수, worker = 작업자(웹 검색) 판정 수 — 참고만. 메모 원문은 넣지 않는다.")


def _match(row_feats: Mapping[str, str], rule: Mapping) -> bool:
    return bool(rule.get("features")) and all(row_feats.get(k) == v for k, v in rule["features"].items())


def _order(key: str) -> str:
    return hashlib.sha1(key.encode("utf-8")).hexdigest()


def _audit_note(rule: Mapping) -> str:
    label = rule.get("label") or describe(rule["reason"], rule["features"])
    return f"점검용 — 사람 판정 {rule['n']}건에서 배운 규칙({label})이 '{VERDICT_LABEL[rule['verdict']]}'으로 풀었어요. 다르면 바로잡아 주세요"


def auto_resolve(rows: Sequence[Mapping], rules: Mapping, teams: Mapping[str, Mapping],
                 ctx: Mapping[str, Mapping], today: str = "") -> Tuple[List[dict], dict]:
    """켜진 규칙(설정 수정이 필요 없는 판정)에 맞는 줄을 푼다. 규칙마다 10%(최소 1줄)는 점검용으로 남기고 auto_rule 칸에 이유를 적는다.
    두 규칙이 서로 다른 판정을 내리거나, 그 줄의 작업자 웹 확인(web_note)이 규칙과 다르면 풀지 않는다. (남길 줄, {resolved, audit})"""
    day = today or date.today().isoformat()
    live = [r for r in (rules or {}).get("rules") or [] if r.get("status") == "on" and not _needs_fix(r["reason"], r["verdict"])]
    if not live:
        return [dict(r) for r in rows], {"resolved": [], "audit": []}
    picked: Dict[str, Tuple[dict, List[str]]] = {}
    for r in rows:
        feats = row_features(r, teams.get(r.get("team_key")) or {}, ctx.get(r.get("team_key")) or {})
        hits = [x for x in live if x["reason"] == r.get("reason") and _match(feats, x)]
        if not hits or len({x["verdict"] for x in hits}) > 1:
            continue
        wv = worker_verdict(str(r.get("reason") or ""), str(r.get("web_note") or ""), day, feats.get("genre", ""))
        if wv and wv != hits[0]["verdict"]:
            continue                                      # 이 줄은 작업자가 웹에서 다르게 확인함 — 사람이 본다
        best = max(hits, key=lambda x: (len(x["features"]), x["lower"], x["id"]))
        picked.setdefault(best["id"], (best, []))[1].append(f"{r.get('team_key')}|{r.get('reason')}")
    resolved, audit, notes = [], [], {}
    for rid, (rule, keys) in sorted(picked.items()):
        keys = sorted(keys, key=_order)
        take = max(1, math.ceil(len(keys) * AUDIT_SHARE))
        for i, k in enumerate(keys):
            (audit if i < take else resolved).append({"key": k, "rule": rid, "verdict": rule["verdict"], "n": rule["n"]})
            if i < take:
                notes[k] = _audit_note(rule)
    gone = {x["key"] for x in resolved}
    kept = []
    for r in rows:
        k = f"{r.get('team_key')}|{r.get('reason')}"
        if k not in gone:
            kept.append({**r, "auto_rule": notes[k]} if k in notes else dict(r))
    return kept, {"resolved": sorted(resolved, key=lambda x: x["key"]), "audit": sorted(audit, key=lambda x: x["key"])}


def load_rules(path: Path = RULES_JSON) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---------- 사람이 정할 기준·문서 ----------
def _scrub(text: str) -> str:
    out = str(text or "").replace("\n", " ").strip()
    for p in SCRUB:
        out = p.sub("[지움]", out)
    return out[:QUESTION_MAX] + ("…" if len(out) > QUESTION_MAX else "")


def criteria_from(rows: Iterable[Mapping]) -> List[dict]:
    """메모 중 판단 기준을 묻는 것(물음표·'~인가'·'기준' 등) → 사람이 정할 기준 목록. 자동 규칙으로 만들지 않는다."""
    out, seen = [], set()
    for r in rows:
        memo = str(r.get("memo") or "")
        key = f"{r.get('team_key')}|{r.get('reason')}"
        if not memo.strip() or not QUESTION.search(memo) or key in seen:
            continue
        seen.add(key)
        out.append({"team_key": r.get("team_key", ""), "display_name": r.get("display_name") or r.get("team_key", ""),
                    "reason": r.get("reason", ""), "question": _scrub(memo), "checked_at": r.get("checked_at", "")})
    return out


def _cell(s: object) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def _table(rules: Sequence[Mapping], extra: str = "") -> List[str]:
    head = "| 규칙 | 판정 | 사람 판정 (맞음/틀림/모름) | 일치율 | 하한 | 작업자 판정 (맞음/틀림) |" + (f" {extra} |" if extra else "")
    lines = [head, "|" + "---|" * (6 + (1 if extra else 0))]
    for r in rules:
        h, w = r["human"], r["worker"]
        cells = [r["label"], VERDICT_LABEL[r["verdict"]], f"{h['right']}/{h['wrong']}/{h['unsure']}", f"{r['rate']:.0%}",
                 f"{r['lower']:.2f}", f"{w['right']}/{w['wrong']}"] + ([r.get("_extra", "")] if extra else [])
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    return lines


def _criteria_lines(criteria: Sequence[Mapping]) -> List[str]:
    lines = [f"## 사람이 정할 기준 ({len(criteria)}건)", "",
             "> 메모로 받은 판단 기준 질문이에요. 정의를 바꾸는 일이라 자동 규칙으로 만들지 않아요 — 사용자가 정하면 PROJECT.md 결정에 적어요.", ""]
    if not criteria:
        return lines + ["없어요."]
    return lines + ["| 팀 | 이유 | 질문 | 날짜 |", "|---|---|---|---|"] + [
        f"| {_cell(q['display_name'])} | {REASON_LABEL.get(q['reason'], q['reason'])} | {_cell(q['question'])} | {q.get('checked_at', '')} |"
        for q in criteria]


def render_md(rules: Mapping, criteria: Sequence[Mapping]) -> str:
    all_rules = rules.get("rules") or []
    c = rules.get("counts") or {}
    hv = c.get("human_by_verdict") or {}
    on = [{**r, "_extra": ("사람이 고침(설정 수정 필요)" if r.get("needs_fix") else "자동으로 풂") + f" · {r.get('enabled_on', '')}"}
          for r in all_rules if r["status"] == "on"]
    lines = ["# 검수 규칙 — 사람 판정에서 배운 것", "",
             f"> scripts/review_learn.py 가 만든 문서예요 ({rules.get('updated', '')}). 사람 판정 {c.get('human', 0)}건 "
             f"(맞음 {hv.get('right', 0)} · 틀림 {hv.get('wrong', 0)} · 모름 {hv.get('unsure', 0)}) · "
             f"작업자 웹 확인 {c.get('worker', 0)}건(판정 읽힘 {c.get('worker_read', 0)}) — 작업자 판정은 참고만.",
             f"> 켜는 조건: 사람 판정(맞음+틀림) {MIN_N}건 이상, 일치율의 Wilson 95% 하한 {MIN_LOWER} 이상. 작업자 판정은 규칙을 켜지 못하고, "
             f"{WORKER_MIN}건 이상이 규칙과 {WORKER_HOLD_RATE:.0%} 미만으로 같으면 '보류'만 걸어요.",
             f"> 켜진 규칙에 맞는 새 줄은 검수 목록에서 빠지고(docs/lab/data/review_auto.json rule_auto), 규칙마다 {AUDIT_SHARE:.0%}(최소 1줄)는 "
             "'점검용'으로 남아요. 점검 줄을 사람이 뒤집으면 그 규칙은 꺼져요.", "", f"## 켜진 규칙 ({len(on)}개)", ""]
    lines += _table(on, "처리 · 켠 날짜") if on else ["아직 없어요 — 사람 판정이 더 쌓이면 켜져요."]
    held = [r for r in all_rules if r["status"] == "hold"]
    lines += ["", f"## 보류 — 작업자 웹 확인과 어긋남 ({len(held)}개)", ""] + (_table(held) if held else ["없어요."])
    dis = rules.get("disabled") or {}
    lines += ["", f"## 꺼진 규칙 — 점검에서 사람이 뒤집음 ({len(dis)}개)", ""]
    lines += ["| 규칙 | 꺼진 날 | 뒤집힌 줄 | 규칙 판정 → 사람 판정 |", "|---|---|---|---|"] + [
        f"| {_cell(rid)} | {d.get('date', '')} | {_cell(d.get('key', ''))} | {VERDICT_LABEL.get(d.get('predicted'), '')} → "
        f"{VERDICT_LABEL.get(d.get('human'), '')} |" for rid, d in dis.items()] if dis else ["없어요."]
    near = [r for r in all_rules if r["status"] == "off" and r["n"] >= 2][:15]
    lines += ["", "## 근거가 아직 모자란 규칙 (사람 판정 많은 순 15개)", ""] + (_table(near) if near else ["없어요."])
    return "\n".join(lines + [""] + _criteria_lines(criteria)) + "\n"


# ---------- 읽기·실행 ----------
def _csv_rows(text: str) -> List[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def _read_csv(path: Path) -> List[dict]:
    try:
        return _csv_rows(path.read_text(encoding="utf-8-sig"))
    except OSError:
        return []


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def queue_history(root: Path = ROOT, limit: int = MAX_HISTORY) -> Dict[str, dict]:
    """git 에 남은 옛 검수 목록 + 지금 파일 → {팀|이유: 가장 최근 줄}. git 이 없으면 지금 파일만."""
    out: Dict[str, dict] = {}
    try:
        revs = subprocess.run(["git", "log", f"-{limit}", "--format=%h", "--", QUEUE_PATH], cwd=root, capture_output=True,
                              text=True, timeout=30).stdout.split()
        for rev in reversed(revs):
            text = subprocess.run(["git", "show", f"{rev}:{QUEUE_PATH}"], cwd=root, capture_output=True, text=True, timeout=30).stdout
            for r in _csv_rows(text):
                out[f"{r.get('team_key')}|{r.get('reason')}"] = r
    except (OSError, subprocess.SubprocessError):
        pass
    for r in _read_csv(root / QUEUE_PATH):
        out[f"{r.get('team_key')}|{r.get('reason')}"] = r
    return out


def learn(today: str, dry_run: bool = False) -> dict:
    teams = {r["team_key"]: r for r in _read_csv(LAB / "teams.csv")}
    ctx = team_context(_read_csv(LAB / "signals.csv"))
    history = queue_history()
    results = _read_csv(STORE / "results.csv")
    recs = human_records(results, _read_json(ROOT / "config" / "review_confirmed.json", {}).get("confirmed", {}), history, teams, ctx)
    work = worker_records(_read_json(ROOT / "config" / "review_web_checks.json", {}).get("checks", {}), history, teams, ctx, today)
    auto = _read_json(LAB / "review_auto.json", {}).get("rule_auto") or {}
    audits = list(auto.get("audit") or []) + list(auto.get("resolved") or [])
    rules = build_rules(recs, work, _read_json(RULES_JSON, {}), today, audits)
    criteria = criteria_from(_read_csv(STORE / "notes.csv") + results)
    if not dry_run:
        RULES_JSON.write_text(json.dumps(rules, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        RULES_MD.write_text(render_md(rules, criteria), encoding="utf-8")
    return {**rules["counts"], "criteria": len(criteria), "examples": [r["label"] for r in rules["rules"] if r["status"] == "on"][:5],
            "held": [r["label"] for r in rules["rules"] if r["status"] == "hold"][:5]}


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="사람 검수 판정에서 규칙 배우기")
    ap.add_argument("--dry-run", action="store_true", help="쓰지 않고 요약만")
    args = ap.parse_args(argv)
    s = learn(date.today().isoformat(), args.dry_run)
    print(f"{'(미리 보기) ' if args.dry_run else '✅ '}사람 판정 {s['human']}건 · 작업자 판정 {s['worker']}건(참고) → "
          f"켜진 규칙 {s['on']}개(자동으로 푸는 것 {s['auto']}개) · 보류 {s['hold']}개 · 사람이 정할 기준 {s['criteria']}건"
          + (f"\n   켜짐 예: {' / '.join(s['examples'])}" if s["examples"] else "")
          + (f"\n   보류 예: {' / '.join(s['held'])}" if s["held"] else ""))
    return 0


sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    sys.exit(main())
