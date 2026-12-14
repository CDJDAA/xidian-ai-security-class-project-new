"""Validated cache and frozen-run provenance safeguards."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import torch
from transfer_budget_lab import run, runtime as full

class CacheIntegrityTests(unittest.TestCase):
    def setUp(self):
        config = json.loads((Path(__file__).parent / "fixtures/base_config.json").read_text(encoding="utf-8"))
        self.method = run.build_methods(config)[0]
        self.job = full.build_jobs([self.method])[0]
        self.images = torch.full((2, 3, 2, 2), 0.5)
        self.labels = torch.tensor([1, 2])
        self.ids = [100, 200]
        self.payload = {"adversarial": self.images.clone(), "labels": self.labels, "ids": self.ids,
                        "source_predictions": self.labels.clone(), "linf": torch.zeros(2)}
        self.generation = {"gradient_evaluations_per_image": self.method["gradient_budget"], "sample_view_gradient_evaluations": len(self.ids)*self.method["gradient_budget"]}

    def test_completed_cache_roundtrip_and_corruption_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out / "cache").mkdir()
            full.save_cached_job(out, self.job, self.method, self.payload, self.generation)
            loaded, generation = full.load_cached_job(out, self.job, self.method, self.images, self.labels, self.ids)
            torch.testing.assert_close(loaded["adversarial"], self.images)
            self.assertEqual(generation, self.generation)
            tensor_path, _, _ = full.cache_paths(out, self.job)
            with tensor_path.open("ab") as stream:
                stream.write(b"tampered")
            with self.assertRaisesRegex(ValueError, "checksum"):
                full.load_cached_job(out, self.job, self.method, self.images, self.labels, self.ids)

    def test_incomplete_cache_is_not_trusted_and_changed_job_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out / "cache").mkdir()
            tensor_path, _, _ = full.cache_paths(out, self.job)
            torch.save(self.payload, tensor_path)
            self.assertIsNone(full.load_cached_job(out, self.job, self.method, self.images, self.labels, self.ids))
            full.save_cached_job(out, self.job, self.method, self.payload, self.generation)
            with self.assertRaisesRegex(ValueError, "specification"):
                full.load_cached_job(out, self.job, {**self.method, "alpha": 0.01}, self.images, self.labels, self.ids)

    def test_cache_with_wrong_ids_or_excessive_perturbation_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "labels or IDs"):
            full.validate_payload({**self.payload, "ids": [100, 201]}, self.images, self.labels, self.ids, self.method)
        with self.assertRaisesRegex(ValueError, "epsilon"):
            full.validate_payload({**self.payload, "adversarial": self.images + 0.1}, self.images, self.labels, self.ids, self.method)

    def test_resume_requires_frozen_config_selection_code_and_asset_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "code.py").write_text("original", encoding="utf-8")
            out = root / "run"
            assets = {key: {} for key in ("model_repository", "model_commit", "sources", "models", "dataset")}
            kwargs = {"source_root": root, "source_files": ("code.py",), "env": {}}
            original = full.prepare_run(out, {"a": 1}, {"ids": [1]}, assets, **kwargs)
            resumed = full.prepare_run(out, {"a": 1}, {"ids": [1]}, assets, resume=True, **kwargs)
            self.assertEqual(original["frozen_at"], resumed["frozen_at"])
            with self.assertRaisesRegex(ValueError, "config or selection"):
                full.prepare_run(out, {"a": 2}, {"ids": [1]}, assets, resume=True, **kwargs)
            with self.assertRaisesRegex(ValueError, "assets differ"):
                full.prepare_run(out, {"a": 1}, {"ids": [1]}, {**assets, "models": {"changed": True}}, resume=True, **kwargs)
            (root / "code.py").write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "code differs"):
                full.prepare_run(out, {"a": 1}, {"ids": [1]}, assets, resume=True, **kwargs)

    def test_parent_git_repository_head_is_not_recorded(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'standalone'
            root.mkdir()
            (root/'code.py').write_text('standalone code',encoding='utf-8')
            assets={key:{} for key in ('model_repository','model_commit','sources','models','dataset')}
            with patch.object(full.subprocess,'check_output',return_value=str(root.parent)) as command:
                provenance=full.prepare_run(root/'run',{}, {},assets,
                                            source_root=root,source_files=('code.py',),env={})
            self.assertIsNone(provenance['git_head'])
            self.assertEqual(command.call_count,1)
            self.assertEqual(command.call_args.args[0],['git','rev-parse','--show-toplevel'])

    def test_own_git_repository_head_can_be_recorded(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'code.py').write_text('standalone code',encoding='utf-8')
            assets={key:{} for key in ('model_repository','model_commit','sources','models','dataset')}
            with patch.object(full.subprocess,'check_output',side_effect=[str(root),'a'*40]) as command:
                provenance=full.prepare_run(root/'run',{}, {},assets,
                                            source_root=root,source_files=('code.py',),env={})
            self.assertEqual(provenance['git_head'],'a'*40)
            self.assertEqual(command.call_count,2)

