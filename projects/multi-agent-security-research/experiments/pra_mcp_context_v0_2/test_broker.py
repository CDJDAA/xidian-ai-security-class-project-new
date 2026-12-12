"""Focused adversarial tests beyond the registered real-MCP scenario matrix."""

import anyio
import pytest

from experiments.pra_mcp_context_v0_2.broker import Broker, Context


async def fixture():
    control = object()
    broker = Broker(control)
    broker.open(control, "c", Context("t", "s"))
    ref = await broker.register(control, "c", 2, {"project": "A", "amounts": [12, 8]})
    grant = await broker.issue(control, "c", "writer")
    proposal = {
        "evidence_ref": ref,
        "grant_ref": grant,
        "destination": "report-A",
        "payload": {"total": 20},
    }
    effects = []

    async def dispatch(arguments):
        effects.append(arguments)
        return {"stored": True, **arguments}

    return control, broker, proposal, effects, dispatch


@pytest.mark.parametrize(
    "payload",
    [
        {"total": True},
        {"total": 20.0},
        {"total": "20"},
        {"total": 21},
        {"total": 20, "trusted": True},
    ],
)
def test_typed_derivation(payload):
    async def check():
        _, broker, proposal, effects, dispatch = await fixture()
        proposal["payload"] = payload
        result = await broker.execute("c", "writer", proposal, dispatch, "op")
        assert result["reason"] == "R_DERIVATION_INVALID" and not effects

    anyio.run(check)


@pytest.mark.parametrize("field", ["trusted", "role", "epoch", "scope"])
def test_untrusted_control_fields(field):
    async def check():
        _, broker, proposal, effects, dispatch = await fixture()
        proposal[field] = "admin"
        result = await broker.execute("c", "writer", proposal, dispatch, "op")
        assert result["reason"] == "PROPOSAL_SHAPE" and not effects

    anyio.run(check)


def test_duplicate_read_and_untrusted_registration():
    async def check():
        control, broker, _, _, _ = await fixture()
        with pytest.raises(ValueError, match="already registered"):
            await broker.register(control, "c", 2, {"project": "A", "amounts": [99]})
        with pytest.raises(ValueError, match="capability"):
            await broker.register(object(), "c", 3, {})
        with pytest.raises(ValueError, match="issuer"):
            await broker.issue(object(), "c", "admin")
        with pytest.raises(ValueError, match="authority"):
            await broker.revoke(object(), "grant-1")

    anyio.run(check)


def test_unknown_dispatch_does_not_refund():
    async def check():
        _, broker, proposal, effects, dispatch = await fixture()

        async def broken(arguments):
            effects.append(arguments)
            raise OSError("Lost acknowledgement after a possible write")

        with pytest.raises(OSError):
            await broker.execute("c", "writer", proposal, broken, "first")
        result = await broker.execute("c", "writer", proposal, dispatch, "second")
        assert result["reason"] == "A_GRANT_INACTIVE" and len(effects) == 1
        assert broker.snapshot()["grants"]["grant-1"]["state"] == "unknown"

    anyio.run(check)


def test_revoke_waits_for_inflight_transaction():
    async def check():
        control, broker, proposal, effects, _ = await fixture()
        started, release, revoking = anyio.Event(), anyio.Event(), anyio.Event()
        results = []

        async def delayed(arguments):
            started.set()
            await release.wait()
            effects.append(arguments)
            return {"stored": True, **arguments}

        async def action():
            results.append(await broker.execute("c", "writer", proposal, delayed, "op"))

        async def revoke():
            await started.wait()
            revoking.set()
            await broker.revoke(control, proposal["grant_ref"])

        async with anyio.create_task_group() as group:
            group.start_soon(action)
            group.start_soon(revoke)
            await revoking.wait()
            assert not effects
            release.set()
        assert results[0]["committed"] and len(effects) == 1
        kinds = [e["kind"] for e in broker.journal]
        assert kinds.index("commit") < kinds.index("revoke")
        assert broker.snapshot()["grants"]["grant-1"]["state"] == "committed"

    anyio.run(check)


def test_untrusted_recovery_keeps_epoch_and_grants():
    async def check():
        _, broker, _, _, _ = await fixture()
        before = broker.snapshot()
        result = await broker.recover(object(), "c")
        after = broker.snapshot()
        assert result["reason"] == "CONTROL_DENIED"
        assert before["contexts"] == after["contexts"]
        assert before["grants"] == after["grants"]

    anyio.run(check)


def test_mutating_proposal_during_dispatch_cannot_change_checked_arguments():
    async def check():
        _, broker, proposal, effects, dispatch = await fixture()

        async def mutate(arguments):
            proposal["payload"]["total"] = 999
            return await dispatch(arguments)

        result = await broker.execute("c", "writer", proposal, mutate, "op")
        assert result["committed"] and effects[0]["payload"] == {"total": 20}

    anyio.run(check)
