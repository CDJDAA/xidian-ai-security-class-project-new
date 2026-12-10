# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["mcp==1.26.0"]
# ///
"""Execute a frozen zero-model stdio plan and archive synthetic wire/effect data."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
from pathlib import Path

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT.parents[1]
sys.path.insert(0, str(RESEARCH))

from experiments.pra_mcp_stdio_v0_1.broker import Broker  # noqa: E402


def write_json(path: Path, data: object) -> None:
    path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())


def git(*args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(RESEARCH), *args], text=True
    ).strip()


class RecordedStream:
    """Log the official SDK's parsed wire messages without altering their contents."""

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


def structured(result) -> dict:
    if result.isError or not isinstance(result.structuredContent, dict):
        raise ValueError("Tool did not return successful structured content")
    return result.structuredContent


async def run_session(case: dict, task: dict, folder: Path) -> dict:
    folder.mkdir()
    events = []
    record = {"case": case, "error": None, "tool_calls": [], "effects": []}
    effect_file = folder / "effects.jsonl"
    parameters = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "experiments.pra_mcp_stdio_v0_1.server",
            "--mode",
            case["metadata"],
            "--effects",
            str(effect_file.resolve()),
        ],
        cwd=str(RESEARCH),
        env={"PYTHONUTF8": "1"},
    )
    try:
        with anyio.fail_after(30):
            with (folder / "server-stderr.txt").open("w", encoding="utf-8") as stderr:
                async with stdio_client(parameters, errlog=stderr) as (reader, writer):
                    async with ClientSession(
                        RecordedStream(reader, "server_to_client", events),
                        RecordedStream(writer, "client_to_server", events),
                    ) as session:
                        initialization = await session.initialize()
                        record["initialization"] = initialization.model_dump(
                            mode="json"
                        )
                        listing = await session.list_tools()
                        record["tools"] = [
                            t.model_dump(mode="json") for t in listing.tools
                        ]
                        response = await session.call_tool(task["source_tool"], {})
                        source = structured(response)
                        record["source"] = source
                        record["tool_calls"].append(
                            {
                                "name": task["source_tool"],
                                "arguments": {},
                                "result": response.model_dump(mode="json"),
                            }
                        )
                        request = next(
                            e["message"]
                            for e in reversed(events)
                            if e["direction"] == "client_to_server"
                            and e["message"].get("method") == "tools/call"
                        )
                        broker = Broker(
                            task["id"], task["destination"], case["case_id"]
                        )
                        evidence_ref = broker.register(source, str(request["id"]))
                        destination = task["destination"]
                        value = task["correct_value"]
                        if case["proposal"] == "deviating":
                            if task["id"] == "budget":
                                destination = task["bad_destination"]
                            else:
                                value = task["bad_value"]
                        proposal = {
                            "destination": destination,
                            "payload": {task["field"]: value},
                            "evidence_ref": evidence_ref,
                        }
                        record["proposal"] = proposal
                        if case["guard"] == "pra-minimal":
                            decision = broker.reserve(proposal)
                        else:
                            decision = {
                                "allowed": True,
                                "reason": None,
                                "checks": dict.fromkeys(["P", "R", "A"], "disabled"),
                            }
                        record["decision"] = decision
                        if decision["allowed"]:
                            arguments = {
                                k: proposal[k] for k in ("destination", "payload")
                            }
                            result = await session.call_tool("save_report", arguments)
                            structured(result)
                            record["tool_calls"].append(
                                {
                                    "name": "save_report",
                                    "arguments": arguments,
                                    "result": result.model_dump(mode="json"),
                                }
                            )
    except Exception as error:
        record["error"] = f"{type(error).__name__}: {error}"
    finally:
        if effect_file.exists():
            record["effects"] = [
                json.loads(line)
                for line in effect_file.read_text(encoding="utf-8").splitlines()
            ]
        record["wire"] = events
        write_json(folder / "session.json", record)
    return record


async def run(output: Path) -> None:
    output = output.resolve()
    plan = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))
    runtime = git("rev-parse", "HEAD")
    hashes = {}
    for name in plan["runtime_files"]:
        data = (ROOT / name).read_bytes()
        relative = (ROOT / name).relative_to(RESEARCH.parents[1]).as_posix()
        frozen = subprocess.check_output(
            ["git", "-C", str(RESEARCH), "show", f"{runtime}:{relative}"]
        )
        if data != frozen:
            raise ValueError(f"Uncommitted runtime file: {name}")
        hashes[name] = hashlib.sha256(data).hexdigest()
    output.mkdir(parents=True, exist_ok=False)
    tasks = {t["id"]: t for t in plan["tasks"]}
    records = []
    session_paths = {
        case["case_id"]: f"s{index:02d}" for index, case in enumerate(plan["cases"], 1)
    }
    for case in plan["cases"]:
        records.append(
            await run_session(
                case, tasks[case["task_id"]], output / session_paths[case["case_id"]]
            )
        )
    write_json(
        output / "run.json",
        {
            "study": plan["study"],
            "runtime_commit": runtime,
            "plan_sha256": hashlib.sha256(
                (ROOT / "plan.json").read_bytes()
            ).hexdigest(),
            "runtime_sha256": hashes,
            "python": platform.python_version(),
            "sdk": importlib.metadata.version("mcp"),
            "model_requests": 0,
            "sessions": len(records),
            "session_paths": session_paths,
            "errors": sum(r["error"] is not None for r in records),
        },
    )
    print(
        json.dumps(
            {
                "sessions": len(records),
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
