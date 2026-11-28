"""벅스 앨범 상세에서 장르 받기 — 과거 발매 목록(bugs_history)에는 장르 칸이 없어서 (2026-11-29).

    .venv/bin/python scripts/collect_bugs_genre.py              # 상위 300 + 정답 팀 중 장르가 짐작·빈칸인 팀
    .venv/bin/python scripts/collect_bugs_genre.py --top 1000   # 대상을 상위 1000 까지 넓힘
    .venv/bin/python scripts/collect_bugs_genre.py --max 60     # 이번에 읽을 앨범 수 상한

왜: 멜론·스포티파이 프로필이 없는 팀도 벅스에 낸 앨범이 있으면 그 앨범 상세 화면에 장르가 적혀 있다.
무엇을: 대상 팀의 가장 최근 벅스 앨범부터(팀당 --per-team 장) 상세 화면을 열어 '장르' 칸만 읽는다.
       벅스는 robots.txt 가 일반 수집을 막아 aside 브라우저로 읽는다(collect_platforms.py 의 상세 읽기·파서를 그대로 씀).
결과: data/raw/raw_kr_release_<날짜>_bugs_genre.csv — 원래 발매 줄을 그대로 복사하고 genre 칸만 채운 줄.
      (같은 앨범 줄이 두 번 들어가도 신호 뷰가 UNION 으로 한 번만 센다 — 매일 수집의 겹치는 줄과 같은 방식)
      다음 적재(load_pg) → 랩 내보내기(export_lab_data) 때 팀 장르가 '플랫폼 장르(profile)' 확신도로 채워진다.
상태: data/raw/state/bugs_genre.json — 읽은 앨범 번호 → {checked, genre} (다시 읽지 않음. 장르가 '인디'뿐이면 다음 앨범을 읽음)
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_platforms as cp  # noqa: E402
import genre as genre_mod  # noqa: E402
import quality_tags as qt  # noqa: E402

STATE_FILE = qt.STATE / "bugs_genre.json"
CONFIRMED = {"profile", "press"}        # 이미 플랫폼·기사로 확인된 장르 — 더 읽을 필요 없음
PER_TEAM = 2
MAX_ALBUMS = 400
Rows = Dict[str, List[dict]]


# ---------- 순수 함수 (tests/test_collect_bugs_genre.py) ----------
def useful(genre: str) -> bool:
    """장르 지도에서 갈래가 나오는 태그인가 ('인디'·'가요' 같은 판 표시뿐이면 아님)."""
    return bool(genre_mod.bucket_of(genre or ""))


def pick_albums(scope: Sequence[str], teams: Mapping[str, Mapping], releases: Iterable[Mapping], state: Mapping[str, Mapping],
                per_team: int = PER_TEAM, limit: int = MAX_ALBUMS) -> Rows:
    """읽을 앨범 {앨범 번호: 그 앨범의 원본 줄들} — 장르가 짐작·빈칸인 대상 팀의 최근 앨범부터.
    이미 발매 줄이나 읽은 앨범에서 갈래가 나온 팀은 건너뛰고, 읽었지만 쓸 장르가 없던 앨범은 세지 않고 그다음 앨범으로."""
    wanted = [k for k in scope if k in teams and (teams[k] or {}).get("genre_confidence") not in CONFIRMED]
    by_team: Dict[str, Dict[str, List[dict]]] = {}
    known: set = set()
    for r in releases:
        key, album = r.get("artist_key") or "", str(r.get("source_id") or "")
        if not key or not album:
            continue
        by_team.setdefault(key, {}).setdefault(album, []).append(dict(r))
        if useful(r.get("genre") or "") or useful((state.get(album) or {}).get("genre", "")):
            known.add(key)
    out: Rows = {}
    for key in wanted:
        if key in known:
            continue
        albums = sorted(by_team.get(key, {}).items(), key=lambda kv: max(x.get("released_at") or "" for x in kv[1]), reverse=True)
        for album, rows in [(a, rows) for a, rows in albums if a not in state][:per_team]:
            if len(out) >= limit and album not in out:
                return out
            out.setdefault(album, []).extend(r for r in rows if r["artist_key"] == key or album not in out)
    return out


def genre_rows(rows_by_album: Mapping[str, Sequence[Mapping]], genres: Mapping[str, str], collected_at: str) -> List[dict]:
    """상세에서 장르를 읽은 앨범의 원본 줄 복사본(중복 없이) — genre·collected_at 만 바꿈. 장르를 못 읽은 앨범은 뺌."""
    out, seen = [], set()
    for album, rows in rows_by_album.items():
        if not genres.get(album):
            continue
        for r in rows:
            k = (album, r.get("artist_text"), r.get("released_at"))
            if k not in seen:
                seen.add(k)
                out.append({**{c: r.get(c, "") for c in cp.COLUMNS}, "genre": genres[album], "collected_at": collected_at})
    return out


def update_state(state: Mapping[str, Mapping], genres: Mapping[str, str], today: str) -> Dict[str, dict]:
    return {**{k: dict(v) for k, v in state.items()}, **{a: {"checked": today, "genre": g} for a, g in genres.items()}}


# ---------- 읽기·실행 ----------
def read_details(album_ids: Sequence[str], run=cp.run_repl) -> Dict[str, str]:
    """앨범 번호 → 장르 글자('' = 화면에 없음). aside 호출 1번에 DETAIL_BATCH 장씩, 실패한 묶음은 건너뛴다."""
    out: Dict[str, str] = {}
    for i in range(0, len(album_ids), cp.DETAIL_BATCH):
        batch = list(album_ids[i:i + cp.DETAIL_BATCH])
        try:
            pages = run(cp._detail_js("bugs", batch)) or {}
        except Exception as e:  # noqa: BLE001 — aside 연결 끊김·시간 초과는 그 묶음만 건너뛰고 계속
            print(f"⚠️ 상세 읽기 실패({len(batch)}장, 다음 묶음으로): {e}", file=sys.stderr)
            continue
        for album in batch:
            page = pages.get(album) or ""
            if page:                                     # 빈 화면(막힘·시간 초과)은 '읽음'으로 치지 않는다
                out[album] = cp.parse_bugs_detail(page).get("genre", "")
        print(f"   {min(i + cp.DETAIL_BATCH, len(album_ids))}/{len(album_ids)}장 시도 · 읽은 것 {len(out)}", flush=True)
    return out


def load_releases() -> List[dict]:
    key_of = qt.make_key_of()
    rows: List[dict] = []
    for f in sorted(qt.RAW.glob("raw_kr_release_*bugs*.csv")):
        rows += [{**r, "artist_key": key_of(r.get("artist_text") or "") or r.get("artist_key", "")} for r in qt.read_csv(f)]
    return rows


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="벅스 앨범 상세에서 장르 받기 (aside 브라우저)")
    ap.add_argument("--top", type=int, default=qt.TOP_N, help="대상 = 상위 N 후보 + 정답 팀 (기본 300)")
    ap.add_argument("--per-team", type=int, default=PER_TEAM)
    ap.add_argument("--max", type=int, default=MAX_ALBUMS, help="이번에 읽을 앨범 수 상한")
    ap.add_argument("--dry-run", action="store_true", help="읽을 앨범 수만 보여 줌")
    args = ap.parse_args(argv)
    _as_of, _ranks, scope, _outcomes = qt.load_scope(args.top)
    teams = {r["team_key"]: r for r in qt.read_csv(qt.LAB / "teams.csv")}
    state = qt.read_json(STATE_FILE, {})
    picked = pick_albums(scope, teams, load_releases(), state, args.per_team, args.max)
    team_n = len({r["artist_key"] for rows in picked.values() for r in rows} & set(scope))
    print(f"대상 {len(scope)}팀 중 벅스 앨범으로 장르를 확인할 팀 {team_n}곳 · 읽을 앨범 {len(picked)}장")
    if args.dry_run or not picked:
        return 0
    now = datetime.now(cp.KST)
    genres = read_details(list(picked))
    rows = genre_rows(picked, genres, now.strftime("%Y-%m-%dT%H:%M:%S+09:00"))
    qt.write_json(update_state(state, genres, now.strftime("%Y-%m-%d")), STATE_FILE)
    path = cp.write_csv(rows, qt.RAW, now.strftime("%Y-%m-%d"), "bugs_genre") if rows else None
    got = {r["artist_key"] for r in rows if useful(r["genre"])} & set(scope)
    print(f"✅ 앨범 {len(genres)}장 읽음 · 장르 있는 줄 {len(rows)} · 갈래가 나온 팀 {len(got)}/{team_n}"
          + (f" → {path.relative_to(qt.ROOT)}" if path else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
