from __future__ import annotations

import re

from app.db import get_conn, row_to_dict
from app.research.claims import extract_collection_claims, list_claims
from app.timeutil import utc_now

TOPICS = {
    "lead concentration": re.compile(r"\blead\b", re.IGNORECASE),
    "turbidity": re.compile(r"\bturbidity\b|\bntu\b", re.IGNORECASE),
    "monitoring sites": re.compile(r"\bmonitoring sites\b|\bsites\b", re.IGNORECASE),
    "filtration upgrade": re.compile(r"\bfiltration upgrade\b|\bcommission", re.IGNORECASE),
}
NUMBER = re.compile(r"\d+(?:\.\d+)?")
MONTH = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\b",
    re.IGNORECASE,
)


def _signature(text: str) -> tuple[frozenset[str], frozenset[str]]:
    return frozenset(NUMBER.findall(text)), frozenset(month.lower() for month in MONTH.findall(text))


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
    claims = list_claims(collection_id)
    if not claims:
        claims = extract_collection_claims(collection_id)
    extracted = [claim for claim in claims if claim["origin"] == "extracted"]
    with get_conn() as conn:
        conn.execute("DELETE FROM conflicts WHERE collection_id = ?", (collection_id,))
        for topic, pattern in TOPICS.items():
            related = [claim for claim in extracted if pattern.search(claim["text"])]
            for index, left in enumerate(related):
                left_numbers, left_months = _signature(left["text"])
                for right in related[index + 1 :]:
                    if left["document_id"] == right["document_id"]:
                        continue
                    right_numbers, right_months = _signature(right["text"])
                    reasons = []
                    if left_numbers and right_numbers and left_numbers != right_numbers:
                        reasons.append(
                            f"Different figures: {', '.join(sorted(left_numbers))} versus {', '.join(sorted(right_numbers))}."
                        )
                    if left_months and right_months and left_months != right_months:
                        reasons.append(
                            f"Different dates: {', '.join(sorted(left_months))} versus {', '.join(sorted(right_months))}."
                        )
                    if not reasons:
                        continue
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
