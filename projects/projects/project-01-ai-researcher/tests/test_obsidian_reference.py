import tempfile
import json
import unittest
from pathlib import Path

from research_agent.obsidian_reference import VaultConfig, export_bundle, parse_note, extract_sections, inside


class ObsidianReferenceTests(unittest.TestCase):
    def test_incremental_versions_and_noop_do_not_invalidate_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'notes').mkdir()
            note = root / 'notes/a.md'
            original = '---\ntype: paper\nstatus: reviewed\nai_researcher_ready: true\n---\n## 10 证据\nFact [Paper: p.1]'
            note.write_text(original, encoding='utf-8')
            config = VaultConfig(root, ('notes',), output_dir='out')
            first = export_bundle(config, 'Topic', 'topic')
            old_md = Path(first['reference_path']).read_bytes()
            old_manifest = Path(first['manifest_path']).read_bytes()
            noop = export_bundle(config, 'Topic', 'topic')
            self.assertEqual(noop['scan_status'], 'unchanged')
            self.assertEqual(old_md, Path(first['reference_path']).read_bytes())
            self.assertEqual(old_manifest, Path(first['manifest_path']).read_bytes())
            note.write_text(original.replace('Fact', 'Changed'), encoding='utf-8')
            (root / 'notes/b.md').write_text(original, encoding='utf-8')
            preview = export_bundle(config, 'Topic', 'topic', dry_run=True)
            self.assertEqual(preview['changes']['modified'], ['notes/a.md'])
            self.assertEqual(preview['changes']['added'], ['notes/b.md'])
            self.assertEqual(old_md, Path(first['reference_path']).read_bytes())
            second = export_bundle(config, 'Topic', 'topic')
            self.assertEqual(second['previous_version'], first['version_id'])
            self.assertEqual((Path(first['version_path']) / 'reference.md').read_bytes(), old_md)
            note.write_text(original.replace('true', 'false'), encoding='utf-8')
            third = export_bundle(config, 'Topic', 'topic')
            self.assertEqual(third['changes']['removed'], ['notes/a.md'])
            # An empty selection must leave the last usable bundle intact.
            latest = Path(third['reference_path']).read_bytes()
            (root / 'notes/b.md').unlink()
            with self.assertRaises(ValueError):
                export_bundle(config, 'Topic', 'topic')
            self.assertEqual(latest, Path(third['reference_path']).read_bytes())
            Path(third['reference_path']).write_text('tampered', encoding='utf-8')
            (root / 'notes/b.md').write_text(original, encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '哈希不一致'):
                export_bundle(config, 'Topic', 'topic')

    def test_legacy_bundle_is_archived_before_upgrade(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'notes').mkdir()
            (root / 'notes/a.md').write_text('---\ntype: theme\nstatus: published\nai_researcher_ready: true\n---\nNotes', encoding='utf-8')
            config = VaultConfig(root, ('notes',), output_dir='out')
            first = export_bundle(config, 'Topic', 'topic')
            meta_path = Path(first['manifest_path'])
            legacy = json.loads(meta_path.read_text(encoding='utf-8'))
            legacy['schema_version'] = 1
            del legacy['version_id']
            meta_path.write_text(json.dumps(legacy), encoding='utf-8')
            updated = export_bundle(config, 'Topic', 'topic')
            self.assertTrue(updated['previous_version'].startswith('legacy_'))
            backup = Path(updated['version_path']).parent / updated['previous_version'] / 'manifest.json'
            self.assertEqual(json.loads(backup.read_text(encoding='utf-8')), legacy)

    def test_frontmatter_and_sections(self):
        meta, body = parse_note('---\ntype: paper\nai_researcher_ready: true\n---\n## 02 总结\n事实\n## 10 证据\n[Paper: PDF p.2]\n## 15 其他\n不提取')
        self.assertIs(meta['ai_researcher_ready'], True)
        content = extract_sections(body, 'paper')
        self.assertIn('[Paper: PDF p.2]', content)
        self.assertNotIn('不提取', content)

    def test_selection_and_export(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'notes'
            source.mkdir()
            for name, status, ready in [('valid', 'reviewed', 'true'), ('reading', 'reading', 'true'), ('unready', 'reviewed', 'false'), ('quoted', 'reviewed', '"true"')]:
                (source / f'{name}.md').write_text(f'---\ntype: paper\nstatus: {status}\nai_researcher_ready: {ready}\ntitle: 测试\n---\n## 10 证据\n[Paper: PDF p.2]', encoding='utf-8')
            config = VaultConfig(root, ('notes',), output_dir='out')
            result = export_bundle(config, '测试', 'test', dry_run=True)
            self.assertEqual(result['selected_count'], 1)
            self.assertEqual(len(result['excluded']), 3)
            self.assertFalse((root / 'out').exists())
            written = export_bundle(config, '测试', 'test')
            self.assertEqual(result['bundle_sha256'], written['bundle_sha256'])
            self.assertIn('[Paper: PDF p.2]', Path(written['reference_path']).read_text(encoding='utf-8'))
            with self.assertRaises(ValueError):
                inside(root, '../outside')
            with self.assertRaises(ValueError):
                export_bundle(config, '测试', '../bad')

    def test_malformed_empty_and_published(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'notes'
            source.mkdir()
            config = VaultConfig(root, ('notes',), output_dir='out')
            (source / 'bad.md').write_text('---\ntype: [\n---\n正文', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '未生成空证据包'):
                export_bundle(config, '测试', 'test')
            (source / 'theme.md').write_text('---\ntype: theme\nstatus: published\nai_researcher_ready: true\n---\n主题综述', encoding='utf-8-sig')
            result = export_bundle(config, '测试', 'test')
            self.assertEqual(result['selected_count'], 1)
            self.assertTrue(result['excluded'][0]['reason'].startswith('parse_error'))
            self.assertEqual(result['selected'][0]['content'], '主题综述')


if __name__ == '__main__':
    unittest.main()
