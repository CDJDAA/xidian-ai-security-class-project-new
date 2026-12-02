import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from export_learning_notes import export_notes


class ExportLearningNotesTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.first = self.note("a/文献.md", "成员推断", "https://arxiv.org/abs/2405.20446v3")
        self.second = self.note("b/文献.md", "知识库提取", "https://arxiv.org/abs/2601.15678v2")

    def note(self, filename, title, source):
        path = self.root / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f'---\ntype: "literature"\n---\n# {title}\n\n'
            f"## 自动摘要\n\n{title}的摘要片段。\n\n"
            "## 关键词\n\n#RAG\n\n"
            f"## 原始链接\n\n- {source}\n\n"
            "## 采集信息\n\n- 采集文件：本机目录.jsonl\n",
            encoding="utf-8",
        )
        return path

    def test_markdown_export_remains_compatible_and_deduplicates(self):
        output = self.root / "combined.md"
        self.assertEqual(export_notes([self.first, self.second, self.first], output), 2)
        text = output.read_text(encoding="utf-8")
        self.assertEqual(text.count("## 成员推断\n"), 1)
        self.assertIn("https://arxiv.org/abs/2601.15678v2", text)
        self.assertNotIn("本机目录", text)

    def test_zip_has_separate_utf8_notes_and_working_index(self):
        output = self.root / "知识库.ZIP"
        # Two identically named input files must remain separate inside the ZIP.
        self.assertEqual(export_notes([self.first, self.second, self.first], output), 2)
        with ZipFile(output) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.namelist(), ["corpus/001.md", "corpus/002.md", "README.md"])
            index = archive.read("README.md").decode("utf-8")
            for number, title in [(1, "成员推断"), (2, "知识库提取")]:
                name = f"corpus/{number:03d}.md"
                self.assertIn(f"]({name})", index)
                note = archive.read(name).decode("utf-8")
                self.assertTrue(note.startswith(f"# {title}\n"))
                self.assertIn("https://arxiv.org/abs/", note)
                self.assertNotIn("本机目录", note)

    def test_existing_files_are_preserved_in_both_formats(self):
        for suffix in [".md", ".zip"]:
            with self.subTest(suffix=suffix):
                output = self.root / ("existing" + suffix)
                output.write_bytes(b"previous export")
                with self.assertRaises(FileExistsError):
                    export_notes([self.first], output)
                self.assertEqual(output.read_bytes(), b"previous export")

    def test_invalid_note_does_not_leave_a_partial_export(self):
        self.second.write_text("# An ordinary note", encoding="utf-8")
        for suffix in [".md", ".zip"]:
            with self.subTest(suffix=suffix):
                output = self.root / ("invalid" + suffix)
                with self.assertRaises(ValueError):
                    export_notes([self.first, self.second], output)
                self.assertFalse(output.exists())

    def test_bom_and_windows_newlines_are_supported(self):
        text = self.first.read_text(encoding="utf-8").replace("\n", "\r\n")
        self.first.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
        self.assertEqual(export_notes([self.first], self.root / "windows.zip"), 1)

    def test_bad_link_and_empty_selection_are_rejected(self):
        bad = self.note("bad.md", "Missing source", "file:///private/document")
        with self.assertRaises(ValueError):
            export_notes([bad], self.root / "bad.zip")
        with self.assertRaises(ValueError):
            export_notes([], self.root / "empty.zip")

    def test_command_line_produces_a_bundle(self):
        script = Path(__file__).resolve().parents[1] / "export_learning_notes.py"
        output = self.root / "cli.zip"
        result = subprocess.run(
            [sys.executable, "-B", str(script), str(self.first), str(self.second), "--output", str(output)],
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        with ZipFile(output) as archive:
            self.assertEqual(len(archive.namelist()), 3)


if __name__ == "__main__":
    unittest.main()
