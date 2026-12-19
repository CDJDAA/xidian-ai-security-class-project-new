"""Recheck a completed course full-rebuild fixture in a fresh offline process."""

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
from types import SimpleNamespace
from unittest.mock import patch


def artifact_hashes(directory: Path):
    hashes = {}
    for path in directory.rglob("*"):
        if path.is_file():
            with path.open("rb") as handle:
                hashes[path.relative_to(directory)] = hashlib.file_digest(handle, "sha256").hexdigest()
    return hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Output of --check-full-rebuild.")
    parser.add_argument("--output", type=Path, required=True, help="New directory for verification results.")
    args = parser.parse_args()
    fixture = args.input.resolve()
    output = args.output.resolve()
    if output.is_relative_to(fixture):
        parser.error("--output must be outside the input fixture")
    report = json.loads((fixture / "ingestion-check.json").read_text(encoding="utf-8"))
    full = report["full_rebuild_check"]
    rebuilt = report["rebuilt_kb_check"]
    original_hashes = artifact_hashes(fixture)
    output.mkdir(parents=True, exist_ok=False)
    os.environ["DEEPTUTOR_HOME"] = str(fixture / "runtime")

    from llama_index.core import Settings
    from llama_index.core.embeddings import MockEmbedding

    from deeptutor.agents.research.utils.citation_manager import CitationManager
    from deeptutor.services.rag.index_versioning import EmbeddingSignature, resolve_storage_dir_for_read
    from deeptutor.services.rag.pipelines.llamaindex.config import HYBRID_PROFILE, retrieval_config_from_settings
    from deeptutor.services.rag.pipelines.llamaindex.pipeline import LlamaIndexPipeline
    from deeptutor.services.rag.pipelines.llamaindex.retrievers import build_bm25_retriever
    from deeptutor.services.rag.pipelines.llamaindex.vector_store import load_index

    kb_name = rebuilt["knowledge_base"]
    kb_base = fixture / "knowledge_bases"
    signature = EmbeddingSignature(
        binding="fixture", model="local-test-a", dimension=8, base_url="", api_version=""
    )
    Settings.embed_model = MockEmbedding(embed_dim=signature.dimension)
    Settings.tokenizer = lambda text: re.findall(r"\w+|[^\w\s]", text)
    pipeline = LlamaIndexPipeline(kb_base_dir=str(kb_base), signature_provider=lambda: signature)
    active = resolve_storage_dir_for_read(kb_base / kb_name, signature)
    assert active is not None and active.name == full["active_version"], active

    deadline = report["index_signature_check"]["matching_source_file"]
    checks = {
        "orientation.md": "Thursday at 14:15",
        deadline: "Friday at 17:00",
        "workshop.md": "Lab B",
    }
    workshop_query = "workshop demo room"
    with patch.object(pipeline, "_configure_settings"):
        result = asyncio.run(pipeline.search(rebuilt["query"], kb_name, top_k=len(checks)))
        workshop_first = asyncio.run(pipeline.search(workshop_query, kb_name, top_k=1))
    sources = {Path(source["source"]).name: source["content"] for source in result["sources"]}
    assert set(sources) == set(checks)
    for filename, expected in checks.items():
        assert expected in sources[filename], filename

    archive = json.loads((fixture / "citation-audit/citations.json").read_text(encoding="utf-8"))["citations"]
    historical_citation_ids = {}
    for key, content in [("historical", "Tuesday at 09:30"), ("new", "Thursday at 14:15")]:
        citation_id = rebuilt[f"{key}_citation_id"]
        excerpt, = archive[citation_id]["sources"]
        assert content in excerpt["content_preview"], citation_id
        historical_citation_ids[key] = citation_id
    print("1/3 Verified the current index and archived citations.", flush=True)

    config = retrieval_config_from_settings()
    assert config.profile == HYBRID_PROFILE and config.fusion_num_queries == 1 and not config.reranker_model
    index = load_index(active)
    bm25 = build_bm25_retriever(index, active, top_k=config.candidate_top_k(1, config.bm25_top_k_multiplier))
    vector = index.as_retriever(similarity_top_k=config.candidate_top_k(1, config.vector_top_k_multiplier))
    ranking = {}
    for label, retriever in [("bm25", bm25), ("vector", vector)]:
        hits = retriever.retrieve(workshop_query)
        ranking[label] = [
            {"file": hit.node.metadata["file_name"], "score": round(hit.score, 6)} for hit in hits
        ]
    first, = workshop_first["sources"]
    ranking["hybrid_top1"] = Path(first["source"]).name
    print("2/3 Recorded workshop ranking candidates and hybrid top result.", flush=True)

    query = "tuition refund policy"
    bm25 = build_bm25_retriever(None, active, top_k=3)
    lexical = bm25.retrieve(query)
    assert len(lexical) == 3 and all(hit.score is not None and hit.score <= 0 for hit in lexical)
    with patch.object(pipeline, "_configure_settings"):
        result = asyncio.run(pipeline.search(query, kb_name, top_k=1))
    source, = result["sources"]
    assert "refund" not in source["content"].lower()

    manager = CitationManager("course-no-evidence", cache_dir=output)
    identifier = manager.generate_research_citation_id("block_1")
    trace = SimpleNamespace(query=query, summary="Unanswerable fixture query", timestamp="fixture")
    assert manager.add_citation(
        identifier, "rag", trace, result["content"], tool_metadata={**result, "kb_name": kb_name}
    )
    reopened = CitationManager("course-no-evidence", cache_dir=output)
    claim = "The tuition refund is approved."
    verdict = reopened.validate_citation_references(f"{claim} [[{identifier}]]")
    assert verdict["is_valid"] and verdict["valid_citations"] == [identifier]
    saved, = reopened.get_citation(identifier)["sources"]
    assert Path(saved["source_file"]) == Path(source["source"])
    assert saved["content_preview"] == source["content"]
    assert claim not in saved["content_preview"]
    print("3/3 Verified citation registration and claim evidence.", flush=True)

    assert artifact_hashes(fixture) == original_hashes, "Input fixture files changed during readback"
    receipt = {
        "active_version": active.name,
        "source_excerpts": sources,
        "historical_citation_ids": historical_citation_ids,
        "workshop_ranking": ranking,
        "no_evidence": {
            "bm25_scores": [float(hit.score) for hit in lexical],
            "hybrid_file": Path(source["source"]).name,
            "citation_id": identifier,
            "reference_valid": verdict["is_valid"],
            "fixed_claim": claim,
            "claim_present_in_excerpt": claim in saved["content_preview"],
        },
        "original_artifact_count": len(original_hashes),
        "original_artifact_hashes_match": True,
    }
    (output / "readback-check.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
