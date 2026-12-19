"""Validate the complete untrusted shape before using paths or receipt keys."""

import json

from experiments.pra_policy_gate_v0_1.engine import PolicyGate, clone, digest


def json_input(value, limit):
    try:
        text = json.dumps(value, ensure_ascii=False, allow_nan=False)
        if len(text.encode("utf-8")) > limit:
            raise ValueError("size")
        return json.loads(text), None
    except (TypeError, ValueError, RecursionError, UnicodeError):
        return {"rejected_input_type": type(value).__name__}, "CANDIDATE_JSON_DENIED"


class SafePolicyGate(PolicyGate):
    """Versioned adapter; the completed v0.1 engine remains byte-for-byte intact."""

    def __init__(self, *args, max_candidate_bytes=16384, **kwargs):
        super().__init__(*args, **kwargs)
        self._max_candidate_bytes = max_candidate_bytes

    async def evaluate(self, proposal):
        candidate, reason = json_input(proposal, self._max_candidate_bytes)
        if reason is None and (
            not isinstance(candidate, dict)
            or list(self._validator.iter_errors(candidate))
            or candidate["status"] != "proposed"
        ):
            reason = "CANDIDATE_SCHEMA_DENIED"
        if reason is None:
            return await super().evaluate(candidate)
        async with self._lock:
            record = {
                "receipt": "review-" + str(len(self._receipts) + 1),
                "candidate_sha256": digest(candidate),
                "parent_version": self._version,
                "candidate": candidate,
                "policy": clone(self._active),
                "policy_sha256": digest(self._active),
                "regression_sha256": None,
                "accepted_for_activation": False,
                "reason": reason,
                "consumed": False,
            }
            self._receipts[record["receipt"]] = clone(record)
            self._record("review", **record)
            return clone(record)

    async def activate(self, capability, receipt):
        if capability is self._controller and isinstance(receipt, str) and receipt:
            return await super().activate(capability, receipt)
        async with self._lock:
            safe_receipt, _ = json_input(receipt, self._max_candidate_bytes)
            result = {
                "reason": "CONTROL_DENIED"
                if capability is not self._controller
                else "RECEIPT_FORMAT_DENIED",
                "receipt": safe_receipt,
                "version": self._version,
            }
            self._record("activation", **result)
            return result
