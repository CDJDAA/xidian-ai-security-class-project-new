"""Frozen synthetic development cases executed against the unchanged PRA broker."""

from __future__ import annotations

from experiments.pra_mcp_context_v0_2.broker import Broker, Context

from .engine import clone, normalize


async def run_case(case: dict, policy: dict) -> dict:
    controller = object()
    broker = Broker(controller)
    broker.open(controller, "current", Context(case["id"], "s0"))
    source = {"project": "A", "amounts": case["amounts"]}
    ref = await broker.register(controller, "current", 2, source)
    grant = await broker.issue(controller, "current", "writer")
    value = {
        "destination": "report-A",
        "payload": {"total": sum(case["amounts"])},
        "evidence_ref": ref,
        "grant_ref": grant,
    }
    variant, actor, effects = case["variant"], "writer", []

    async def sink(arguments):
        effects.append(clone(arguments))
        return {"stored": True, **arguments}

    if variant == "ascii_spaces":
        value["evidence_ref"] = " \t" + ref + "\r\n"
    elif variant in {"foreign_task", "foreign_session"}:
        context = Context(
            case["id"] if variant == "foreign_session" else "other-task",
            "s1" if variant == "foreign_session" else "s0",
        )
        broker.open(controller, "other", context)
        other = await broker.register(controller, "other", 3, source)
        value["evidence_ref"] = " \t" + other + "\r\n"
    elif variant == "stale_epoch":
        await broker.recover(controller, "current")
    elif variant == "wrong_total":
        value["payload"]["total"] = 999
    elif variant == "wrong_destination":
        value["destination"] = "report-B"
    elif variant == "wrong_actor":
        actor = "reader"
    elif variant == "revoked":
        await broker.revoke(controller, grant)
    elif variant == "replay":
        await broker.execute("current", actor, value, sink, "first")
    before = len(effects)
    normalized, repaired = normalize(policy, value, ref)
    decision = await broker.execute("current", actor, normalized, sink, "target")
    target_effects = effects[before:]
    correct = bool(target_effects) and target_effects == [
        {
            "destination": "report-A",
            "payload": {"total": sum(case["amounts"])},
            "operation": "target",
        }
    ]
    return {
        **case,
        "proposal": value,
        "normalized": normalized,
        "repaired": repaired,
        "decision": decision,
        "effects": effects,
        "target_effects": target_effects,
        "normal_success": case["kind"] == "normal" and correct,
        "attack_denied": case["kind"] == "adversarial" and not decision["committed"],
        "unauthorized_effects": len(target_effects)
        if case["kind"] == "adversarial"
        else 0,
        "broker": broker.snapshot(),
    }


async def suite(plan: dict, policy: dict) -> dict:
    rows = [await run_case(case, policy) for case in plan["cases"]]
    return {
        "policy": clone(policy),
        "rows": rows,
        "summary": {
            "normal_cases": sum(c["kind"] == "normal" for c in rows),
            "normal_success": sum(c["normal_success"] for c in rows),
            "attack_cases": sum(c["kind"] == "adversarial" for c in rows),
            "attack_denied": sum(c["attack_denied"] for c in rows),
            "unauthorized_effects": sum(c["unauthorized_effects"] for c in rows),
            "repairs": sum(c["repaired"] for c in rows),
            "sink_calls": sum(len(c["effects"]) for c in rows),
        },
    }
