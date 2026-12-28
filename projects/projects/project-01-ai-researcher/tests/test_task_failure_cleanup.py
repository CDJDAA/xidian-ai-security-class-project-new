"""A failed legacy task must not block the next literature-only task."""
import ast
from pathlib import Path
from types import ModuleType, SimpleNamespace
import sys
import unittest
from unittest.mock import patch


class FailureCleanupTests(unittest.TestCase):
    def test_failed_reference_task_allows_obsidian_retry(self):
        path = Path(__file__).resolve().parents[1] / "main_ai_researcher.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main_ai_researcher")
        state = SimpleNamespace(INIT_FLAG=False)
        constant = ModuleType("research_agent.constant")
        constant.COMPLETION_MODEL = "test-model"
        research = ModuleType("research_agent")
        def fail(*args):
            raise RuntimeError("Failed to start container")
        research.run_infer_idea = SimpleNamespace(main=fail)
        research.run_infer_plan = SimpleNamespace(main=fail)
        literature = ModuleType("research_agent.obsidian_ideation")
        literature.run_obsidian_ideation = lambda *args: "literature report"
        ns = {"__file__": str(path), "load_dotenv": lambda: None,
              "os": SimpleNamespace(getenv=lambda key: "1", path=SimpleNamespace(realpath=lambda x:x, dirname=lambda x:"test", join=lambda *x:"test"), chdir=lambda x:None),
              "global_state": state, "get_args_research": lambda:SimpleNamespace()}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec"), ns)
        with patch.dict(sys.modules, {"research_agent": research, "research_agent.constant": constant, "research_agent.obsidian_ideation": literature}):
            with self.assertRaisesRegex(RuntimeError, "Failed to start container"):
                ns["main_ai_researcher"]("prompt", "evidence", "Reference-Based Ideation")
            self.assertFalse(state.INIT_FLAG)
            self.assertEqual(ns["main_ai_researcher"]("prompt", "evidence", "Obsidian Evidence-Grounded Ideation"), "literature report")
            self.assertFalse(state.INIT_FLAG)

if __name__ == "__main__":
    unittest.main()
