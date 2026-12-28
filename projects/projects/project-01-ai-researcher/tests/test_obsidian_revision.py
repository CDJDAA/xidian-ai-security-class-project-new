import copy
import json
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

from revise_obsidian import apply_revision, finish, main, parse_response, prepare, sha, reusable_revision


class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.draft = "# 文献综合\n\n绝对有效。\n\n来源 S1 [Paper: p. 2]。\n"
        self.issues = [{"id": "R1-M1", "claim_quote": "绝对有效。", "claim_pointer": "正文",
                        "concern": "证据不支持绝对化", "resolution_test": "弱化并保留待核验"}]
        self.response = {
            "edits": [{"id": "E1", "issue_ids": ["R1-M1"], "old": "绝对有效。", "new": "适用范围待核验。"}],
            "decisions": [{"issue_id": "R1-M1", "status": "pending_verification",
                           "reason": "先收窄措辞", "remaining": "需核对原文适用条件"}]}

    def make_review(self, root):
        original = root / "draft.md"
        original.write_text(self.draft, encoding="utf-8")
        packet = f"<MANUSCRIPT>\n{self.draft}\n</MANUSCRIPT>\n<SOURCE_EXCERPTS>evidence</SOURCE_EXCERPTS>"
        (root / "input.md").write_text(packet, encoding="utf-8")
        (root / "review.json").write_text(json.dumps({"major_concerns": self.issues, "minor_comments": []}), encoding="utf-8")
        manifest = {"status": "completed", "packet_sha256": sha(packet.encode()),
                    "manuscript": {"path": str(original), "sha256": sha(original.read_bytes())}}
        (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return original

    def test_prepare_checks_version_and_completed_review(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = self.make_review(root)
            draft, issues, prompt, _ = prepare(root)
            self.assertEqual(draft, self.draft)
            self.assertEqual(len(issues), 1)
            self.assertIn("evidence", prompt)
            original.write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "changed"):
                prepare(root)

    def test_tampered_packet_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_review(root)
            (root / "input.md").write_text("changed evidence", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                prepare(root)

    def test_legacy_windows_nested_crlf_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_review(root)
            draft = (root / "draft.md").read_bytes().decode("utf-8")
            packet = f"<MANUSCRIPT>\n{draft}\n</MANUSCRIPT>\n<SOURCE_EXCERPTS>source</SOURCE_EXCERPTS>"
            (root / "input.md").write_bytes(packet.replace("\n", "\r\n").encode())
            manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
            manifest["packet_sha256"] = sha(packet.encode())
            (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual(prepare(root)[0], self.draft)

    def test_local_edit_preserves_unrelated_content(self):
        revised = apply_revision(self.draft, self.issues, self.response)
        self.assertEqual(revised, self.draft.replace("绝对有效。", "适用范围待核验。"))

    def test_every_issue_needs_one_decision(self):
        bad = copy.deepcopy(self.response)
        bad["decisions"] = []
        with self.assertRaisesRegex(ValueError, "Every review"):
            apply_revision(self.draft, self.issues, bad)
        bad["decisions"] = self.response["decisions"] * 2
        with self.assertRaisesRegex(ValueError, "duplicate"):
            apply_revision(self.draft, self.issues, bad)

    def test_unknown_or_ambiguous_passage_rejected(self):
        bad = copy.deepcopy(self.response)
        bad["edits"][0]["old"] = "不存在"
        with self.assertRaises(ValueError):
            apply_revision(self.draft, self.issues, bad)
        with self.assertRaises(ValueError):
            apply_revision(self.draft + "绝对有效。", self.issues, self.response)

    def test_overlap_rejected(self):
        bad = copy.deepcopy(self.response)
        bad["edits"].append({"id": "E2", "issue_ids": ["R1-M1"], "old": "绝对", "new": "有限"})
        with self.assertRaisesRegex(ValueError, "overlap"):
            apply_revision(self.draft, self.issues, bad)

    def test_new_number_locator_or_id_rejected(self):
        for new in ("有效率99%", "有限作用[Paper: p. 3]", "有限作用 S2"):
            bad = copy.deepcopy(self.response)
            bad["edits"][0]["new"] = new
            with self.assertRaises(ValueError):
                apply_revision(self.draft, self.issues, bad)

    def test_removing_source_or_changing_table_columns_rejected(self):
        for old, new in (("来源 S1 [Paper: p. 2]。", "来源待核验。"),
                         ("| 结论 | 来源 |", "| 结论 |")):
            bad = copy.deepcopy(self.response)
            bad["edits"][0].update(old=old, new=new)
            with self.assertRaises(ValueError):
                apply_revision(self.draft + "\n| 结论 | 来源 |", self.issues, bad)

    def test_revised_requires_edit_and_pending_requires_remaining_work(self):
        bad = copy.deepcopy(self.response)
        bad["edits"] = []
        bad["decisions"][0]["status"] = "revised"
        with self.assertRaises(ValueError):
            apply_revision(self.draft, self.issues, bad)
        bad = copy.deepcopy(self.response)
        bad["decisions"][0]["remaining"] = "无"
        with self.assertRaises(ValueError):
            apply_revision(self.draft, self.issues, bad)


    def test_partial_review_is_explicit_and_unresolved_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_review(root)
            manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
            manifest["status"] = "needs_attention"
            (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            unresolved = [{"issue": {"id": "U1", "claim_quote": "not in draft"}, "reason": "quote_not_found"}]
            (root / "unresolved_issues.json").write_text(json.dumps(unresolved), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "allow-partial-review"):
                prepare(root)
            draft, issues, prompt, metadata = prepare(root, True)
            self.assertEqual([i["id"] for i in issues], ["R1-M1"])
            self.assertIn("U1", prompt)
            metadata["model"] = "test/mock"
            run = root / "output" / "revision_test"
            run.mkdir(parents=True)
            (run / "input.md").write_text(prompt, encoding="utf-8")
            (run / "instructions.txt").write_text("instructions", encoding="utf-8")
            response = copy.deepcopy(self.response)
            response["decisions"].append({"issue_id": "U1", "status": "not_adopted", "reason": "unlocated", "remaining": "none"})
            finish(run, draft, issues, response, metadata)
            saved = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["status"], "needs_attention")
            self.assertEqual(saved["execution_status"], "completed")
            self.assertEqual(saved["unresolved_review_count"], 1)
            self.assertEqual(saved["ignored_unlocated_decisions"][0]["issue_id"], "U1")
            self.assertEqual(json.loads((run / "unresolved_review_issues.json").read_text(encoding="utf-8")), unresolved)
            self.assertEqual(reusable_revision(run.parent, metadata), run)
            (run / "revised.md").write_text("tampered", encoding="utf-8")
            self.assertIsNone(reusable_revision(run.parent, metadata))

    def test_complete_json_only(self):
        nested = json.dumps(self.response)
        self.assertEqual(parse_response(nested), self.response)
        self.assertEqual(parse_response(f"```json\n{nested}\n```"), self.response)
        with self.assertRaises(ValueError):
            parse_response(nested[:-2])

    def test_outputs_saved_and_original_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = self.make_review(root)
            draft, issues, _, metadata = prepare(root)
            output = root / "revision"
            output.mkdir()
            finish(output, draft, issues, self.response, metadata)
            self.assertEqual(original.read_text(encoding="utf-8"), self.draft)
            self.assertIn("R1-M1", (output / "revision_log.md").read_text(encoding="utf-8"))
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["status"], "completed")
            self.assertEqual(manifest["pending_issue_ids"], ["R1-M1"])

    def test_cli_execute_with_mock_model_and_resume_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_review(root)
            output = root / "out"
            raw = json.dumps(self.response, ensure_ascii=False)
            answer = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=raw), finish_reason="stop")])
            calls = []
            def complete(**kwargs):
                calls.append(kwargs)
                return answer
            args = ["revise_obsidian.py", "--review-dir", str(root), "--output-dir", str(output), "--execute", "--model", "test/mock"]
            with patch("sys.argv", args), patch.dict("sys.modules", {"litellm": SimpleNamespace(completion=complete)}):
                main()
            self.assertEqual(len(calls), 1)
            run = next(output.iterdir())
            self.assertEqual(json.loads((run / "manifest.json").read_text(encoding="utf-8"))["status"], "completed")
            with patch("sys.argv", ["revise_obsidian.py", "--review-dir", str(root), "--resume-dir", str(run)]):
                with self.assertRaisesRegex(ValueError, "already completed"):
                    main()


if __name__ == "__main__":
    unittest.main()
