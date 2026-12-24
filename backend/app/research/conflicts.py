from __future__ import annotations

import re

from app.db import get_conn, row_to_dict
from app.research.claims import extract_collection_claims, list_claims
from app.timeutil import utc_now

TOPICS = {
    "lead concentration": re.compile(r"\blead\b", re.IGNORECASE),
    "turbidity": re.compile(r"\bturbidity\b|\bntu\b", re.IGNORECASE),
    "monitoring sites": re.compile(r"\bmonitoring sites\b", re.IGNORECASE),
    "filtration upgrade": re.compile(r"\bfiltration upgrade\b|\bcommission", re.IGNORECASE),
}
UNIT_NUMBER = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:parts per billion|ppb|ntu|percent|monitoring sites)",
    re.IGNORECASE,
)
PLAIN_NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b")
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
ORDINAL = re.compile(r"\b\d+(?:st|nd|rd|th)\b", re.IGNORECASE)
MONTH = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\b",
    re.IGNORECASE,
)


def _figures(text: str) -> frozenset[str]:
    unit_values = UNIT_NUMBER.findall(text)
    if unit_values:
        return frozenset(unit_values)
    cleaned = ORDINAL.sub(" ", text)
    cleaned = YEAR.sub(" ", cleaned)
    return frozenset(PLAIN_NUMBER.findall(cleaned))


def _months(text: str) -> frozenset[str]:
    return frozenset(month.lower() for month in MONTH.findall(text))


def list_conflicts(collection_id: int) -> list[dict]:
    claims = {claim["id"]: claim for claim in list_claims(collection_id)}
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM conflicts WHERE collection_id = ? ORDER BY id",
            (collection_id,),
        ).fetchall()
    payload = []
    for row in rows:
        item = row_to_dict(row) or {}
        item["claim_a"] = claims.get(item["claim_a_id"])
        item["claim_b"] = claims.get(item["claim_b_id"])
        payload.append(item)
    return payload


def find_conflicts(collection_id: int) -> list[dict]:
    claims = [claim for claim in list_claims(collection_id) if claim["origin"] == "extracted"]
    if not claims:
        claims = [
            claim
            for claim in extract_collection_claims(collection_id)
            if claim["origin"] == "extracted"
        ]
    seen: set[tuple[str, int, int]] = set()
    with get_conn() as conn:
        conn.execute("DELETE FROM conflicts WHERE collection_id = ?", (collection_id,))
        for topic, pattern in TOPICS.items():
            related = [claim for claim in claims if pattern.search(claim["text"])]
            for index, left in enumerate(related):
                for right in related[index + 1 :]:
                    if left["document_id"] == right["document_id"]:
                        continue
                    left_figures, right_figures = _figures(left["text"]), _figures(right["text"])
                    left_months, right_months = _months(left["text"]), _months(right["text"])
                    if topic == "filtration upgrade" and left_months and right_months:
                        left_figures = frozenset()
                        right_figures = frozenset()
                    key = (
                        topic,
                        tuple(sorted(left_figures | left_months)),
                        tuple(sorted(right_figures | right_months)),
                    )
                    if key in seen or (
                        topic,
                        key[2],
                        key[1],
                    ) in seen:
                        continue
                    reasons = []
                    if left_figures and right_figures and left_figures != right_figures:
                        reasons.append(
                            "Different figures: "
                            f"{', '.join(sorted(left_figures))} versus {', '.join(sorted(right_figures))}."
                        )
                    if left_months and right_months and left_months != right_months:
                        reasons.append(
                            "Different dates: "
                            f"{', '.join(sorted(left_months))} versus {', '.join(sorted(right_months))}."
                        )
                    if not reasons:
                        continue
                    seen.add(key)
                    seen.add((topic, key[2], key[1]))
                    conn.execute(
                        """
                        INSERT INTO conflicts (
                            collection_id, claim_a_id, claim_b_id, topic, reason, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            collection_id,
                            left["id"],
                            right["id"],
                            topic,
                            " ".join(reasons)
                            + " Both passages are shown so the disagreement can be inspected. Matched text is not treated as verified information.",
                            utc_now(),
                        ),
                    )
    return list_conflicts(collection_id)
