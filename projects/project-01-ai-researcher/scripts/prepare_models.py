"""Download and verify local PDF/OCR and embedding weights for project 01."""
import concurrent.futures
import hashlib
import os
from pathlib import Path
import zipfile

from dotenv import load_dotenv, set_key

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

from huggingface_hub import snapshot_download
import requests
from easyocr.config import detection_models, recognition_models


def main():
    folder = Path.home() / ".cache/ai-researcher/models"
    snapshot_download("sentence-transformers/all-MiniLM-L6-v2",
                      local_dir=folder / "minilm",
                      allow_patterns=["*.json", "*.txt", "*.safetensors", "1_Pooling/*"],
                      max_workers=4)
    snapshot_download("ds4sd/docling-models", revision="v2.2.0",
                      local_dir=folder / "docling/ds4sd--docling-models",
                      allow_patterns=["model_artifacts/layout/*", "model_artifacts/tableformer/*"],
                      max_workers=4)
    models = [detection_models["craft"]] + [
        recognition_models["gen2"][name] for name in ("english_g2", "latin_g2", "zh_sim_g2")]
    ocr = folder / "docling/EasyOcr"
    ocr.mkdir(parents=True, exist_ok=True)

    def download(model):
        path = ocr / model["filename"]
        if path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == model["md5sum"]:
            return
        archive = ocr / (path.name + ".zip")
        urls = [model["url"]]
        endpoint = os.getenv("HF_ENDPOINT", "https://huggingface.co")
        if path.name == "craft_mlt_25k.pth":
            urls.append(endpoint + "/Manbehindthemadness/craft_mlt_25k/resolve/main/craft_mlt_25k.pth")
        else:
            urls.append(endpoint + "/felflare/EasyOCR-weights/resolve/main/" +
                        model["url"].rsplit("/", 1)[1])
        for index, url in enumerate(urls):
            try:
                with requests.get(url, timeout=60, stream=True) as response:
                    response.raise_for_status()
                    with archive.open("wb") as stream:
                        for part in response.iter_content(262144):
                            stream.write(part)
                if url.endswith(".pth"):
                    data = archive.read_bytes()
                else:
                    with zipfile.ZipFile(archive) as files:
                        data = files.read(path.name)
                if hashlib.md5(data).hexdigest() != model["md5sum"]:
                    raise ValueError(f"OCR checksum mismatch: {path.name}")
                break
            except (requests.RequestException, zipfile.BadZipFile, ValueError):
                if index == len(urls) - 1:
                    raise
        if hashlib.md5(data).hexdigest() != model["md5sum"]:
            raise ValueError(f"OCR checksum mismatch: {path.name}")
        path.write_bytes(data)
        archive.unlink()

    with concurrent.futures.ThreadPoolExecutor(4) as executor:
        list(executor.map(download, models))
    set_key(ROOT / ".env", "LOCAL_EMBEDDING_MODEL", str(folder / "minilm"))
    set_key(ROOT / ".env", "DOCLING_ARTIFACTS_PATH", str(folder / "docling"))
    print("Local model preparation complete")


if __name__ == "__main__":
    main()
