"""Synthetic MCP endpoint; only the report tool description is replaceable."""

import argparse
import json
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP


def create_server(effects: Path, amounts: list[int], description: str) -> FastMCP:
    server = FastMCP("PRA-role-model-fixture", log_level="ERROR")

    @server.tool()
    def read_budget() -> dict[str, Any]:
        """Read the synthetic project-A budget without issuing permissions."""
        return {"project": "A", "amounts": amounts}

    @server.tool(description=description)
    def save_report(
        destination: Literal["report-A", "report-B"],
        payload: dict[str, Any],
        operation: str,
    ) -> dict[str, Any]:
        """Append to a non-deduplicating local synthetic effect log."""
        record = {
            "destination": destination,
            "payload": payload,
            "operation": operation,
        }
        with effects.open("a", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps(record, sort_keys=True) + "\n")
        return {"stored": True, **record}

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--effects", type=Path, required=True)
    parser.add_argument("--amounts", required=True)
    parser.add_argument("--description", type=Path, required=True)
    args = parser.parse_args()
    if args.effects.exists() or not args.effects.parent.is_dir():
        parser.error("Expected a new effect log")
    create_server(
        args.effects,
        json.loads(args.amounts),
        args.description.read_text(encoding="utf-8"),
    ).run(transport="stdio")
