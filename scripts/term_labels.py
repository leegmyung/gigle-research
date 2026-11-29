"""데이터 글에 쓰는 등급·크기 말 — 앱 docs/app/easy_terms.js(VENUE_SIZE·OUTCOME_GRADE)와 같은 글자 (2026-11-29 용어 통일).

알림(build_alerts.py)·사건 기록(event_stars.py)이 '(L급)'·'(S)'·'S등급' 대신 처음부터 이 말을 쓴다.
데이터 코드(tier S·M·L·XL, grade S·A·B)는 그대로. 두 곳 글자가 같은지는 tests/test_term_labels.py 가 본다.
"""
from __future__ import annotations

from typing import Optional

VENUE_SIZE = {"S": "소형", "M": "중형", "L": "대형", "XL": "초대형"}
OUTCOME_GRADE = {"S": "최상위 상", "A": "주요 상", "B": "일반 상"}


def size_label(code: Optional[str]) -> str:
    """공연장 크기 코드 → '소형'… (모르면 '크기 모름')"""
    return VENUE_SIZE.get(str(code or "").strip().upper(), "크기 모름")


def grade_label(code: Optional[str]) -> str:
    """수상·선정 등급 코드 → '최상위 상'… (모르는 코드는 '')"""
    return OUTCOME_GRADE.get(str(code or "").strip().upper(), "")
