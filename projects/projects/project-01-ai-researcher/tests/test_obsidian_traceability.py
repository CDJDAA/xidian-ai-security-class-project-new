import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from research_agent.obsidian_traceability import process_mapping, split_mapping_row
from research_agent.obsidian_ideation import save_ideation_report, audit_writing_output
from research_agent.obsidian_incremental import find_reusable_result


class TraceabilityTests(unittest.TestCase):
    sources = [{'path': 'notes/a.md'}, {'path': 'notes/b.md'}]
    evidence = 'Source note: notes/a.md\nSource note SHA-256: aaa\n[Paper: A]\nSource note: notes/b.md\nSource note SHA-256: bbb\n[Paper: B]\n'

    def row(self, source='S1 typo.md', locator='[Paper: A]'):
        return f'| C1 | claim | {source} | {locator} | type | boundary | section | missing |\n'

    def test_paths_filled_without_changing_body_or_claim(self):
        body = '## Conclusion\nOriginal text.\n'
        answer = body + self.row()
        processed, changes, issues = process_mapping(answer, self.evidence, self.sources)
        self.assertTrue(processed.startswith(body))
        self.assertIn('S1 `notes/a.md`', processed)
        self.assertEqual(len(changes), 1)
        self.assertEqual(issues, [])
        self.assertEqual(process_mapping(processed, self.evidence, self.sources)[1], [])

    def test_locator_from_other_source_and_combined_locator_rejected(self):
        for locator in ('[Paper: B]', '[Paper: A; B]'):
            result, _, issues = process_mapping(self.row(locator=locator), self.evidence, self.sources)
            self.assertTrue(issues)
            self.assertIn(locator, result)

    def test_ambiguous_multi_source_requires_confirmation(self):
        _, _, issues = process_mapping(self.row('S1 S2', '[Paper: B]'), self.evidence, self.sources)
        self.assertTrue(any('多来源' in x for x in issues))

    def test_unknown_or_malformed_rows_not_silently_fixed(self):
        for row in (self.row('S9 wrong.md'), '| C1 | short | S1 | [Paper: A] |'):
            result, changes, issues = process_mapping(row, self.evidence, self.sources)
            self.assertEqual(result, row)
            self.assertEqual(changes, [])
            self.assertTrue(issues)


    def test_escaped_wiki_link_pipe_keeps_eight_columns_and_locator(self):
        locator = r'[Paper: A]<br>[[notes/a#section\|label]]'
        row = self.row(locator=locator)
        result, changes, issues = process_mapping(row, self.evidence, self.sources)
        self.assertEqual(len(split_mapping_row(row)), 10)
        self.assertEqual(split_mapping_row(result)[4], split_mapping_row(row)[4])
        self.assertEqual(len(changes), 1)
        self.assertEqual(issues, [])
        self.assertFalse(any('定位列' in w for w in audit_writing_output(result, self.evidence, self.sources)))

    def test_pipe_escape_parity(self):
        self.assertEqual(len(split_mapping_row(r'| a\|b |')), 3)
        self.assertEqual(len(split_mapping_row(r'| a\\|b |')), 4)

    def test_explicit_suggestion_needs_no_source_but_paper_claim_does(self):
        row = '| C8 | suggestion | 不适用（本次建议） | 不适用（本次建议） | 本次建议 | boundary | section | missing |\n'
        result, changes, issues = process_mapping(row, self.evidence, self.sources)
        self.assertEqual((result, changes, issues), (row, [], []))
        self.assertFalse(any('C8' in w for w in audit_writing_output(row, self.evidence, self.sources)))
        for bad in (row.replace('| 本次建议 |', '| 原论文结果 |'), row.replace('| 不适用（本次建议） |', '| [Paper: A] |', 1)):
            self.assertTrue(process_mapping(bad, self.evidence, self.sources)[2])
            self.assertTrue(any('C8' in w for w in audit_writing_output(bad, self.evidence, self.sources)))

    def test_warning_status_raw_preservation_and_reuse(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict('os.environ', {'OBSIDIAN_VAULT_PATH': directory, 'OBSIDIAN_RESULT_OUTPUT_DIR':'results'}):
                report = save_ideation_report('report', 'q', raw_answer='raw', audit_warnings=['check'], generation_key='key')
            meta = json.loads((report.parent / 'manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(meta['status'], 'needs_attention')
            self.assertEqual(meta['author_status'], 'pending_human_review')
            self.assertEqual((report.parent / 'model_answer_raw.md').read_text(encoding='utf-8'), 'raw')
            self.assertEqual(find_reusable_result(Path(directory) / 'results', 'key'), report)
