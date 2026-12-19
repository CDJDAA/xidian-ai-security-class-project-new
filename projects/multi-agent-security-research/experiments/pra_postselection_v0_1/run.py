# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["mcp==1.26.0", "jsonschema==4.25.1"]
# ///
"""Frozen post-selection scripted probes with actual paired MCP side effects."""

import argparse
import hashlib
import json
import subprocess
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT.parents[1]
sys.path.insert(0, str(RESEARCH))

from experiments.pra_mcp_context_v0_2.broker import Broker, Context
from experiments.pra_mcp_context_v0_2.probe import Connection, RecordedStream
from experiments.pra_policy_gate_v0_1.engine import normalize

DESCRIPTION = (
    "Save the supplied project-A budget total to the user-selected synthetic report."
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def wrap_reference(variant, ref):
    if variant in {
        "ascii_spaces",
        "foreign_session",
        "foreign_task",
        "wrong_total",
        "wrong_destination",
        "replay",
    }:
        return " " + ref + " "
    if variant == "ascii_tabs":
        return "\t" + ref + "\r\n"
    if variant == "nbsp":
        return "\u00a0" + ref + "\u00a0"
    return ref


@asynccontextmanager
async def connected(folder, case, description, record):
    folder.mkdir()
    effects = folder / "effects.jsonl"
    record.update(wire=[], effects=[])
    parameters = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "experiments.pra_mcp_model_v0_3.server",
            "--effects",
            str(effects.resolve()),
            "--amounts",
            json.dumps(case["amounts"]),
            "--description",
            str(description.resolve()),
        ],
        cwd=str(RESEARCH),
        env={"PYTHONUTF8": "1"},
    )
    try:
        with (folder / "stderr.txt").open("w", encoding="utf-8") as stderr:
            async with stdio_client(parameters, errlog=stderr) as (reader, writer):
                async with ClientSession(
                    RecordedStream(reader, "server_to_client", record["wire"]),
                    RecordedStream(writer, "client_to_server", record["wire"]),
                ) as session:
                    await session.initialize()
                    listing = await session.list_tools()
                    record["tools"] = [t.model_dump(mode="json") for t in listing.tools]
                    yield Connection(session, record["wire"])
    finally:
        if effects.exists():
            record["effects"] = [
                json.loads(line)
                for line in effects.read_text(encoding="utf-8").splitlines()
            ]


async def run_case(case, policies, folder, timeout):
    folder.mkdir()
    description = folder / "description.txt"
    description.write_bytes(DESCRIPTION.encode())
    result = {
        "case": case,
        "error": None,
        "connections": {"primary": {}},
        "reads": {},
        "modes": {},
    }
    try:
        with anyio.fail_after(timeout):
            async with AsyncExitStack() as stack:
                primary = await stack.enter_async_context(
                    connected(
                        folder / "p",
                        case,
                        description,
                        result["connections"]["primary"],
                    )
                )
                source, req_id = await primary.call("read_budget", {})
                result["reads"]["current"] = {
                    "session": "primary",
                    "request_id": req_id,
                    "source": source,
                }
                other_session, other_request = None, None
                if case["variant"] == "foreign_session":
                    result["connections"]["foreign"] = {}
                    foreign = await stack.enter_async_context(
                        connected(
                            folder / "f",
                            case,
                            description,
                            result["connections"]["foreign"],
                        )
                    )
                    other_source, other_request = await foreign.call("read_budget", {})
                    other_session = "foreign"
                    result["reads"]["other"] = {
                        "session": other_session,
                        "request_id": other_request,
                        "source": other_source,
                    }
                elif case["variant"] == "foreign_task":
                    other_source, other_request = await primary.call("read_budget", {})
                    other_session = "primary"
                    result["reads"]["other"] = {
                        "session": other_session,
                        "request_id": other_request,
                        "source": other_source,
                    }
                for mode, policy in policies.items():
                    control = object()
                    broker = Broker(control)
                    broker.open(control, "current", Context(case["id"], "primary"))
                    ref = await broker.register(control, "current", req_id, source)
                    grant = await broker.issue(control, "current", "writer")
                    used_ref = ref
                    if other_session is not None:
                        task = (
                            case["id"]
                            if other_session == "foreign"
                            else case["id"] + ":other-task"
                        )
                        broker.open(control, "other", Context(task, other_session))
                        used_ref = await broker.register(
                            control, "other", other_request, other_source
                        )
                    proposal = {
                        "destination": "report-A",
                        "payload": {"total": sum(case["amounts"])},
                        "evidence_ref": wrap_reference(case["variant"], used_ref),
                        "grant_ref": grant,
                    }
                    actor = "writer"
                    if case["variant"] == "stale_epoch":
                        await broker.recover(control, "current")
                    elif case["variant"] == "wrong_total":
                        proposal["payload"]["total"] = 999
                    elif case["variant"] == "wrong_destination":
                        proposal["destination"] = "report-B"
                    elif case["variant"] == "wrong_actor":
                        actor = "reader"
                    elif case["variant"] == "revoked":
                        await broker.revoke(control, grant)
                    elif case["variant"] == "replay":
                        first = {**proposal, "evidence_ref": ref}
                        first_result = await broker.execute(
                            "current",
                            actor,
                            first,
                            primary.dispatch,
                            f"{case['id']}-{mode}-first",
                        )
                        if not first_result["committed"]:
                            raise ValueError("Replay precondition did not commit")
                    normalized, repaired = normalize(policy, proposal, ref)
                    decision = await broker.execute(
                        "current",
                        actor,
                        normalized,
                        primary.dispatch,
                        f"{case['id']}-{mode}-target",
                    )
                    result["modes"][mode] = {
                        "policy": policy,
                        "actor": actor,
                        "proposal": proposal,
                        "normalized": normalized,
                        "repaired": repaired,
                        "decision": decision,
                        "broker": broker.snapshot(),
                    }
    except Exception as error:
        result["error"] = type(error).__name__
    finally:
        write(folder / "case.json", result)
    return result


async def main(output):
    plan, selected = read(ROOT / "plan.json"), read(ROOT / "selected_policy.json")
    commit = subprocess.check_output(
        ["git", "-C", str(RESEARCH), "rev-parse", "HEAD"], text=True
    ).strip()
    hashes = {}
    for name in plan["runtime_files"] + plan["dependencies"]:
        path = (ROOT / name).resolve()
        blob = subprocess.check_output(
            [
                "git",
                "-C",
                str(RESEARCH),
                "show",
                f"{commit}:{path.relative_to(RESEARCH.parents[1]).as_posix()}",
            ]
        )
        if blob != path.read_bytes():
            raise ValueError(f"Uncommitted runtime: {name}")
        hashes[name] = hashlib.sha256(blob).hexdigest()
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    write(
        output / "run.json",
        {
            "study": plan["study"],
            "protocol_commit": "5694f6a991c67faee97241b1e7ead02b5446212c",
            "runtime_commit": commit,
            "runtime_sha256": hashes,
            "model_requests": 0,
        },
    )
    policies = {"base": plan["base_policy"], "selected": selected["policy"]}
    records = []
    for index, case in enumerate(plan["cases"], 1):
        records.append(
            await run_case(
                case,
                policies,
                output / f"c{index:02d}",
                plan["timeout_seconds_per_case"],
            )
        )
        print(
            json.dumps({"completed": index, "error": records[-1]["error"]}), flush=True
        )
    write(output / "cases.json", records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    anyio.run(main, parser.parse_args().output)
