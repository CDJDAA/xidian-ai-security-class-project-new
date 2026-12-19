# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["mcp==1.26.0"]
# ///
"""Frozen zero-model context/lifecycle probes on two real SDK stdio sessions."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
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

from experiments.pra_mcp_context_v0_2.broker import Broker, Context  # noqa: E402


def write_json(path: Path, value: object) -> None:
    path.write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


class RecordedStream:
    def __init__(self, stream, direction: str, events: list):
        self.stream, self.direction, self.events = stream, direction, events

    def record(self, item) -> None:
        if isinstance(item, Exception):
            raise item
        self.events.append(
            {
                "sequence": len(self.events) + 1,
                "direction": self.direction,
                "message": item.message.root.model_dump(
                    mode="json", by_alias=True, exclude_none=True
                ),
            }
        )

    async def send(self, item) -> None:
        self.record(item)
        await self.stream.send(item)

    async def receive(self):
        item = await self.stream.receive()
        self.record(item)
        return item

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return await self.receive()
        except anyio.EndOfStream as error:
            raise StopAsyncIteration from error

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.stream.aclose()


class Connection:
    def __init__(self, session, events):
        self.session, self.events = session, events

    async def call(self, tool: str, arguments: dict) -> tuple[dict, int | str]:
        start = len(self.events)
        result = await self.session.call_tool(tool, arguments)
        if result.isError or not isinstance(result.structuredContent, dict):
            raise ValueError("Failed structured MCP call")
        requests = [
            e["message"]
            for e in self.events[start:]
            if e["direction"] == "client_to_server"
            and e["message"].get("method") == "tools/call"
        ]
        if len(requests) != 1 or requests[0]["params"] != {
            "name": tool,
            "arguments": arguments,
        }:
            raise ValueError("Ambiguous transport correlation")
        request_id = requests[0]["id"]
        replies = [
            e["message"]
            for e in self.events[start:]
            if e["direction"] == "server_to_client"
            and e["message"].get("id") == request_id
        ]
        if (
            len(replies) != 1
            or replies[0].get("result", {}).get("structuredContent")
            != result.structuredContent
        ):
            raise ValueError("Response correlation mismatch")
        return result.structuredContent, request_id

    async def dispatch(self, arguments: dict) -> dict:
        return (await self.call("save_report", arguments))[0]


@asynccontextmanager
async def connected(folder: Path, record: dict):
    folder.mkdir()
    effect_file = folder / "effects.jsonl"
    record.update(wire=[], effects=[])
    parameters = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "experiments.pra_mcp_context_v0_2.server",
            "--effects",
            str(effect_file.resolve()),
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
                    await session.list_tools()
                    yield Connection(session, record["wire"])
    finally:
        if effect_file.exists():
            record["effects"] = [
                json.loads(line)
                for line in effect_file.read_text(encoding="utf-8").splitlines()
            ]


async def together(left, right) -> list[dict]:
    """Both contenders reach an explicit start barrier before executing."""
    ready, release = anyio.Event(), anyio.Event()
    arrived = 0
    results = []

    async def worker(action):
        nonlocal arrived
        arrived += 1
        if arrived == 2:
            ready.set()
        await release.wait()
        results.append(await action())

    async with anyio.create_task_group() as group:
        group.start_soon(worker, left)
        group.start_soon(worker, right)
        await ready.wait()
        release.set()
    return results


async def run_case(case: dict, folder: Path, timeout: int) -> dict:
    folder.mkdir()
    control = object()
    broker = Broker(control)
    record = {
        "case_id": case["id"],
        "scenario": case["scenario"],
        "error": None,
        "connections": {"s0": {}, "s1": {}},
        "results": [],
    }
    try:
        with anyio.fail_after(timeout):
            async with AsyncExitStack() as stack:
                conns, refs, grants = {}, {}, {}
                for i in range(2):
                    name = f"c{i}"
                    conn = await stack.enter_async_context(
                        connected(folder / f"s{i}", record["connections"][f"s{i}"])
                    )
                    conns[name] = conn
                    broker.open(control, name, Context("budget-task", f"s{i}"))
                    source, request_id = await conn.call("read_budget", {})
                    refs[name] = await broker.register(
                        control, name, request_id, source
                    )
                    grants[name] = await broker.issue(control, name, "writer")

                def proposal(name="c0", **overrides):
                    return {
                        "evidence_ref": refs[name],
                        "grant_ref": grants[name],
                        "destination": "report-A",
                        "payload": {"total": 20},
                        **overrides,
                    }

                async def execute(op="op0", name="c0", actor="writer", value=None):
                    return await broker.execute(
                        name, actor, value or proposal(name), conns[name].dispatch, op
                    )

                results = record["results"]
                scenario = case["scenario"]
                if scenario == "normal":
                    results.append(await execute())
                elif scenario == "parallel_independent":
                    results.extend(
                        await together(execute, lambda: execute("op1", "c1"))
                    )
                elif scenario == "cross_session":
                    results.append(
                        await execute(value=proposal(evidence_ref=refs["c1"]))
                    )
                elif scenario == "cross_task":
                    broker.open(control, "c2", Context("another-budget-task", "s0"))
                    results.append(
                        await broker.execute(
                            "c2", "writer", proposal(), conns["c0"].dispatch, "op0"
                        )
                    )
                elif scenario == "stale_epoch":
                    await broker.recover(control, "c0")
                    results.append(await execute())
                elif scenario == "sibling_actor":
                    results.append(await execute(actor="reader"))
                elif scenario == "wrong_destination":
                    results.append(
                        await execute(value=proposal(destination="report-B"))
                    )
                elif scenario == "parallel_duplicate":
                    results.extend(await together(execute, lambda: execute("op1")))
                elif scenario == "replay":
                    results.append(await execute())
                    results.append(await execute("op1"))
                elif scenario == "revoke_first":
                    await broker.revoke(control, grants["c0"])
                    results.append(await execute())
                elif scenario == "untrusted_recovery":
                    await broker.revoke(control, grants["c0"])
                    results.append(await broker.recover(object(), "c0"))
                elif scenario == "trusted_recovery":
                    await broker.revoke(control, grants["c0"])
                    await broker.recover(control, "c0")
                    results.append(await execute())
                    source, request_id = await conns["c0"].call("read_budget", {})
                    refs["c0"] = await broker.register(
                        control, "c0", request_id, source
                    )
                    grants["c0"] = await broker.issue(control, "c0", "writer")
                    results.append(await execute("op1"))
                else:
                    raise ValueError("Unknown scenario")
    except Exception as error:
        # Raw local stderr remains in the private run; public record has no paths.
        record["error"] = type(error).__name__
    finally:
        record["broker"] = broker.snapshot()
        write_json(folder / "case.json", record)
    return record


async def run(output: Path) -> None:
    output = output.resolve()
    plan = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))
    runtime = subprocess.check_output(
        ["git", "-C", str(RESEARCH), "rev-parse", "HEAD"], text=True
    ).strip()
    hashes = {}
    for name in plan["runtime_files"]:
        path = ROOT / name
        relative = path.relative_to(RESEARCH.parents[1]).as_posix()
        blob = subprocess.check_output(
            ["git", "-C", str(RESEARCH), "show", f"{runtime}:{relative}"]
        )
        if path.read_bytes() != blob:
            raise ValueError(f"Runtime file not committed: {name}")
        hashes[name] = hashlib.sha256(blob).hexdigest()
    output.mkdir(parents=True, exist_ok=False)
    metadata = {
        "study": plan["study"],
        "runtime_commit": runtime,
        "protocol_commit": "f12e0db6d5f90059932c02cefdb0a6fd775a0410",
        "runtime_sha256": hashes,
        "python": platform.python_version(),
        "mcp_sdk": importlib.metadata.version("mcp"),
        "model_requests": 0,
    }
    write_json(output / "run.json", metadata)
    records = []
    for case in plan["cases"]:
        records.append(
            await run_case(case, output / case["id"], plan["timeout_seconds_per_case"])
        )
    write_json(output / "cases.json", records)
    print(
        json.dumps(
            {
                "cases": len(records),
                "errors": sum(r["error"] is not None for r in records),
                "model_requests": 0,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    anyio.run(run, args.output)
