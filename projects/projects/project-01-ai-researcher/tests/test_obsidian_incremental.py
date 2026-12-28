import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from research_agent.obsidian_incremental import generation_signature, find_reusable_result
from research_agent.obsidian_ideation import (save_ideation_report, prepare_writing_inputs,
                                             writing_signature, run_obsidian_ideation)


class IncrementalTests(unittest.TestCase):
    def test_signature_covers_all_model_inputs(self):
        base = ['prompt', 'model', 'system', 'provider']
        signature = generation_signature(*base)
        for index in range(4):
            changed = base.copy()
            changed[index] += ' changed'
            self.assertNotEqual(signature, generation_signature(*changed))

    def test_only_intact_completed_outputs_can_be_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict('os.environ', {'OBSIDIAN_VAULT_PATH': directory, 'OBSIDIAN_RESULT_OUTPUT_DIR': 'results'}):
                report = save_ideation_report('report', 'q', generation_key='key', selected_evidence='evidence')
            root = Path(directory) / 'results'
            self.assertEqual(find_reusable_result(root, 'key'), report)
            self.assertIsNone(find_reusable_result(root, 'changed'))
            meta_path = report.parent / 'manifest.json'
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
            meta['status'] = 'running'
            meta_path.write_text(json.dumps(meta), encoding='utf-8')
            self.assertIsNone(find_reusable_result(root, 'key'))
            meta['status'] = 'completed'
            meta_path.write_text(json.dumps(meta), encoding='utf-8')
            (report.parent / 'selected_evidence.md').write_text('tampered', encoding='utf-8')
            self.assertIsNone(find_reusable_result(root, 'key'))

    def test_web_entry_reuses_without_importing_or_calling_model(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory) / 'bundle.md'
            bundle.write_text('## 来源 1：MADBench\n```yaml\ntitle: MADBench\nsource_note: notes/a.md\nnote_sha256: abc\n```\n### 提取内容\nMADBench finding [Paper: p.1]\n### 原文证据定位索引\n[Paper: p.1]', encoding='utf-8')
            env = {'OBSIDIAN_STRUCTURED_WRITING': 'false', 'OBSIDIAN_VAULT_PATH': directory, 'OBSIDIAN_REFERENCE_FILE': str(bundle),
                   'OBSIDIAN_RESULT_OUTPUT_DIR': 'results', 'OBSIDIAN_REUSE_RESULTS': 'true'}
            constant = types.ModuleType('research_agent.constant')
            constant.COMPLETION_MODEL = 'test-model'
            with patch.dict('os.environ', env), patch.dict('sys.modules', {'research_agent.constant': constant}), patch('research_agent.obsidian_ideation.load_dotenv'):
                inputs = prepare_writing_inputs('MADBench')
                key = writing_signature(inputs, 'test-model')
                report = save_ideation_report('cached report', 'MADBench', generation_key=key, selected_evidence=inputs['selected_text'])
                result = run_obsidian_ideation('MADBench')
                self.assertIn('未调用模型', result)
                self.assertIn(str(report), result)
                self.assertEqual(len(list((Path(directory) / 'results').iterdir())), 1)
                different = prepare_writing_inputs('MADBench', 'additional evidence')
                self.assertNotEqual(key, writing_signature(different, 'test-model'))


if __name__ == '__main__':
    unittest.main()
