"""Provision local DeepSeek settings in a fresh demonstration worktree."""
import argparse
from getpass import getpass
import os
from pathlib import Path
import re
import subprocess

PROJECTS = Path(__file__).resolve().parents[2] / 'projects'
BASE = "https://api.deepseek.com/v1"


def configure_file(folder, fields, template=None):
    path = folder / ".env"
    if path.exists():
        raise SystemExit(f"{path} already exists. Keep it or move it aside first.")
    text = (folder / template).read_text() if template else ""
    for key, value in fields.items():
        text = re.sub(rf"^{key}=.*\n?", "", text, flags=re.MULTILINE)
        text += f"\n{key}={value}\n"
    with path.open("x") as out:
        out.write(text)


def configure_tutor(folder, key, model):
    # Run inside the DeepTutor environment so catalog normalization follows the app.
    script = """
from pathlib import Path
import sys
from deeptutor.services.config.model_catalog import ModelCatalogService
from deeptutor_cli.init_cmd import _ensure_model_service
path = Path('data/user/settings/model_catalog.json').resolve()
if path.exists():
    raise SystemExit("Catalog exists. Use Settings to update the active model.")
service = ModelCatalogService(path)
data = service.load()
profile, entry = _ensure_model_service(data, 'llm', 'llm-profile-default', 'llm-model-default')
profile.update(api_key=sys.stdin.read().strip(), base_url=sys.argv[1], binding='openai', name='DeepSeek')
entry.update(model=sys.argv[2], name=sys.argv[2])
service.save(data)
path.chmod(0o600)
"""
    import sys
    subprocess.run([sys.executable, "-c", script, BASE, model], cwd=folder, input=key,
                   text=True, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=int, choices=range(1, 5))
    parser.add_argument("--model", default="deepseek-flash")
    args = parser.parse_args()
    os.umask(0o077)
    folder = next(PROJECTS.glob(f"project-{args.project:02d}-*"))
    key = os.getenv("DEEPSEEK_API_KEY") or getpass("DeepSeek API key: ").strip()
    if not re.fullmatch(r"[\w.-]+", key) or not re.fullmatch(r"[\w.-]+", args.model):
        parser.error("Invalid model name or key format")
    if args.project == 1:
        name = "deepseek/" + args.model
        configure_file(folder, dict(DEEPSEEK_API_KEY=key, API_BASE_URL=BASE,
                                    COMPLETION_MODEL=name, CHEEP_MODEL=name), ".env.template")
    elif args.project == 2:
        configure_file(folder, dict(DEEPSEEK_API_KEY=key, DEEPSEEK_MODEL=args.model))
    elif args.project == 3:
        configure_tutor(folder, key, args.model)
    else:
        configure_file(folder, dict(AI_API_KEY=key, AI_BASE_URL=BASE, AI_MODEL=args.model), ".env.example")
    print(f"{folder.name}: {args.model}")


if __name__ == "__main__":
    main()
