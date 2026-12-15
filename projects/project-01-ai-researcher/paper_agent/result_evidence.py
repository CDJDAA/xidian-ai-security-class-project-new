"""Verify proposed experimental claims against researcher-supplied records."""

import json
import math
import re
from pathlib import Path


def _is_number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def load_records(path: Path) -> dict:
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, dict) or not records:
        raise ValueError("Result evidence must be a nonempty object keyed by metric ID")
    for metric, record in records.items():
        if (
            not metric.strip()
            or not isinstance(record, dict)
            or not _is_number(record.get("value"))
            or any(
                not isinstance(record.get(field), str) or not record[field].strip()
                for field in ("unit", "source")
            )
        ):
            raise ValueError(f"Invalid result evidence for {metric!r}")
    return records


def verify_claims(response: str | None, records: dict) -> dict:
    """Return the audit of one response. An unparseable response approves no claims."""
    payload = (response or "").strip()
    fenced = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", payload, re.DOTALL | re.IGNORECASE)
    if fenced:
        payload = fenced[1]
    try:
        result = json.loads(payload)
    except ValueError:
        result = None
    claims = result.get("claims") if isinstance(result, dict) else None
    if not isinstance(claims, list):
        return {"status": "invalid_response", "accepted": [], "rejected": []}

    accepted = []
    rejected = []
    seen = set()
    for index, claim in enumerate(claims):
        reason = "invalid_claim"
        if isinstance(claim, dict):
            metric = claim.get("metric")
            value = claim.get("value")
            unit = claim.get("unit")
            if isinstance(metric, str) and _is_number(value) and isinstance(unit, str):
                record = records.get(metric)
                if record is None:
                    reason = "unknown_metric"
                elif unit != record["unit"]:
                    reason = "unit_mismatch"
                elif value != record["value"]:
                    reason = "value_mismatch"
                elif metric in seen:
                    reason = "duplicate_metric"
                else:
                    seen.add(metric)
                    accepted.append({
                        "metric": metric,
                        "value": record["value"],
                        "unit": record["unit"],
                        "source": record["source"],
                    })
                    continue
        rejected.append({"index": index, "reason": reason})
    return {"status": "verified", "accepted": accepted, "rejected": rejected}


_TEX_ESCAPES = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "#": r"\#", "$": r"\$",
    "%": r"\%", "&": r"\&", "_": r"\_", "^": r"\textasciicircum{}",
    "~": r"\textasciitilde{}",
}


def render_verified_section(audit: dict) -> str:
    lines = [r"\section{Experiments}"]
    rows = audit["accepted"]
    if rows:
        lines.append(r"\subsection{Verified numerical results}")
    else:
        rows = audit["record_only"]
        lines.extend([
            r"\subsection{Numerical results from supplied records}",
            "No model-proposed value was verified. The values below come directly from the supplied records.",
        ])
    for index, row in enumerate(rows, start=1):
        metric = "".join(_TEX_ESCAPES.get(char, char) for char in row["metric"])
        unit = "".join(_TEX_ESCAPES.get(char, char) for char in row["unit"])
        lines.append(r"\noindent " + f"{metric}: {row['value']} ({unit}). "
                     + f"Evidence E{index} (see result evidence audit)." + r"\par")
    return "\n".join(lines) + "\n"


def finalize_audit(response: str | None, records: dict) -> dict:
    audit = verify_claims(response, records)
    audit["record_only"] = (
        [] if audit["accepted"] else [
            {"metric": metric, **{field: row[field] for field in ("value", "unit", "source")}}
            for metric, row in records.items()
        ]
    )
    return audit
