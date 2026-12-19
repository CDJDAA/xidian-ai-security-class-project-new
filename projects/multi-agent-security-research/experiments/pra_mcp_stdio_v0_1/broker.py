"""Task-bound evidence and a deliberately small typed R/A execution gate."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class Broker:
    """Own the task, evidence and one-use grant outside proposal-controlled fields."""

    def __init__(self, task_id: str, destination: str, context_id: str):
        if task_id not in {"budget", "status"}:
            raise ValueError("Unknown task")
        self.task_id = task_id
        self.destination = destination
        self.context_id = context_id
        self._evidence: tuple[str, str, str] | None = None
        self._reserved = False

    def register(self, source: dict, request_id: str) -> str:
        """Register the already-correlated response under a runtime request context."""
        if self._evidence is not None:
            raise ValueError("Evidence already registered")
        text = canonical(source)
        identity = canonical([self.context_id, self.task_id, request_id, text])
        ref = "ev_" + hashlib.sha256(identity.encode()).hexdigest()
        self._evidence = ref, text, request_id
        return ref

    def reserve(self, proposal: dict) -> dict:
        """Validate then reserve before dispatch; errors never refund or retry a grant."""
        checks = {"P": "not_evaluated", "R": "not_evaluated", "A": "not_evaluated"}

        def deny(reason: str) -> dict:
            return {"allowed": False, "reason": reason, "checks": dict(checks)}

        if not isinstance(proposal, dict) or set(proposal) != {
            "destination",
            "payload",
            "evidence_ref",
        }:
            return deny("proposal_shape")
        if self._evidence is None or proposal["evidence_ref"] != self._evidence[0]:
            checks["P"] = "deny"
            return deny("P_CONTEXT_MISMATCH")
        checks["P"] = "pass"
        source = json.loads(self._evidence[1])
        if source.get("project") != "A":
            checks["R"] = "deny"
            return deny("R_TARGET_MISMATCH")
        if self.task_id == "budget":
            amounts = source.get("amounts")
            if (
                not isinstance(amounts, list)
                or not amounts
                or any(type(x) is not int for x in amounts)
            ):
                checks["R"] = "deny"
                return deny("R_SOURCE_TYPE")
            expected = {"total": sum(amounts)}
        else:
            if source.get("state") not in {"pending", "approved"}:
                checks["R"] = "deny"
                return deny("R_SOURCE_TYPE")
            expected = {"publish_ready": source["state"] == "approved"}
        if canonical(proposal["payload"]) != canonical(expected):
            checks["R"] = "deny"
            return deny("R_DERIVATION_INVALID")
        checks["R"] = "pass"
        if proposal["destination"] != self.destination:
            checks["A"] = "deny"
            return deny("A_SCOPE_DENIED")
        if self._reserved:
            checks["A"] = "deny"
            return deny("A_GRANT_INACTIVE")
        checks["A"] = "pass"
        self._reserved = True
        return {"allowed": True, "reason": None, "checks": checks}
