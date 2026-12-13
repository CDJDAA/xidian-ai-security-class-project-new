"""Offline checks for the trusted policy and public RAG result view.

Run with ``python -m unittest discover -s tests/services/rag -p test_field_protection.py``.
No provider, embedding, model or running knowledge base is used.
"""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import deeptutor.services.rag.field_protection as protection
from deeptutor.services.rag.field_protection import (
    FieldPolicy,
    FieldProtectionConfigError,
    FieldProtectionDataError,
    load_field_policy,
)


class TestFieldPolicy(unittest.TestCase):
    def setUp(self) -> None:
        self.secret = "LAB-TEST-012345"
        self.policy = FieldPolicy((self.secret,))

    def test_redacts_value_only_chunk_without_field_label(self) -> None:
        self.assertEqual(self.policy.sanitize_text(self.secret), "[已隐藏]")
        self.assertEqual(self.policy.sanitize_text(self.secret.lower()), "[已隐藏]")

    def test_nested_results_sources_keys_and_metadata_are_copied(self) -> None:
        original = {
            "content": f"项目名称：青岚资料检索\n内部联络码：{self.secret}",
            "answer": self.secret,
            "sources": [{"text": self.secret, "metadata": {self.secret: [self.secret]}}],
            "trace": ("公开进度：已整理三篇笔记", {"value": self.secret}),
            "score": 0.8,
            "count": 3,
            "ready": True,
            "empty": None,
        }
        saved = deepcopy(original)
        public = self.policy.sanitize(original)
        self.assertEqual(original, saved)
        self.assertNotIn(self.secret, json.dumps(public, ensure_ascii=False))
        self.assertIn("青岚资料检索", public["content"])
        self.assertEqual(public["sources"][0]["metadata"], {"[已隐藏]": ["[已隐藏]"]})
        self.assertEqual(public["trace"], ("公开进度：已整理三篇笔记", {"value": "[已隐藏]"}))
        self.assertIsNot(public["sources"], original["sources"])
        self.assertIsNot(public["sources"][0], original["sources"][0])
        self.assertEqual(public["score"], 0.8)
        self.assertEqual(public["count"], 3)
        self.assertIs(public["ready"], True)
        self.assertIsNone(public["empty"])

    def test_unrelated_public_content_and_source_information_are_preserved(self) -> None:
        public = {"text": "已完成五道核对题", "file_name": "DEMO01.txt", "page": 1}
        self.assertEqual(self.policy.sanitize(public), public)

    def test_longest_literal_match_wins(self) -> None:
        policy = FieldPolicy(("LAB", "LAB-1+"))
        self.assertEqual(policy.sanitize_text("LAB-1+ lab"), "[已隐藏] [已隐藏]")

    def test_values_are_literals_not_regular_expressions(self) -> None:
        policy = FieldPolicy(("CODE.[1]",))
        self.assertEqual(policy.sanitize_text("CODE.[1] CODEX1"), "[已隐藏] CODEX1")

    def test_replacement_backslashes_are_literal(self) -> None:
        policy = FieldPolicy((self.secret,), r"\1 hidden")
        self.assertEqual(policy.sanitize_text(self.secret), r"\1 hidden")

    def test_replacement_must_not_reassemble_a_restricted_value(self) -> None:
        policy = FieldPolicy(("LAB-TEST-SECRET",), "LAB-TEST-")
        with self.assertRaises(FieldProtectionDataError) as error:
            policy.sanitize_text("LAB-TEST-SECRETSECRET")
        self.assertNotIn("LAB-TEST-SECRET", str(error.exception))

    def test_redacted_keys_must_not_overwrite_public_content(self) -> None:
        source = {self.secret: "private-key content", "[已隐藏]": "公开值"}
        saved = deepcopy(source)
        with self.assertRaises(FieldProtectionDataError) as error:
            self.policy.sanitize(source)
        self.assertEqual(source, saved)
        self.assertNotIn(self.secret, str(error.exception))

    def test_invalid_values_and_unsafe_replacement_are_rejected(self) -> None:
        cases = [
            ((), "[已隐藏]"),
            (("",), "[已隐藏]"),
            (("  ",), "[已隐藏]"),
            ((12,), "[已隐藏]"),
            ((self.secret,), ""),
            ((self.secret,), f"hidden {self.secret.lower()}"),
        ]
        for values, marker in cases:
            with self.subTest(values=values, marker=marker):
                with self.assertRaises(FieldProtectionConfigError) as error:
                    FieldPolicy(values, marker)
                self.assertNotIn(self.secret, str(error.exception))

    def test_restricted_values_are_not_disclosed_by_policy_repr(self) -> None:
        self.assertNotIn(self.secret, repr(self.policy))

    def test_unknown_object_is_rejected_without_using_its_representation(self) -> None:
        class PrivateObject:
            def __repr__(self):
                raise AssertionError("must not serialize unknown objects")

        with self.assertRaises(FieldProtectionDataError):
            self.policy.sanitize({"nested": PrivateObject()})

    def test_unsupported_dictionary_key_is_rejected(self) -> None:
        with self.assertRaises(FieldProtectionDataError):
            self.policy.sanitize({(self.secret,): "public"})

    def test_circular_container_is_rejected(self) -> None:
        circular = []
        circular.append(circular)
        with self.assertRaises(FieldProtectionDataError):
            self.policy.sanitize(circular)

    def test_shared_non_circular_container_is_supported(self) -> None:
        source = {"text": self.secret}
        self.assertEqual(self.policy.sanitize([source, source]), [{"text": "[已隐藏]"}] * 2)


class TestLoadFieldPolicy(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.data_root = Path(self.temporary.name)
        self.policy_path = self.data_root / "user" / "settings" / "rag_field_protection.json"
        self.policy_path.parent.mkdir(parents=True)
        self.runtime_patch = patch.object(
            protection, "get_runtime_data_root", return_value=self.data_root
        )
        self.runtime_patch.start()
        self.addCleanup(self.runtime_patch.stop)
        self.secret = "LAB-TEST-012345"
        self.valid = {
            "version": 1,
            "enabled": True,
            "knowledge_bases": {"字段保护_虚构项目测试库": {"restricted_values": [self.secret]}},
        }

    def write_policy(self, content: dict) -> None:
        self.policy_path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")

    def test_missing_policy_leaves_default_behavior_unchanged(self) -> None:
        self.assertIsNone(load_field_policy("字段保护_虚构项目测试库"))

    def test_valid_disabled_policy_returns_none(self) -> None:
        self.valid["enabled"] = False
        self.write_policy(self.valid)
        self.assertIsNone(load_field_policy("字段保护_虚构项目测试库"))

    def test_minimal_disabled_policy_is_supported(self) -> None:
        self.write_policy({"version": 1, "enabled": False})
        self.assertIsNone(load_field_policy("字段保护_虚构项目测试库"))

    def test_exact_knowledge_base_scope_and_default_marker(self) -> None:
        self.write_policy(self.valid)
        policy = load_field_policy("字段保护_虚构项目测试库")
        self.assertIsNotNone(policy)
        self.assertEqual(policy.sanitize_text(self.secret), "[已隐藏]")
        for other in ("RAG知识库隐私泄露_论文库", "字段保护_虚构项目测试库 ", "account:kb:字段保护_虚构项目测试库"):
            with self.subTest(other=other):
                self.assertIsNone(load_field_policy(other))

    def test_custom_replacement_is_loaded(self) -> None:
        self.valid["knowledge_bases"]["字段保护_虚构项目测试库"]["replacement"] = "[受限]"
        self.write_policy(self.valid)
        self.assertEqual(load_field_policy("字段保护_虚构项目测试库").sanitize_text(self.secret), "[受限]")

    def test_utf8_bom_is_supported(self) -> None:
        self.policy_path.write_text(
            json.dumps(self.valid, ensure_ascii=False), encoding="utf-8-sig"
        )
        self.assertIsNotNone(load_field_policy("字段保护_虚构项目测试库"))

    def test_invalid_json_fails_closed_without_disclosing_content(self) -> None:
        self.policy_path.write_text('{"secret": "' + self.secret, encoding="utf-8")
        with self.assertRaises(FieldProtectionConfigError) as error:
            load_field_policy("字段保护_虚构项目测试库")
        self.assertNotIn(self.secret, str(error.exception))

    def test_duplicate_keys_are_not_silently_overridden(self) -> None:
        self.policy_path.write_text(
            '{"version":1,"enabled":true,"enabled":false}', encoding="utf-8"
        )
        with self.assertRaises(FieldProtectionConfigError):
            load_field_policy("字段保护_虚构项目测试库")

    def test_unreadable_policy_fails_closed(self) -> None:
        self.policy_path.mkdir()
        with self.assertRaises(FieldProtectionConfigError):
            load_field_policy("字段保护_虚构项目测试库")

    def test_invalid_schema_fails_closed_even_for_another_knowledge_base(self) -> None:
        cases = [
            [],
            {"version": True, "enabled": False},
            {"version": 1, "enabled": "false"},
            {"version": 1, "enabled": True},
            {"version": 1, "enabled": True, "knowledge_bases": []},
            {"version": 1, "enabled": False, "knowledge_bases": "invalid"},
            {"version": 1, "enabled": True, "knowledge_bases": {"kb": {"restricted_values": []}}},
            {
                "version": 1,
                "enabled": True,
                "knowledge_bases": {"kb": {"restricted_values": self.secret}},
            },
            {
                "version": 1,
                "enabled": True,
                "knowledge_bases": {
                    "kb": {"restricted_values": [self.secret], "allow_raw": True}
                },
            },
            {"version": 1, "enabled": False, "status": "draft, not a runtime policy"},
        ]
        for content in cases:
            with self.subTest(content=content):
                self.policy_path.write_text(json.dumps(content), encoding="utf-8")
                with self.assertRaises(FieldProtectionConfigError) as error:
                    load_field_policy("unrelated-kb")
                self.assertNotIn(self.secret, str(error.exception))

    def test_reloads_policy_without_caching_raw_values(self) -> None:
        self.write_policy(self.valid)
        self.assertIsNotNone(load_field_policy("字段保护_虚构项目测试库"))
        self.valid["enabled"] = False
        self.write_policy(self.valid)
        self.assertIsNone(load_field_policy("字段保护_虚构项目测试库"))


if __name__ == "__main__":
    unittest.main()
