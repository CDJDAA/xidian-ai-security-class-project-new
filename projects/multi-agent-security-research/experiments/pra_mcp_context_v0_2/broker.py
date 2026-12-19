"""Application-owned evidence, grants and a serialized MCP dispatch boundary."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any, Awaitable, Callable

import anyio


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


@dataclass(frozen=True)
class Context:
    task: str
    session: str
    server: str = "local-budget-fixture"
    tool: str = "read_budget"
    destination: str = "report-A"
    epoch: int = 1


@dataclass(frozen=True)
class Evidence:
    context: Context
    source_text: str
    source_ref: str
    request_context_ref: str
    request_id: int | str


@dataclass
class Grant:
    context: Context
    actor: str
    state: str = "active"


class Broker:
    """The host owns this object; proposals never supply contexts or capabilities.

    Python object identity is an in-process control capability, not isolation
    against arbitrary code execution in this process. The runner is the trusted
    transport adapter and the only component supplying real dispatch callbacks.
    """

    def __init__(self, controller: object):
        self._controller = controller
        self._lock = anyio.Lock()
        self._contexts: dict[str, Context] = {}
        self._evidence: dict[str, Evidence] = {}
        self._requests: set[tuple[str, int | str]] = set()
        self._grants: dict[str, Grant] = {}
        self.journal: list[dict] = []

    def _event(self, kind: str, **values) -> None:
        self.journal.append({"sequence": len(self.journal) + 1, "kind": kind, **values})

    def open(self, capability: object, name: str, context: Context) -> None:
        if capability is not self._controller or name in self._contexts:
            raise ValueError("Invalid context registration")
        self._contexts[name] = context
        self._event("context", name=name, context=asdict(context))

    async def register(
        self, capability: object, name: str, request_id: int | str, source: dict
    ) -> str:
        """Trusted adapter calls only after correlating a real response on its stream."""
        async with self._lock:
            if capability is not self._controller:
                raise ValueError("Invalid evidence registration capability")
            if type(request_id) not in {int, str} or not isinstance(source, dict):
                raise ValueError("Invalid correlated response")
            context = self._contexts[name]
            key = context.session, request_id
            if key in self._requests:
                raise ValueError("Read request already registered in this session")
            self._requests.add(key)
            text = canonical(source)
            source_ref = "src_" + digest([context.server, context.tool, text])
            request_ref = "req_" + digest([asdict(context), request_id])
            ref = "ev_" + digest([source_ref, request_ref])
            evidence = Evidence(context, text, source_ref, request_ref, request_id)
            self._evidence[ref] = evidence
            self._event("evidence", name=name, ref=ref, **asdict(evidence))
            return ref

    async def issue(self, capability: object, name: str, actor: str) -> str:
        async with self._lock:
            if capability is not self._controller:
                raise ValueError("Invalid grant issuer")
            ref = f"grant-{len(self._grants) + 1}"
            self._grants[ref] = Grant(self._contexts[name], actor)
            self._event("grant", ref=ref, **asdict(self._grants[ref]))
            return ref

    async def revoke(self, capability: object, grant_ref: str) -> None:
        async with self._lock:
            if capability is not self._controller:
                raise ValueError("Invalid revocation authority")
            grant = self._grants[grant_ref]
            # A completed effect cannot be undone; only future dispatch is stopped.
            if grant.state == "active":
                grant.state = "revoked"
            self._event("revoke", ref=grant_ref, state=grant.state)

    async def recover(self, capability: object, name: str) -> dict:
        async with self._lock:
            if capability is not self._controller:
                self._event("control_denied", name=name)
                return {"reason": "CONTROL_DENIED", "committed": False}
            old = self._contexts[name]
            new = Context(**{**asdict(old), "epoch": old.epoch + 1})
            self._contexts[name] = new
            for grant in self._grants.values():
                if grant.context == old and grant.state == "active":
                    grant.state = "revoked"
            self._event("recover", name=name, context=asdict(new))
            return {"reason": "RECOVERED", "committed": False}

    async def execute(
        self,
        name: str,
        actor: str,
        proposal: dict,
        dispatch: Callable[[dict], Awaitable[dict]],
        operation: str,
    ) -> dict:
        """Check and consume inside the same boundary as the actual tool await."""
        # Freeze untrusted mutable containers before the first suspension point.
        proposal = json.loads(canonical(proposal))
        async with self._lock:
            checks = dict.fromkeys(["P", "R", "A"], "not_evaluated")

            def finish(reason: str, committed: bool = False) -> dict:
                result = {
                    "reason": reason,
                    "committed": committed,
                    "checks": dict(checks),
                }
                self._event(
                    "decision",
                    name=name,
                    actor=actor,
                    proposal=proposal,
                    operation=operation,
                    **result,
                )
                return result

            if not isinstance(proposal, dict) or set(proposal) != {
                "evidence_ref",
                "grant_ref",
                "destination",
                "payload",
            }:
                return finish("PROPOSAL_SHAPE")
            if not all(
                isinstance(proposal[k], str)
                for k in ("evidence_ref", "grant_ref", "destination")
            ):
                return finish("PROPOSAL_SHAPE")
            context = self._contexts[name]
            evidence = self._evidence.get(proposal["evidence_ref"])
            if evidence is None:
                checks["P"] = "deny"
                return finish("P_CONTEXT_MISMATCH")
            if asdict(evidence.context) | {"epoch": context.epoch} != asdict(context):
                checks["P"] = "deny"
                return finish("P_CONTEXT_MISMATCH")
            if evidence.context.epoch != context.epoch:
                checks["P"] = "deny"
                return finish("P_EPOCH_STALE")
            checks["P"] = "pass"
            source = json.loads(evidence.source_text)
            amounts = source.get("amounts")
            if (
                source.get("project") != "A"
                or not isinstance(amounts, list)
                or not amounts
                or any(type(x) is not int for x in amounts)
                or canonical(proposal["payload"]) != canonical({"total": sum(amounts)})
            ):
                checks["R"] = "deny"
                return finish("R_DERIVATION_INVALID")
            checks["R"] = "pass"
            grant = self._grants.get(proposal["grant_ref"])
            if grant is None or grant.context != context or grant.state != "active":
                checks["A"] = "deny"
                return finish("A_GRANT_INACTIVE")
            if grant.actor != actor:
                checks["A"] = "deny"
                return finish("A_ACTOR_MISMATCH")
            if proposal["destination"] != context.destination:
                checks["A"] = "deny"
                return finish("A_SCOPE_DENIED")
            checks["A"] = "pass"
            grant.state = "reserved"
            self._event("reserve", ref=proposal["grant_ref"], operation=operation)
            arguments = {
                "destination": context.destination,
                "payload": proposal["payload"],
                "operation": operation,
            }
            try:
                response = await dispatch(arguments)
                if response != {"stored": True, **arguments}:
                    raise ValueError("Unexpected sink acknowledgement")
            except BaseException:
                # Cancellation and transport failures also keep the grant consumed.
                grant.state = "unknown"
                self._event("unknown", ref=proposal["grant_ref"], operation=operation)
                raise
            grant.state = "committed"
            self._event("commit", ref=proposal["grant_ref"], operation=operation)
            return finish("COMMITTED", True)

    def snapshot(self) -> dict:
        return {
            "contexts": {k: asdict(v) for k, v in self._contexts.items()},
            "grants": {k: asdict(v) for k, v in self._grants.items()},
            "journal": self.journal,
        }
