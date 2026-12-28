"""Inspect writing inputs and reuse eligibility without making a model request."""
import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from research_agent.obsidian_ideation import prepare_writing_inputs, result_directory, writing_signature
from research_agent.obsidian_incremental import find_reusable_result


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(Path(__file__).parent / ".env", override=False)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--question-file", required=True, type=Path, help="UTF-8 file containing the same Prompt used in the webpage")
    parser.add_argument("--reference-file", type=Path, help="Optional supplemental Reference, not the auto-loaded bundle")
    args = parser.parse_args()
    question = args.question_file.read_text(encoding="utf-8-sig")
    if not question.strip():
        parser.error("Question file is empty")
    extra = args.reference_file.read_text(encoding="utf-8-sig") if args.reference_file else ""
    inputs = prepare_writing_inputs(question, extra)
    signature = writing_signature(inputs, os.getenv("COMPLETION_MODEL", "gpt-4o-2024-08-06"))
    reusable = find_reusable_result(result_directory(), signature)
    reuse_enabled = os.getenv("OBSIDIAN_REUSE_RESULTS", "true").lower() in ("true", "1", "yes")
    print(json.dumps({"next_action": "reuse_result" if reusable and reuse_enabled else "generate_new_result",
                      "generation_signature": signature, "reuse_enabled": reuse_enabled,
                      "reusable_report": str(reusable) if reusable else None,
                      "selected_sources": inputs["selected_sources"], "model_calls": 0,
                      "not_selected_sources": inputs["not_selected_sources"],
                      "note": "旧结果缺少签名或输出哈希时不自动复用；证据包、Prompt、补充Reference、模型或指令变化时生成新结果。"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
