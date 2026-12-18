"""Runtime, frozen provenance, input selection and validated attack caches.

Runtime helpers are contained in this package; source attacks finish before
target-effect evaluation.
"""
from __future__ import annotations
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import time
from zoneinfo import ZoneInfo
import numpy as np
import torch
import torchvision
from transfer_budget_lab.attacks import AttackConfig, run_attack

ROOT=Path(__file__).resolve().parents[1]
SOURCE_FILES=('transfer_budget_lab/run.py', 'transfer_budget_lab/runtime.py', 'transfer_budget_lab/assets.py', 'transfer_budget_lab/attacks.py', 'transfer_budget_lab/metrics.py')


def timestamp():
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")



def dump_json(path, value):
    Path(path).write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )



def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()



def write_csv(path, rows):
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)



def load_tensors(dataset, ids):
    pairs = [dataset[index] for index in ids]
    return torch.stack([p[0] for p in pairs]), torch.tensor([p[1] for p in pairs], dtype=torch.long)



def setup_runtime():
    if not torch.cuda.is_available():
        raise RuntimeError("Attack generation requires CUDA; use --plan or analysis without a GPU")
    torch.set_num_threads(4)
    torch.manual_seed(42)
    np.random.seed(42)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    # CUDA grid_sample backward has no deterministic implementation. Record the
    # limitation rather than claiming bitwise repeatability from sampling seeds.
    return torch.device("cuda")



@torch.inference_mode()
def predict(model, inputs, batch_size, device):
    predictions = []
    for start in range(0, len(inputs), batch_size):
        logits = model(inputs[start:start + batch_size].to(device))
        if not torch.isfinite(logits).all():
            raise RuntimeError("Nonfinite classifier logits")
        predictions.append(logits.argmax(1).cpu())
    return torch.cat(predictions).numpy()



@torch.inference_mode()
def full_clean_accuracy(model, dataset, batch_size, device):
    loader = torch.utils.data.DataLoader(dataset, batch_size=batch_size, shuffle=False, num_workers=0)
    correct = 0
    count = 0
    start = time.perf_counter()
    for images, labels in loader:
        logits = model(images.to(device))
        if not torch.isfinite(logits).all():
            raise RuntimeError("Nonfinite clean logits")
        correct += (logits.argmax(1).cpu() == labels).sum().item()
        count += len(labels)
    torch.cuda.synchronize()
    return {"correct": correct, "count": count, "accuracy": correct / count,
            "seconds": time.perf_counter() - start}



def run_batched(model, images, labels, cfg, config, device, progress_label):
    adversarial = []
    counts = {"sample_view_gradient_evaluations": 0, "backward_calls": 0}
    batch_seeds = []
    torch.cuda.reset_peak_memory_stats()
    torch.cuda.synchronize()
    start_time = time.perf_counter()
    batch_size = config["batch_size"]
    for batch_number, start in enumerate(range(0, len(images), batch_size)):
        seed = config["attack_seed"] + batch_number
        adv, stats = run_attack(
            model, images[start:start + batch_size].to(device),
            labels[start:start + batch_size].to(device), cfg, seed,
        )
        torch.cuda.synchronize()
        adversarial.append(adv.cpu())
        for key in counts:
            counts[key] += int(stats[key])
        if int(stats["gradient_evaluations_per_image"]) != cfg.steps * cfg.views:
            raise RuntimeError("Actual gradient budget differs from declared budget")
        batch_seeds.append(seed)
        print(f"{progress_label}: {min(start+batch_size, len(images))}/{len(images)} images", flush=True)
    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start_time
    joined = torch.cat(adversarial)
    linf = (joined - images).abs().flatten(1).amax(1)
    if not torch.isfinite(joined).all() or joined.min() < 0 or joined.max() > 1:
        raise RuntimeError("Invalid adversarial pixels")
    if float(linf.max()) > cfg.epsilon + 1e-6:
        raise RuntimeError("Attack exceeds pixel perturbation budget")
    expected = len(images) * cfg.steps * cfg.views
    if counts["sample_view_gradient_evaluations"] != expected:
        raise RuntimeError("Total actual sample-view gradient budget mismatch")
    return joined, {
        **counts, "gradient_evaluations_per_image": cfg.steps * cfg.views,
        "attack_seconds": elapsed, "images_per_second": len(images) / elapsed,
        "peak_cuda_allocated_mib": torch.cuda.max_memory_allocated() / 1024**2,
        "peak_cuda_reserved_mib": torch.cuda.max_memory_reserved() / 1024**2,
        "linf_max": float(linf.max()), "linf_mean": float(linf.mean()),
        "all_constraints_passed": True, "batch_seeds": batch_seeds,
        "timing_scope": "GPU-synchronized attack loop including transforms and result CPU transfer; excludes warmup, source/target evaluation",
    }



def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()



def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    dump_json(temporary, value)
    temporary.replace(path)



def positive_integer(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer")



def attack_config(method):
    fields = ("name", "method", "steps", "views", "epsilon", "alpha", "decay", "blocks", "rotation_degrees",
              "warmup_ratio", "margin_kappa", "transform_kind", "step_schedule", "path_mult",
              "branch_a_mode", "switch_momentum_damp")
    return AttackConfig(**{key: method[key] for key in fields if key in method})



def build_jobs(methods):
    return [{"job_id": method["name"] + (f"_seed{seed}" if seed is not None else "_deterministic"),
             "method": method["name"], "seed": seed}
            for method in methods for seed in method["seeds"]]



def selection_from_record(record, test_labels=None):
    final_ids, pilot_ids = record["final_ids"], record["pilot_ids"]
    for name, ids, count, limit in (("final_ids", final_ids, 1000, 10000),
                                    ("pilot_ids", pilot_ids, 200, 10000),
                                    ("development_ids", record["development_ids"], 50, 50000)):
        if len(ids) != count or len(set(ids)) != count:
            raise ValueError(f"{name} has wrong count or duplicate IDs")
        if any(isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < limit for i in ids):
            raise ValueError(f"Invalid {name}")
    if not set(pilot_ids) <= set(final_ids):
        raise ValueError("Inherited pilot IDs are not a subset of final IDs")
    pilot_set = set(pilot_ids)
    masks = {
        "full1000": list(range(len(final_ids))),
        "pilot200": [i for i, image_id in enumerate(final_ids) if image_id in pilot_set],
        "new800": [i for i, image_id in enumerate(final_ids) if image_id not in pilot_set],
    }
    if test_labels is not None:
        labels = np.asarray(test_labels)
        expected = record.get("test_label_sha256")
        if expected and hashlib.sha256(np.asarray(labels, dtype=np.int64).tobytes()).hexdigest() != expected:
            raise ValueError("Dataset labels differ from inherited selection")
        for subset, positions in masks.items():
            counts = np.bincount(labels[np.asarray(final_ids)[positions]], minlength=10)
            if not np.array_equal(counts, np.full(10, len(positions) // 10)):
                raise ValueError(f"Inherited {subset} is not class balanced")
    return {**record, "new_ids": [final_ids[i] for i in masks["new800"]], "subsets": masks,
            "sample_count": 1000,
            "new800_definition": "Not included in the initial pilot attack-effect evaluation. Full-test clean target predictions were already checked; this is not never-accessed target data.",
            "selection_policy": "Original final_ids and their exact order reused; no resampling or target-based filtering"}



def load_selection(config, test):
    path = ROOT / config["selection_source"]
    if sha256(path) != config["selection_sha256"]:
        raise ValueError("Inherited selection file hash mismatch")
    selected = selection_from_record(json.loads(path.read_text(encoding="utf-8")), test.targets)
    selected["selection_source"] = config["selection_source"]
    selected["selection_source_sha256"] = config["selection_sha256"]
    return selected



def environment():
    return {"python": platform.python_version(), "platform": platform.platform(),
            "torch": torch.__version__, "torchvision": torchvision.__version__,
            "numpy": np.__version__, "cuda_runtime": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(0), "threads": torch.get_num_threads()}



def assets_signature(assets):
    return canonical_hash({key: assets[key] for key in ("model_repository", "model_commit", "sources", "models", "dataset")})



def prepare_run(out, config, selection, assets, *, resume=False, source_root=ROOT, source_files=SOURCE_FILES, env=None):
    out = Path(out)
    hashes = {relative: sha256(source_root / relative) for relative in source_files}
    env = environment() if env is None else env
    if resume:
        provenance = json.loads((out / "provenance.json").read_text(encoding="utf-8"))
        frozen = json.loads((out / "config.frozen.json").read_text(encoding="utf-8"))
        frozen_ids = json.loads((out / "selection.json").read_text(encoding="utf-8"))
        if canonical_hash(config) != canonical_hash(frozen) or canonical_hash(selection) != canonical_hash(frozen_ids):
            raise ValueError("Resume config or selection differs from frozen run")
        if sha256(out / "config.frozen.json") != provenance["config_sha256"] or sha256(out / "selection.json") != provenance["selection_sha256"]:
            raise ValueError("Frozen run file checksum mismatch")
        if hashes != provenance["source_sha256"]:
            raise ValueError("Resume code differs from frozen code")
        for relative, digest in hashes.items():
            if sha256(out / "source_snapshot" / relative) != digest:
                raise ValueError("Frozen source snapshot checksum mismatch")
        if assets_signature(assets) != provenance["asset_signature"]:
            raise ValueError("Resume model or dataset assets differ")
        for key in ("torch", "torchvision", "cuda_runtime", "gpu"):
            if env.get(key) != provenance["environment"].get(key):
                raise ValueError(f"Resume runtime differs for {key}")
        return provenance
    out.mkdir(parents=True, exist_ok=False)
    dump_json(out / "config.frozen.json", config)
    dump_json(out / "selection.json", selection)
    for relative in source_files:
        destination = out / "source_snapshot" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_root / relative, destination)
    head = None
    try:
        git_root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=source_root,
                                           text=True, stderr=subprocess.DEVNULL).strip()
        if Path(git_root).resolve() == Path(source_root).resolve():
            head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source_root,
                                           text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        head = None
    provenance = {
        "schema_version": 2, "stage": "exploratory_sweep", "frozen_at": timestamp(),
        "config_sha256": sha256(out / "config.frozen.json"),
        "selection_sha256": sha256(out / "selection.json"),
        "source_sha256": hashes, "git_head": head, "assets": assets,
        "asset_signature": assets_signature(assets), "environment": env,
        "target_access": "Pilot target effects and full-test clean predictions were already observed. In this new run all configurations are frozen and all source attacks complete before target-effect evaluation; no target-based selection.",
        "randomness": "CPU generators fix batch-shared BSR sampling; CUDA grid_sample backward may remain nondeterministic",
        "api_calls": 0,
    }
    dump_json(out / "provenance.json", provenance)
    (out / "cache").mkdir()
    return provenance



def validate_payload(payload, images, labels, ids, method):
    adversarial = payload["adversarial"]
    if not isinstance(adversarial, torch.Tensor) or adversarial.dtype != torch.float32 or adversarial.device.type != "cpu" or adversarial.shape != images.shape:
        raise ValueError("Invalid adversarial cache tensor")
    if payload["ids"] != ids or not torch.equal(payload["labels"], labels):
        raise ValueError("Adversarial cache labels or IDs mismatch")
    if not torch.isfinite(adversarial).all() or adversarial.min() < 0 or adversarial.max() > 1:
        raise ValueError("Invalid cached pixels")
    linf = (adversarial - images).abs().flatten(1).amax(1)
    if linf.max() > method["epsilon"] + 1e-6:
        raise ValueError("Cached perturbation exceeds epsilon")
    if not torch.allclose(linf, payload["linf"], atol=1e-7, rtol=0):
        raise ValueError("Cached perturbation norm mismatch")
    predictions = payload["source_predictions"]
    if not isinstance(predictions, torch.Tensor) or predictions.shape != labels.shape or predictions.dtype != torch.int64 or (predictions < 0).any() or (predictions > 9).any():
        raise ValueError("Invalid cached source predictions")



def cache_paths(out, job):
    stem = Path(out) / "cache" / job["job_id"]
    return Path(str(stem) + ".pt"), Path(str(stem) + ".generation.json"), Path(str(stem) + ".complete.json")



def load_cached_job(out, job, method, images, labels, ids):
    tensor_path, generation_path, marker_path = cache_paths(out, job)
    if not marker_path.exists():
        return None  # A partial job is regenerated, never treated as complete.
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    if marker["job_spec_sha256"] != canonical_hash({"job": job, "method": method}):
        raise ValueError("Cached job specification differs")
    if sha256(tensor_path) != marker["cache_sha256"] or sha256(generation_path) != marker["generation_sha256"]:
        raise ValueError("Completed attack cache checksum mismatch")
    payload = torch.load(tensor_path, map_location="cpu", weights_only=True)
    validate_payload(payload, images, labels, ids, method)
    generation = json.loads(generation_path.read_text(encoding="utf-8"))
    if generation["gradient_evaluations_per_image"] != method["gradient_budget"] or generation["sample_view_gradient_evaluations"] != len(ids) * method["gradient_budget"]:
        raise ValueError("Cached gradient budget mismatch")
    return payload, generation



def save_cached_job(out, job, method, payload, generation):
    tensor_path, generation_path, marker_path = cache_paths(out, job)
    temporary = tensor_path.with_name(tensor_path.name + ".tmp")
    torch.save(payload, temporary)
    temporary.replace(tensor_path)
    atomic_json(generation_path, generation)
    atomic_json(marker_path, {"job_spec_sha256": canonical_hash({"job": job, "method": method}),
                             "cache_sha256": sha256(tensor_path),
                             "generation_sha256": sha256(generation_path)})



def seed_spread(metrics):
    values = [item["asr"] for item in metrics["per_seed"] if item["asr"] is not None]
    return {"asr_seed_min": min(values) if values else None, "asr_seed_max": max(values) if values else None,
            "asr_seed_std": float(np.std(values, ddof=1)) if len(values) > 1 else (0.0 if values else None)}



def warmup(source, dev_images, dev_labels, config, device):
    """Preserve the original two raw and one four-view warmup batches."""
    count=min(config['batch_size'],len(dev_images))
    images=dev_images[:count].to(device)
    labels=dev_labels[:count].to(device)
    for _ in range(2):
        current=images.clone().requires_grad_(True)
        loss=torch.nn.functional.cross_entropy(source(current),labels)
        torch.autograd.grad(loss,current)
    settings=AttackConfig('warmup_bsr','bsr',1,4,config['epsilon'],config['epsilon']/10,
                          blocks=config['blocks'],rotation_degrees=config['rotation_degrees'])
    _,stats=run_attack(source,images,labels,settings,config['bsr_seeds'][0])
    torch.cuda.synchronize()
    return {'original_view_batches':2,'bsr_batches':1,'images_per_batch':count,
            'sample_view_gradient_evaluations':2*count+stats['sample_view_gradient_evaluations'],
            'included_in_attack_budget':False}
