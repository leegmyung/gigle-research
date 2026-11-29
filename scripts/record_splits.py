"""원본 줄 단위 이름 분리 — config/artist_aliases.json 의 record_splits (2026-11-29).

- 왜: 이름 키는 끝 괄호를 떼고 만들어서 '아토(Atto)'(2016 데뷔 듀오)와 '아토 (ATO)'(2024 데뷔 3인조)가 같은 키 `아토`가 된다.
  distinct(다른 팀)도 이름 키로 비교해서 가를 수 없다. 그래서 '이 글 주소의 이 이름' 한 줄만 다른 이름으로 바꿔 적재한다.
- 항목: url(원본 글 주소) · artist_text(원본에 적힌 이름 그대로) · as(바꿀 이름 — 이름 키가 달라야 함) · reason · evidence · checked.
- 쓰는 곳: load_pg.normalize_row(DB 적재), feature_lab_release.load_applications(응모 원본 직접 읽기).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Iterable, Tuple

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "artist_aliases.json"
REQUIRED = ("url", "artist_text", "as", "reason", "evidence", "checked")

Splits = Dict[Tuple[str, str], str]


def index(entries: Iterable[dict]) -> Splits:
    """항목 목록 → {(글 주소, 원본 이름): 바꿀 이름}."""
    return {(e["url"].strip(), e["artist_text"].strip()): e["as"].strip() for e in entries}


def load(path: Path = CONFIG) -> Splits:
    """설정 파일의 record_splits → 색인. 파일이 없으면 빈 dict, 항목에 필수 칸이 비면 ValueError."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    entries = data.get("record_splits") or []
    for i, e in enumerate(entries):
        missing = [k for k in REQUIRED if not e.get(k)]
        if missing:
            raise ValueError(f"{path} record_splits 항목 {i + 1}: {', '.join(missing)} 가 비어 있음")
    return index(entries)


def apply(row: dict, splits: Splits) -> dict:
    """원본 한 줄 → 글 주소·이름이 맞으면 이름만 바꾼 새 줄, 아니면 그대로(같은 객체)."""
    new = splits.get(((row.get("url") or "").strip(), (row.get("artist_text") or "").strip()))
    return dict(row, artist_text=new, artist_key="") if new else row
