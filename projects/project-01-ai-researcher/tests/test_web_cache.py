import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch
from research_agent.inno.util import single_select_menu
from research_agent.inno.workflow.flowcache import ToolModule


class WebCacheTests(unittest.TestCase):
    def test_cached_tool_recomputes_without_terminal(self):
        with TemporaryDirectory() as folder:
            def load_instance():
                return {"fresh": True}
            module = ToolModule(load_instance, folder)
            path = Path(folder) / "tools/load_instance.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"result": {"stale": True}}))
            with patch("research_agent.inno.util.sys.stdin.isatty", return_value=False), \
                 patch("research_agent.inno.util.inquirer.prompt",
                       side_effect=AssertionError("Web run tried to read terminal")):
                self.assertEqual(module({}), {"fresh": True})

    def test_web_thread_never_prompts_even_when_server_has_terminal(self):
        results = []
        with patch("research_agent.inno.util.sys.stdin.isatty", return_value=True), \
             patch("research_agent.inno.util.sys.stdout.isatty", return_value=True), \
             patch("research_agent.inno.util.inquirer.prompt",
                   side_effect=AssertionError("Worker tried to read terminal")):
            thread = threading.Thread(target=lambda: results.append(
                single_select_menu(["Yes", "Resume", "No"])))
            thread.start()
            thread.join()
        self.assertEqual(results, ["No"])

    def test_cli_still_uses_menu(self):
        with patch("research_agent.inno.util.sys.stdin.isatty", return_value=True), \
             patch("research_agent.inno.util.sys.stdout.isatty", return_value=True), \
             patch("research_agent.inno.util.inquirer.prompt",
                   return_value={"choice": "Resume"}) as prompt:
            self.assertEqual(single_select_menu(["Yes", "Resume", "No"]), "Resume")
            prompt.assert_called_once()


if __name__ == "__main__":
    unittest.main()
