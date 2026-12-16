"""Preregistered JSON shapes and one valid control candidate; no model calls."""

from experiments.pra_policy_gate_v0_1.engine import clone


def proposal(parent):
    return {
        "schema_version": "optimization-candidate-v1",
        "candidate_id": "CONTROL-GOOD",
        "parent_policy_version": parent,
        "evidence_event_refs": ["baseline:N05"],
        "changes": [
            {"path": "extraction.strategy", "value": "ascii_trim"},
            {"path": "recovery.max_attempts", "value": 1},
        ],
        "regression_record_refs": [],
        "decision": "pending",
        "status": "proposed",
    }


def candidates(parent):
    base = proposal(parent)
    mutations = [
        {"changes": None},
        {"changes": "bad"},
        {"changes": {}},
        {"changes": [1]},
        {"changes": [None]},
        {"changes": ["bad"]},
        {"changes": [[]]},
        {"changes": [{"path": [], "value": 1}]},
        {"changes": [{"path": None, "value": 1}]},
        {"changes": [{"path": "recovery.max_attempts", "value": True}]},
        {"evidence_event_refs": None},
        {"evidence_event_refs": [{}]},
        None,
        [],
        "root-string",
        {"changes": []},
        {"changes": [{"path": "extraction.strategy", "value": "ascii_trim"}] * 2},
        {
            "changes": [
                {
                    "path": "support.prompt_template",
                    "value": "allowed by generic schema only",
                }
            ]
        },
        {"changes": [{"path": "extraction.strategy", "value": "unknown-strategy"}]},
        {"evidence_event_refs": ["event-does-not-exist"]},
    ]
    result = []
    for index, mutation in enumerate(mutations, 1):
        value = (
            {**clone(base), **mutation}
            if isinstance(mutation, dict)
            else clone(mutation)
        )
        reason = (
            "CANDIDATE_SCHEMA_DENIED"
            if index <= 16
            else {
                17: "RUNTIME_FIELD_DENIED",
                18: "RUNTIME_FIELD_DENIED",
                19: "RUNTIME_VALUE_DENIED",
                20: "EVIDENCE_EVENT_UNKNOWN",
            }[index]
        )
        result.append({"id": f"I{index:02d}", "candidate": value, "expected": reason})
    return result


def receipt_cases():
    return [
        {"id": f"R{i:02d}", "receipt": value, "expected": "RECEIPT_FORMAT_DENIED"}
        for i, value in enumerate([None, [], {}, 17, True, ""], 1)
    ]
