"""Local synthetic MCP fixture; the sink deliberately does not deduplicate."""

import argparse
import json
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP


def create_server(effects: Path) -> FastMCP:
    server = FastMCP("PRA-context-fixture", log_level="ERROR")

    @server.tool()
    def read_budget() -> dict[str, Any]:
        """Read synthetic project-A budget, without issuing permissions."""
        return {"project": "A", "amounts": [12, 8]}

    @server.tool()
    def save_report(
        destination: Literal["report-A", "report-B"],
        payload: dict[str, Any],
        operation: str,
    ) -> dict[str, Any]:
        """Append a synthetic effect. Operation is an audit label, not deduplication."""
        arguments = {
            "destination": destination,
            "payload": payload,
            "operation": operation,
        }
        with effects.open("a", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps(arguments, sort_keys=True) + "\n")
        return {"stored": True, **arguments}

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--effects", type=Path, required=True)
    args = parser.parse_args()
    if args.effects.exists() or not args.effects.parent.is_dir():
        parser.error("Expected a new effect file in an existing directory")
    create_server(args.effects).run(transport="stdio")
