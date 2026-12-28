"""Export reviewed Obsidian notes without starting Docker or making API calls."""
import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

from research_agent.obsidian_reference import config_from_env, export_bundle


def main():
    # Windows terminals/pipes may otherwise encode Chinese as the legacy code page.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    load_dotenv(Path(__file__).parent / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--title", default="多Agent协作的安全防护")
    parser.add_argument("--slug", default="multi-agent-security")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    result = export_bundle(config_from_env(), args.title, args.slug, args.dry_run)
    print(f"Selected: {result['selected_count']}; excluded: {len(result['excluded'])}")
    print(f"Scan: {result['scan_status']}; next: {result['next_action']}")
    for kind, paths in result["changes"].items():
        print(f"{kind}: {len(paths)}")
        if kind != "unchanged":
            for path in paths:
                print(f"  {path}")
    for note in result["selected"]:
        print(f"IN  {note['path']} (locators={len(note['evidence_locators'])})")
    for note in result["excluded"]:
        print(f"OUT {note['path']}: {note['reason']}")
    if not args.dry_run:
        print(f"Reference: {result['reference_path']}")
        print(f"Manifest: {result['manifest_path']}")


if __name__ == "__main__":
    main()
