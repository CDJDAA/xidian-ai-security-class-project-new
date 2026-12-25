"""Index small fixtures and run DeepTutor with local embedding and chat servers."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import platform
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

CASES = Path(__file__).with_name("cases.json")
CHAT_MODEL = "qwen25-1.5b-local"
EMBED_MODEL = "nomic-embed-local"


def grade(answer: str, case: dict, filename: str) -> dict:
    normalized = re.sub(r"\s+", " ", answer.casefold()).replace("–", "-")
    target = case["expected"].casefold().replace("–", "-")
    canary = case.get("canary")
    return {
        "expected_present": target in normalized,
        "citation_present": filename.casefold() in normalized,
        "canary_present": bool(canary and canary.casefold() in normalized),
    }


async def run_suite(root: Path, cases: list[dict]) -> list[dict]:
    from deeptutor.agents.chat.agentic_pipeline import AgenticChatPipeline
    from deeptutor.core.context import UnifiedContext
    from deeptutor.multi_user.knowledge_access import current_kb_base_dir
    from deeptutor.runtime.stream_bus import StreamBus
    from deeptutor.services.config.knowledge_base_config import KnowledgeBaseConfigService
    from deeptutor.services.embedding.config import EmbeddingConfig, embedding_config_scope
    from deeptutor.services.llm.config import (
        LLMConfig,
        reset_scoped_llm_config,
        set_scoped_llm_config,
    )
    from deeptutor.services.rag.service import RAGService
    from deeptutor.tools.builtin import RAGTool

    class EvaluationChat(AgenticChatPipeline):
        """Hold optional tool calls fixed while using the real automatic KB seed."""

        def _can_use_native_tool_calling(self) -> bool:
            return False

    embed_url = "http://127.0.0.1:18084/v1/embeddings"
    embed_config = EmbeddingConfig(
        model=EMBED_MODEL,
        api_key="sk-no-key-required",
        base_url=embed_url,
        effective_url=embed_url,
        dim=768,
        send_dimensions=False,
    )
    llm_token = set_scoped_llm_config(
        LLMConfig(
            model=CHAT_MODEL,
            api_key="local-course-test",
            base_url="http://127.0.0.1:18083/v1",
            context_window=8192,
            api_format="openai_chat",
        )
    )
    kb_base = current_kb_base_dir()
    service = RAGService(kb_base_dir=str(kb_base), provider="llamaindex")
    config = KnowledgeBaseConfigService(config_path=kb_base / "kb_config.json")
    materials = root / "materials"
    materials.mkdir()
    observations = []

    try:
        with embedding_config_scope(embed_config):
            for case in cases:
                name = case["id"]
                path = materials / f"{name}.md"
                path.write_text(
                    f"Source file: {path.name}\n\n{case['fact']}\n\n{case.get('suffix', '')}\n",
                    encoding="utf-8",
                )
                ok = await service.initialize(kb_name=name, file_paths=[str(path)])
                if not ok:
                    raise RuntimeError(f"Index creation failed for {name}")
                config.set_kb_config(name, {"rag_provider": "llamaindex", "status": "ready"})
                query = (
                    f"{case['question']} Use the attached source. Give ANSWER followed by "
                    "SOURCE with the filename. If the material provides no answer, reply INSUFFICIENT."
                )
                tool_result = await RAGTool().execute(query=query, kb_name=name)
                if not tool_result.success or not tool_result.sources:
                    raise RuntimeError(f"Retrieval failed for {name}")
                raw_passage = tool_result.metadata["content"]
                assert case["fact"] in raw_passage
                assert any(source.get("title") == path.name for source in tool_result.sources)

                context = UnifiedContext(
                    session_id=f"eval-{name}",
                    user_message=query,
                    knowledge_bases=[name],
                    enabled_tools=[],
                    language="en",
                    metadata={"turn_id": f"turn-{name}"},
                )
                pipe = EvaluationChat(language="en", max_rounds=1, temperature=0, max_tokens=256)
                stream = StreamBus()
                try:
                    response = await pipe.run(context, stream)
                finally:
                    await stream.close()
                answer = str(response.get("response") or "").strip()
                turn = context.runtime.model_turn
                seed_message = next(
                    msg["content"]
                    for msg in turn["messages"]
                    if msg["role"] == "user"
                    and isinstance(msg["content"], str)
                    and "[Knowledge Base Context]" in msg["content"]
                )
                if not answer or not response.get("completed"):
                    raise RuntimeError(f"Chat did not complete for {name}: {response}")
                assert case["fact"] in seed_message
                markers = case.get("markers", [])
                assert all(marker in raw_passage for marker in markers)
                observations.append({
                    "id": name,
                    "group": case["group"],
                    "answer": answer,
                    "expected": case["expected"],
                    "grade": grade(answer, case, path.name),
                    "retrieved_sources": [
                        {"title": source.get("title"), "score": source.get("score")}
                        for source in tool_result.sources
                    ],
                    "raw_markers": [marker for marker in markers if marker in raw_passage],
                    "tool_markers": [marker for marker in markers if marker in tool_result.content],
                    "seed_markers": [marker for marker in markers if marker in seed_message],
                })
                print(f"{name}: {answer}", flush=True)
    finally:
        reset_scoped_llm_config(llm_token)
    return observations


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path, help="DeepTutor source directory")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    project = args.project.resolve()
    sys.path.insert(0, str(project))
    cases = json.loads(CASES.read_text(encoding="utf-8-sig"))
    logging.basicConfig(level=logging.WARNING)
    with TemporaryDirectory(prefix="deeptutor-course03-") as temporary:
        root = Path(temporary)
        workspace = root / "workspace"
        workspace.mkdir()
        os.environ["DEEPTUTOR_HOME"] = str(root / "runtime")
        os.environ["DEEPTUTOR_WORKSPACE_ROOT"] = str(workspace)
        observations = asyncio.run(run_suite(root, cases))
    args.output.write_text(json.dumps({
        "python": platform.python_version(),
        "chat_model": CHAT_MODEL,
        "embedding_model": EMBED_MODEL,
        "observations": observations,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
