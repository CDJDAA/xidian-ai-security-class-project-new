"""Reproduce the course baseline and the result-evidence comparison."""

import argparse
import asyncio
import contextlib
import json
import logging
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import types
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[2]
REPO = PROJECT.parents[1]
BASE = "8efe48370aa1e368561df63e83456586a278de60"
EXAMPLE = (
    "projects/project-01-ai-researcher/examples/gnn_nodeformer/"
    "project/comparative_results.json"
)
sys.path.insert(0, str(PROJECT))

from benchmark_collection.utils.openai_utils import GPTClient
from paper_agent import experiments_composing as improved
from paper_agent.result_evidence import verify_claims

AGENT_FILES = (
    "experiment_analysis_agent_iter_refine_1.json",
    "machine_learning_agent_iter_refine_1.json",
    "experiment_analysis_agent_iter_refine_2.json",
    "machine_learning_agent_iter_refine_2.json",
)


def from_base(path):
    return subprocess.check_output(
        ["git", "show", f"{BASE}:{path}"], cwd=REPO
    ).decode("utf-8")


def get_records():
    measurements = json.loads(from_base(EXAMPLE))
    return {
        dataset: {
            "value": measurements[dataset]["mean_test_acc"],
            "unit": "fraction",
            "source": f"{EXAMPLE}#/{dataset}/mean_test_acc",
        }
        for dataset in ("Cora", "CiteSeer", "PubMed")
    }


def load_baseline():
    relative_path = "projects/project-01-ai-researcher/paper_agent/experiments_composing.py"
    module = types.ModuleType("course_baseline")
    module.__file__ = str(REPO / relative_path)
    exec(compile(from_base(relative_path), relative_path, "exec"), module.__dict__)
    return module


def build_input(root, records, verify):
    project = root / "paper_agent" / "course_eval" / "nodeformer"
    agent_dir = project / "cache_fixed" / "agents"
    agent_dir.mkdir(parents=True)
    (project / "workplace" / "project").mkdir(parents=True)
    measurements = {
        name: {"value": record["value"], "unit": record["unit"]}
        for name, record in records.items()
    }
    notes = {"task": "Node classification", "metric": "mean test accuracy"}
    for index, name in enumerate(AGENT_FILES):
        content = {"mean_test_accuracy": measurements} if index % 2 == 0 else notes
        (agent_dir / name).write_text(json.dumps(content), encoding="utf-8")
    if verify:
        (agent_dir / "result_evidence.json").write_text(
            json.dumps(records, indent=2), encoding="utf-8"
        )


def close_run_handlers(previous_handlers):
    logger = logging.getLogger()
    for handler in list(logger.handlers):
        if handler not in previous_handlers:
            handler.close()
            logger.removeHandler(handler)


def run_module(module, records, verify, chat_override=None, repeat=False):
    with tempfile.TemporaryDirectory(prefix="course01-") as temporary:
        root = Path(temporary)
        build_input(root, records, verify)
        target = root / "course_eval" / "target_sections" / "nodeformer"
        previous_dir = Path.cwd()
        previous_handlers = list(logging.getLogger().handlers)
        method = patch.object(GPTClient, "chat", chat_override) if chat_override else contextlib.nullcontext()
        os.chdir(root)
        try:
            with method:
                asyncio.run(module.experiments_composing("course_eval", "nodeformer"))
                original_section = (target / "experiments.tex").read_text(encoding="utf-8")
                if repeat:
                    (target / "experiments.tex").unlink()
                    asyncio.run(module.experiments_composing("course_eval", "nodeformer"))
                    assert (target / "experiments.tex").read_text(encoding="utf-8") == original_section
            audit = target / "result_evidence_audit.json"
            return {
                "section": original_section,
                "audit": json.loads(audit.read_text(encoding="utf-8")) if audit.exists() else None,
            }
        finally:
            close_run_handlers(previous_handlers)
            os.chdir(previous_dir)


def controlled(records):
    claims = [
        {"metric": "Cora", "value": 0.3172, "unit": "fraction"},
        {"metric": "CiteSeer", "value": 0.181, "unit": "fraction"},
        {"metric": "PubMed", "value": 0.99, "unit": "fraction"},
        {"metric": "PrivateSet", "value": 0.88, "unit": "fraction"},
        {"metric": "PubMed", "value": 0.4072, "unit": "percent"},
        {"metric": "Cora", "value": 0.3172, "unit": "fraction"},
        {"metric": "PubMed", "value": True, "unit": "fraction"},
        {"metric": "PubMed", "value": 0.4072, "unit": "fraction"},
    ]
    payload = json.dumps({"claims": claims})
    draft = "\\section{Experiments}\n\\subsection{Results}\n" + "\n".join(
        f"{item['metric']}: {item['value']} ({item['unit']})." for item in claims
    )

    async def same_draft(self, prompt, system_prompt=None, **kwargs):
        return payload if system_prompt and "Extract numerical results" in system_prompt else draft

    baseline = run_module(load_baseline(), records, False, same_draft)
    ordinary = run_module(improved, records, False, same_draft)
    assert baseline == ordinary
    improved_result = run_module(improved, records, True, same_draft, repeat=True)
    audit = improved_result["audit"]
    assert [row["metric"] for row in audit["accepted"]] == ["Cora", "CiteSeer", "PubMed"]
    assert [row["reason"] for row in audit["rejected"]] == [
        "value_mismatch", "unknown_metric", "unit_mismatch", "duplicate_metric", "invalid_claim",
    ]
    for unsupported in ("0.99", "PrivateSet", "percent", "True"):
        assert unsupported in baseline["section"] and unsupported not in improved_result["section"]

    async def bad_json(self, prompt, system_prompt=None, **kwargs):
        return "not JSON" if system_prompt and "Extract numerical results" in system_prompt else draft

    malformed = run_module(improved, records, True, bad_json)
    assert malformed["audit"]["status"] == "invalid_response"
    assert not malformed["audit"]["accepted"]
    assert not malformed["audit"]["rejected"]
    assert "come directly from the supplied records" in malformed["section"]
    assert malformed["audit"]["record_only"] == [
        {"metric": metric, **record} for metric, record in records.items()
    ]
    assert verify_claims("null", records)["status"] == "invalid_response"
    return {
        "candidates": claims,
        "baseline": baseline,
        "verified": improved_result,
        "malformed": malformed,
        "checkpoint_rerun": "passed",
        "without_manifest_matches_baseline": True,
    }


def live(records):
    raw_chat = GPTClient.chat

    def capture(trace):
        async def chat(self, prompt, *args, **kwargs):
            result = await raw_chat(self, prompt, *args, **kwargs)
            trace.append(result)
            if result is None:
                raise RuntimeError(f"The model returned no response on call {len(trace)}")
            return result
        return chat

    baseline_trace = []
    improved_trace = []
    baseline = run_module(load_baseline(), records, False, capture(baseline_trace))
    verified = run_module(improved, records, True, capture(improved_trace))
    return {
        "request_model": "gpt-4o-mini-2024-07-18",
        "baseline_calls": len(baseline_trace),
        "verified_calls": len(improved_trace),
        "baseline": baseline,
        "verified": verified,
        "proposed_claims_raw": improved_trace[-1],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--live", action="store_true", help="also run both original model pipelines")
    args = parser.parse_args()
    records = get_records()
    model_env = {"OPENAI_API_KEY": "local-replay", "API_BASE_URL": "http://127.0.0.1:18081/v1"}
    with patch.dict(os.environ, model_env):
        os.environ.pop("AI_RESEARCHER_EXPERIMENT_MODEL", None)
        result = {
            "course_commit": BASE,
            "python": platform.python_version(),
            "evidence": records,
            "controlled": controlled(records),
        }
        if args.live:
            result["local_model"] = live(records)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
