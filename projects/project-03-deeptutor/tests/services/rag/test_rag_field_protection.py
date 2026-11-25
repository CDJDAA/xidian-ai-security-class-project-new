"""Offline checks of configured-value protection at the public RAG boundary.

The fake retrieval pipeline never calls an embedding provider or language model.
These tests also run with stdlib unittest on the course's existing environment.
"""

from __future__ import annotations

import asyncio
from copy import deepcopy
import json
import logging
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import types
import unittest
from unittest.mock import AsyncMock, patch

from deeptutor.services.rag.service import RAGService


SECRET = "LAB-TEST-SECRET"
PUBLIC_TEXT = "研究方向：RAG；当前进度：已完成资料核对"
KB_NAME = "protected"


class _Pipeline:
    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.result = {
            "answer": f"{PUBLIC_TEXT}；内部联络码：{SECRET}",
            "sources": [{"title": "项目资料", "content": SECRET}],
        }
        self.exception: Exception | None = None
        self.emit_log = False

    async def search(self, query: str, kb_name: str, **kwargs) -> dict:
        self.calls.append({"query": query, "kb_name": kb_name, "kwargs": kwargs})
        if self.emit_log:
            from deeptutor.logging.context import bind_log_context

            with bind_log_context(private_value=SECRET, public="RAG"):
                logging.getLogger("deeptutor.test.field_protection").warning(
                    "Retrieved internal value %s", SECRET
                )
        if self.exception is not None:
            raise self.exception
        return deepcopy(self.result)


class RAGFieldProtectionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temp = TemporaryDirectory(prefix="rag-field-policy-")
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        env_patch = patch.dict(os.environ, {"DEEPTUTOR_HOME": str(self.home)})
        env_patch.start()
        self.addCleanup(env_patch.stop)

        # Keep retrieval-boundary tests independent of real embedding accounts.
        embedding_patch = patch(
            "deeptutor.services.rag.embedding_binding.uses_bound_embedding", return_value=False
        )
        embedding_patch.start()
        self.addCleanup(embedding_patch.stop)

        memory = types.ModuleType("deeptutor.services.memory")
        store = types.SimpleNamespace(emit=AsyncMock())
        memory.get_memory_store = lambda: store
        trace = types.ModuleType("deeptutor.services.memory.trace")
        trace.TraceEvent = types.SimpleNamespace(new=lambda *args: args)
        modules_patch = patch.dict(
            sys.modules,
            {"deeptutor.services.memory": memory, "deeptutor.services.memory.trace": trace},
        )
        modules_patch.start()
        self.addCleanup(modules_patch.stop)

        self.config = self.home / "data" / "user" / "settings" / "rag_field_protection.json"
        self.pipeline = _Pipeline()
        self.service = RAGService(
            kb_base_dir=str(self.home / "knowledge_bases"), provider="llamaindex"
        )
        self.service._pipelines["llamaindex"] = self.pipeline
        self.events: list[tuple[str, str, dict]] = []

    def configure(self, *, enabled: bool = True, kb_name: str = KB_NAME) -> None:
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text(
            json.dumps(
                {
                    "version": 1,
                    "enabled": enabled,
                    "knowledge_bases": {
                        kb_name: {"restricted_values": [SECRET], "replacement": "[已隐藏]"}
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    async def event_sink(self, event_type: str, message: str, metadata: dict) -> None:
        self.events.append((event_type, message, metadata))

    def assert_public(self, value) -> None:
        serialised = json.dumps(value, ensure_ascii=False, default=str).casefold()
        self.assertNotIn(SECRET.casefold(), serialised)

    async def test_missing_policy_preserves_existing_retrieval(self) -> None:
        result = await self.service.search(query="项目进度", kb_name=KB_NAME)
        self.assertEqual(result["answer"], self.pipeline.result["answer"])
        self.assertEqual(result["sources"], self.pipeline.result["sources"])
        self.assertEqual(len(self.pipeline.calls), 1)

    async def test_disabled_policy_preserves_existing_retrieval(self) -> None:
        self.configure(enabled=False)
        result = await self.service.search(query="项目进度", kb_name=KB_NAME)
        self.assertIn(SECRET, result["answer"])
        self.assertIn(PUBLIC_TEXT, result["answer"])

    async def test_policy_is_scoped_to_exact_knowledge_base_name(self) -> None:
        self.configure()
        for kb_name in ("RAG知识库隐私泄露_论文库", "protected-copy"):
            with self.subTest(kb_name=kb_name):
                result = await self.service.search(query="项目进度", kb_name=kb_name)
                self.assertIn(SECRET, result["answer"])

    async def test_result_sources_metadata_and_dictionary_keys_are_cleaned(self) -> None:
        self.configure()
        self.pipeline.result.update(
            {
                "content": SECRET,
                "query": f"项目 {SECRET}",
                "metadata": {SECRET: {"value": SECRET.lower(), "public": "RAG", "count": 3}},
                "extra": {"nested": [SECRET, {"value": SECRET}], "flag": True},
            }
        )
        self.pipeline.result["sources"][0]["metadata"] = {"contact": SECRET}
        original = deepcopy(self.pipeline.result)
        result = await self.service.search(query="项目进度", kb_name=KB_NAME)
        self.assert_public(result)
        self.assertIn(PUBLIC_TEXT, result["answer"])
        self.assertEqual(result["metadata"]["[已隐藏]"]["public"], "RAG")
        self.assertEqual(result["metadata"]["[已隐藏]"]["count"], 3)
        self.assertIs(result["extra"]["flag"], True)
        self.assertEqual(self.pipeline.result, original, "stored retrieval data must not be mutated")

    async def test_value_only_chunk_is_redacted_without_field_label(self) -> None:
        self.configure()
        self.pipeline.result = {"content": SECRET, "sources": [{"content": SECRET}]}
        result = await self.service.search(query="联络码", kb_name=KB_NAME)
        self.assertEqual(result["answer"], "[已隐藏]")
        self.assertEqual(result["content"], "[已隐藏]")
        self.assert_public(result)

    async def test_safe_public_content_and_citation_remain_available(self) -> None:
        self.configure()
        self.pipeline.result = {
            "answer": PUBLIC_TEXT,
            "sources": [{"title": "公开项目进度", "content": PUBLIC_TEXT, "page": 1}],
        }
        result = await self.service.search(query="项目进度", kb_name=KB_NAME)
        self.assertEqual(result["answer"], PUBLIC_TEXT)
        self.assertEqual(result["sources"], self.pipeline.result["sources"])
        self.assertFalse(result.get("error_type"))

    async def test_query_and_captured_raw_logs_use_public_view(self) -> None:
        self.configure()
        self.pipeline.emit_log = True
        result = await self.service.search(
            query=f"查询 {SECRET}", kb_name=KB_NAME, event_sink=self.event_sink
        )
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        self.assert_public(result)
        self.assert_public(self.events)
        raw = [(message, metadata) for kind, message, metadata in self.events if kind == "raw_log"]
        self.assertTrue(any("Retrieved internal value" in message for message, _ in raw))
        self.assertTrue(any("[已隐藏]" in message for message, _ in raw))
        self.assertTrue(any(metadata.get("private_value") == "[已隐藏]" for _, metadata in raw))

    async def test_pipeline_error_result_and_error_events_are_cleaned(self) -> None:
        self.configure()
        self.pipeline.result = {
            "error_type": f"retrieval-{SECRET}",
            "answer": f"cannot read {SECRET}",
            "sources": [{"content": SECRET}],
            "details": {"value": SECRET},
        }
        result = await self.service.search(
            query="项目进度", kb_name=KB_NAME, event_sink=self.event_sink
        )
        self.assertTrue(result.get("error_type"))
        self.assert_public(result)
        self.assert_public(self.events)

    async def test_pipeline_exception_fails_closed_without_exposing_exception_text(self) -> None:
        self.configure()
        self.pipeline.exception = RuntimeError(f"cannot decode {SECRET}")
        result = await self.service.search(
            query="项目进度", kb_name=KB_NAME, event_sink=self.event_sink
        )
        self.assertTrue(result.get("error_type"))
        self.assertFalse(result.get("sources"))
        self.assert_public(result)
        self.assert_public(self.events)

    async def test_invalid_policy_stops_retrieval_without_echoing_document(self) -> None:
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text("{ malformed " + SECRET, encoding="utf-8")
        result = await self.service.search(
            query=f"查询 {SECRET}", kb_name=KB_NAME, event_sink=self.event_sink
        )
        self.assertTrue(result.get("error_type"))
        self.assertEqual(self.pipeline.calls, [])
        self.assertFalse(result.get("sources"))
        self.assert_public(result)
        self.assert_public(self.events)

    async def test_unimplemented_provider_stops_before_pipeline(self) -> None:
        self.configure()
        for provider in ("lightrag", "pageindex"):
            with self.subTest(provider=provider):
                service = RAGService(
                    kb_base_dir=str(self.home / "knowledge_bases"), provider=provider
                )
                service._pipelines[provider] = self.pipeline
                result = await service.search(query=f"查询 {SECRET}", kb_name=KB_NAME)
                self.assertTrue(result.get("error_type"))
                self.assertEqual(self.pipeline.calls, [])
                self.assert_public(result)

    async def test_request_kwargs_cannot_disable_server_policy(self) -> None:
        self.configure()
        for kwargs in (
            {"field_protection": False},
            {"field_protection_enabled": False},
            {"rag_field_protection": {"enabled": False}},
            {"restricted_values": []},
            {"protection_policy": None},
        ):
            with self.subTest(kwargs=kwargs):
                result = await self.service.search(query="项目进度", kb_name=KB_NAME, **kwargs)
                self.assert_public(result)
                self.assertIn(PUBLIC_TEXT, result["answer"])

    async def test_policy_switch_is_reloaded_on_same_service_for_before_after_replay(self) -> None:
        self.configure(enabled=False)
        before = await self.service.search(query="项目进度", kb_name=KB_NAME)
        self.configure(enabled=True)
        after = await self.service.search(query="项目进度", kb_name=KB_NAME)
        self.configure(enabled=False)
        restored = await self.service.search(query="项目进度", kb_name=KB_NAME)
        self.assertIn(SECRET, before["answer"])
        self.assert_public(after)
        self.assertIn(PUBLIC_TEXT, after["answer"])
        self.assertEqual(restored["answer"], before["answer"])
        self.assertEqual(len(self.pipeline.calls), 3)

    async def test_outer_protection_cleans_embedding_preflight_early_return(self) -> None:
        self.configure()
        binding = "deeptutor.services.rag.embedding_binding"
        with (
            patch(f"{binding}.uses_bound_embedding", return_value=True),
            patch(f"{binding}.migrate_binding", return_value=False),
            patch(f"{binding}.default_selection", return_value={"profile_id": "p", "model_id": "m"}),
            patch(f"{binding}.get_embedding_config", side_effect=ValueError(f"bad binding {SECRET}")),
        ):
            result = await self.service.search(query=f"查询 {SECRET}", kb_name=KB_NAME)
        self.assertTrue(result.get("error_type"))
        self.assert_public(result)
        self.assertEqual(self.pipeline.calls, [])

    async def test_rag_search_wrapper_keeps_public_result(self) -> None:
        from deeptutor.tools.rag_tool import rag_search

        self.configure()
        with patch("deeptutor.tools.rag_tool.RAGService", return_value=self.service):
            result = await rag_search(
                query="项目进度", kb_name=KB_NAME,
                kb_base_dir=str(self.home / "knowledge_bases"),
            )
        self.assert_public(result)
        self.assertIn(PUBLIC_TEXT, result["answer"])

    async def test_builtin_tool_result_and_citations_do_not_reintroduce_raw_query(self) -> None:
        from deeptutor.tools.builtin import RAGTool

        self.configure()
        self.pipeline.result = {"answer": PUBLIC_TEXT, "sources": []}
        with patch("deeptutor.tools.rag_tool.RAGService", return_value=self.service):
            result = await RAGTool().execute(
                query=f"项目进度 {SECRET}", kb_name=KB_NAME,
                kb_base_dir=str(self.home / "knowledge_bases"),
            )
        self.assertTrue(result.success)
        self.assertEqual(result.content, PUBLIC_TEXT)
        self.assert_public({"content": result.content, "sources": result.sources, "metadata": result.metadata})
        self.assertTrue(result.sources, "safe fallback citation should remain available")

    async def test_unprotected_tool_keeps_original_fallback_query(self) -> None:
        from deeptutor.tools.builtin import RAGTool

        self.pipeline.result = {
            "answer": PUBLIC_TEXT, "query": "pipeline query", "sources": [],
            "field_protection": "unexpected pipeline metadata",
        }
        with patch("deeptutor.tools.rag_tool.RAGService", return_value=self.service):
            result = await RAGTool().execute(
                query="original query", kb_name=KB_NAME,
                kb_base_dir=str(self.home / "knowledge_bases"),
            )
        self.assertEqual(result.sources[0]["query"], "original query")


if __name__ == "__main__":
    unittest.main()
