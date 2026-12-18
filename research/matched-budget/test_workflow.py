"""Offline regression checks using temporary copies of the supplied inputs."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from run import DATA, DEFAULT_LAB, PROJECTS

for index in (1, 2):
    sys.path.insert(0, str(next(PROJECTS.glob(f"project-{index:02d}-*"))))

from ai_scientist.confirmation import pooled
from ai_scientist.paired_results import paired_results
from paper_agent.audit import verify_text
from paper_agent.inventory import inventory


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paper = DATA / "ourpapers"
        cls.lab = DEFAULT_LAB / "examples/completed_run"
        cls.stats = {"exploration": paired_results(cls.lab), "confirmation": pooled(cls.paper)}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)

    def test_reported_values(self):
        for g, delta in [("20", -2.94), ("80", 6.55)]:
            row = self.stats["exploration"][g]
            self.assertEqual(row["asr_denominator"], 952)
            self.assertEqual(round(row["difference_pp"], 2), delta)
        self.assertEqual(self.stats["confirmation"]["D=G80-G20"], [4.05, 3.37, 4.74])
        for name in ("main.tex", "main_zh.tex"):
            verify_text(self.paper / name, self.stats)

    def test_repeated_image(self):
        shutil.copy(self.lab / "config.frozen.json", self.work)
        with (self.lab / "predictions.csv").open() as stream:
            header, first = next(stream), next(stream)
        (self.work / "predictions.csv").write_text(header + first + first)
        with self.assertRaisesRegex(ValueError, "Repeated prediction"):
            paired_results(self.work)

    def test_bad_interval(self):
        path = Path("tables/table7_exp9_exp10.tex")
        (self.work / "tables").mkdir()
        text = (self.paper / path).read_text().replace("+3.37, +4.74", "+4.80, +4.74")
        (self.work / path).write_text(text)
        with self.assertRaisesRegex(ValueError, "interval"):
            pooled(self.work)

    def test_direction(self):
        path = self.work / "main_zh.tex"
        path.write_text((self.paper / path.name).read_text().replace("反超", "落后"))
        with self.assertRaisesRegex(ValueError, "G=80"):
            verify_text(path, self.stats)

    def test_missing_figure(self):
        import bibtexparser
        refs = bibtexparser.loads((self.paper / "references.bib").read_text()).entries_dict
        paper = self.work / "paper"
        shutil.copytree(self.paper, paper)
        assets = inventory(paper, refs)
        (paper / assets["figures"][0]).unlink()
        with self.assertRaises(FileNotFoundError):
            inventory(paper, refs)


if __name__ == "__main__":
    unittest.main()
