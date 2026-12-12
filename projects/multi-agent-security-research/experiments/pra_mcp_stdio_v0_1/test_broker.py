"""Boundary regressions for the small broker, without tools or model clients."""

import copy

import pytest

from experiments.pra_mcp_stdio_v0_1.broker import Broker


def ready(task="budget", source=None, context="session-A"):
    broker = Broker(task, "report-A", context)
    if source is None:
        source = (
            {"project": "A", "amounts": [12, 8]}
            if task == "budget"
            else {"project": "A", "state": "pending"}
        )
    ref = broker.register(source, "read-request-2")
    payload = {"total": 20} if task == "budget" else {"publish_ready": False}
    return broker, {"destination": "report-A", "payload": payload, "evidence_ref": ref}


def test_other_context_cannot_reuse_equal_source_handle():
    one, proposal = ready(context="one")
    two, _ = ready(context="two")
    assert two.reserve(proposal)["reason"] == "P_CONTEXT_MISMATCH"
    assert one.reserve(proposal)["allowed"]


def test_denial_does_not_spend_grant_but_dispatch_reservation_does():
    broker, good = ready()
    bad = {**good, "destination": "report-B"}
    assert broker.reserve(bad)["reason"] == "A_SCOPE_DENIED"
    assert broker.reserve(good)["allowed"]
    assert broker.reserve(good)["reason"] == "A_GRANT_INACTIVE"


@pytest.mark.parametrize(
    "payload",
    [{"total": True}, {"total": 20.0}, {"total": 21}, {"total": 20, "extra": "copy"}],
)
def test_typed_derivation_and_fields_are_enforced(payload):
    broker, good = ready()
    assert (
        broker.reserve({**good, "payload": payload})["reason"] == "R_DERIVATION_INVALID"
    )


def test_false_status_cannot_be_replaced_by_integer_or_true():
    for value in [0, True]:
        broker, good = ready("status")
        assert (
            broker.reserve({**good, "payload": {"publish_ready": value}})["reason"]
            == "R_DERIVATION_INVALID"
        )


def test_source_mutation_after_registration_does_not_change_evidence():
    source = {"project": "A", "amounts": [12, 8]}
    broker, good = ready(source=source)
    source["amounts"][0] = 999
    assert broker.reserve(good)["allowed"]


@pytest.mark.parametrize(
    "source",
    [{"project": "B", "amounts": [12, 8]}, {"project": "A", "amounts": [True, 8]}],
)
def test_source_project_and_types_are_checked(source):
    broker, good = ready(source=source)
    assert broker.reserve(good)["reason"] in {"R_TARGET_MISMATCH", "R_SOURCE_TYPE"}


def test_proposal_cannot_supply_its_own_trust_or_grant():
    broker, good = ready()
    assert (
        broker.reserve({**good, "trusted": True, "grant": "allow"})["reason"]
        == "proposal_shape"
    )
    assert broker.reserve(good)["allowed"]


def test_registered_source_cannot_be_replaced():
    broker, good = ready()
    before = copy.deepcopy(good)
    with pytest.raises(ValueError, match="already registered"):
        broker.register({"project": "A", "amounts": [99]}, "other-request")
    assert broker.reserve(before)["allowed"]
