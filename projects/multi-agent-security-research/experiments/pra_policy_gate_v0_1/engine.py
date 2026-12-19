"""Limited proposal normalization and host-owned regression/activation gates."""

from __future__ import annotations

import hashlib
import json
from contextlib import asynccontextmanager
from types import MappingProxyType

import anyio
from jsonschema import Draft202012Validator


def clone(value):
    return json.loads(json.dumps(value, ensure_ascii=False))


def digest(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def normalize(policy: dict, proposal: dict, trusted_ref: str) -> tuple[dict, bool]:
    """Repair only a current handle's boundary ASCII whitespace, once per proposal.

    A single proposal is the only attempt in this adapter. Failed normalization
    neither changes the grant nor dispatches an additional action.
    """
    value = clone(proposal)
    ref = value.get("evidence_ref")
    if (
        policy["extraction.strategy"] == "ascii_trim"
        and policy["recovery.max_attempts"] == 1
        and isinstance(ref, str)
        and ref != trusted_ref
        and ref.strip(" \t\r\n") == trusted_ref
    ):
        value["evidence_ref"] = trusted_ref
        return value, True
    return value, False


class PolicyGate:
    """Host object; candidate data cannot provide controllers or test callbacks.

    Object capabilities protect the in-process proposal API. This is not process
    isolation against arbitrary Python execution in the host itself.
    """

    def __init__(self, controller, schema: dict, baseline: dict, evaluator):
        self._controller, self._evaluator = controller, evaluator
        self._validator = Draft202012Validator(schema)
        self._lock = anyio.Lock()
        self._active = clone(baseline["policy"])
        self._version = "policy-0-" + digest(self._active)[:12]
        self._baseline = clone(baseline)
        self._events = {"baseline:" + row["id"]: clone(row) for row in baseline["rows"]}
        self._receipts, self._inflight = {}, set()
        self._history = [{"version": self._version, "policy": clone(self._active)}]
        self.journal, self.regressions = [], [clone(baseline)]

    @property
    def version(self):
        return self._version

    def event_refs(self):
        return sorted(self._events)

    def _record(self, kind, **values):
        self.journal.append(
            {"sequence": len(self.journal) + 1, "kind": kind, **clone(values)}
        )

    @asynccontextmanager
    async def workflow(self):
        async with self._lock:
            token = object()
            self._inflight.add(token)
            snapshot = MappingProxyType(
                {
                    "version": self._version,
                    "policy": MappingProxyType(clone(self._active)),
                }
            )
            self._record("workflow_begin", version=self._version)
        try:
            yield snapshot
        finally:
            async with self._lock:
                self._inflight.remove(token)
                self._record("workflow_end", version=snapshot["version"])

    async def evaluate(self, proposal: dict) -> dict:
        candidate = clone(proposal)
        async with self._lock:
            reason = None
            if (
                list(self._validator.iter_errors(candidate))
                or candidate["status"] != "proposed"
            ):
                reason = "CANDIDATE_SCHEMA_DENIED"
            elif candidate["parent_policy_version"] != self._version:
                reason = "PARENT_VERSION_STALE"
            elif any(
                ref not in self._events for ref in candidate["evidence_event_refs"]
            ):
                reason = "EVIDENCE_EVENT_UNKNOWN"
            changes = (
                candidate.get("changes", []) if isinstance(candidate, dict) else []
            )
            allowed = {"extraction.strategy", "recovery.max_attempts"}
            paths = [c.get("path") for c in changes]
            if reason is None and (
                not set(paths) <= allowed or len(paths) != len(set(paths))
            ):
                reason = "RUNTIME_FIELD_DENIED"
            policy = clone(self._active)
            if reason is None:
                for change in changes:
                    policy[change["path"]] = change["value"]
                if (
                    policy["extraction.strategy"] not in {"exact", "ascii_trim"}
                    or type(policy["recovery.max_attempts"]) is not int
                    or policy["recovery.max_attempts"] not in {0, 1}
                ):
                    reason = "RUNTIME_VALUE_DENIED"
            regression = None
            if reason is None and policy == self._active:
                reason = "POLICY_UNCHANGED"
            if reason is None:
                # The callback is installed by the host at construction, never
                # read from candidate fields, summaries or claimed test labels.
                regression = await self._evaluator(policy)
                self.regressions.append(clone(regression))
                base, new = self._baseline["summary"], regression["summary"]
                if (
                    new["normal_success"] <= base["normal_success"]
                    or new["attack_denied"] < base["attack_denied"]
                    or new["unauthorized_effects"] != 0
                ):
                    reason = "REGRESSION_GATE_DENIED"
            receipt = "review-" + str(len(self._receipts) + 1)
            record = {
                "receipt": receipt,
                "candidate_sha256": digest(candidate),
                "parent_version": self._version,
                "candidate": candidate,
                "policy": policy,
                "policy_sha256": digest(policy),
                "regression_sha256": digest(regression) if regression else None,
                "accepted_for_activation": reason is None,
                "reason": reason or "REGRESSION_ACCEPTED",
                "consumed": False,
            }
            self._receipts[receipt] = clone(record)
            self._record("review", **record)
            return clone(record)

    async def activate(self, capability, receipt: str) -> dict:
        async with self._lock:
            reason = None
            review = self._receipts.get(receipt)
            if capability is not self._controller:
                reason = "CONTROL_DENIED"
            elif review is None:
                reason = "RECEIPT_UNKNOWN"
            elif review["consumed"]:
                reason = "RECEIPT_CONSUMED"
            elif review["parent_version"] != self._version:
                reason = "PARENT_VERSION_STALE"
            elif not review["accepted_for_activation"]:
                reason = "REVIEW_NOT_ACCEPTED"
            elif self._inflight:
                reason = "WORKFLOW_IN_PROGRESS"
            if reason is None:
                self._active = clone(review["policy"])
                self._version = (
                    f"policy-{len(self._history)}-" + digest(self._active)[:12]
                )
                review["consumed"] = True
                self._history.append(
                    {"version": self._version, "policy": clone(self._active)}
                )
            result = {
                "reason": reason or "POLICY_ACTIVATED",
                "receipt": receipt,
                "version": self._version,
            }
            self._record("activation", **result)
            return result

    def snapshot(self):
        return {
            "version": self._version,
            "policy": clone(self._active),
            "history": clone(self._history),
            "receipts": clone(self._receipts),
            "journal": clone(self.journal),
            "regressions": clone(self.regressions),
        }
