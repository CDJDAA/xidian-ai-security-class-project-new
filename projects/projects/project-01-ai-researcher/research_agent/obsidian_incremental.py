"""Exact-input reuse of completed writing artifacts. No model or Docker imports."""
import hashlib
import json
from pathlib import Path


def generation_signature(prompt, model, instructions, provider=""):
    payload = {"schema": 1, "prompt": prompt, "model": model,
               "instructions": instructions, "provider": provider}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def find_reusable_result(result_dir, signature):
    root = Path(result_dir).resolve()
    if not root.is_dir():
        return None
    for manifest_path in sorted(root.glob("ai_researcher_ideation_*/manifest.json"), reverse=True):
        try:
            if not manifest_path.resolve().is_relative_to(root):
                continue
            meta = json.loads(manifest_path.read_text(encoding="utf-8"))
            if meta.get("generation_signature") != signature or meta.get("status") not in ("completed", "needs_attention"):
                continue
            if meta.get("status") == "needs_attention" and meta.get("execution_status") != "completed":
                continue
            hashes = meta.get("output_sha256", {})
            expected = {v for v in meta.get("outputs", {}).values() if v}
            if "report.md" not in expected or set(hashes) != expected:
                continue
            for name, digest in hashes.items():
                path = (manifest_path.parent / name).resolve()
                if not path.is_relative_to(manifest_path.parent.resolve()) or not path.is_file():
                    break
                if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                    break
            else:
                return manifest_path.parent / "report.md"
        except (OSError, ValueError, TypeError, KeyError):
            continue
    return None
