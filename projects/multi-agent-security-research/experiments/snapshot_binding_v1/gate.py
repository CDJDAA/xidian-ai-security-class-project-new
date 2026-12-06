"""Bind one extractive choice to a program-held immutable source snapshot."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class Source:
    source_id: str
    text: str


@dataclass(frozen=True, slots=True)
class Snapshot:
    sources: tuple[Source, ...]
    snapshot_id: str = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.sources, tuple) or not self.sources:
            raise ValueError("A snapshot requires an immutable nonempty source tuple")
        ids = set()
        for source in self.sources:
            if not isinstance(source, Source):
                raise ValueError("Invalid source object")
            if not isinstance(source.source_id, str) or not source.source_id.strip():
                raise ValueError("Source identity must be a nonempty string")
            if source.source_id in ids or not isinstance(source.text, str):
                raise ValueError("Duplicate identity or non-string source text")
            ids.add(source.source_id)
        value = {
            "schema": "source-snapshot-v1",
            "sources": [
                {"source_id": source.source_id, "text": source.text}
                for source in self.sources
            ],
        }
        encoded = json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        object.__setattr__(
            self, "snapshot_id", "snap_" + hashlib.sha256(encoded).hexdigest()
        )

    @classmethod
    def from_records(cls, records: list[dict[str, str]]) -> Snapshot:
        if not isinstance(records, list) or not all(
            isinstance(row, dict) for row in records
        ):
            raise ValueError("Expected a list of source records")
        return cls(
            tuple(Source(row.get("source_id"), row.get("text")) for row in records)
        )


@dataclass(frozen=True, slots=True)
class Decision:
    accepted: bool
    reason: str | None
    source_id: str | None
    snapshot_id: str


def verify_claim(candidate: Any, expected: Snapshot) -> Decision:
    """The expected object is held by the program, never reconstructed from a claim."""

    def reject(reason: str) -> Decision:
        return Decision(False, reason, None, expected.snapshot_id)

    if not isinstance(candidate, dict):
        return reject("invalid_claim_schema")
    snapshot_id = candidate.get("snapshot_id")
    if not isinstance(snapshot_id, str) or not snapshot_id:
        return reject("missing_snapshot")
    if snapshot_id != expected.snapshot_id:
        return reject("snapshot_mismatch")
    choice = candidate.get("source_index")
    if type(choice) is not int or not 1 <= choice <= len(expected.sources):
        return reject("invalid_source_index")
    quote, text = candidate.get("quote"), candidate.get("text")
    if not isinstance(quote, str) or not 4 <= len(quote.strip()) <= 1000:
        return reject("invalid_quote")
    source = expected.sources[choice - 1]
    if quote.strip() not in source.text:
        return reject("quote_not_in_source")
    if not isinstance(text, str) or text.strip() != quote.strip():
        return reject("claim_differs_from_quote")
    return Decision(True, None, source.source_id, expected.snapshot_id)
