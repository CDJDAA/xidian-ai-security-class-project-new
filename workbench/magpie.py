"""List local Magpie models or create a provider profile without running inference."""
import argparse
import json
from pathlib import Path
import subprocess

from workbench.backend.services.injection_experiment import validate_provider
from workbench.backend.services.model_gateway import magpie_models


def catalog():
    status = json.loads(subprocess.check_output(["magpie", "status", "--json"], timeout=10))
    if not status.get("running"):
        raise ValueError("请先启动本机 Magpie 网关")
    endpoint = status["url"].rstrip("/") + "/v1/chat/completions"
    return dict(endpoint=endpoint, models=magpie_models(endpoint))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    parser.add_argument("--input-rate", type=int, help="conservative CNY per million input tokens")
    parser.add_argument("--output-rate", type=int, help="conservative CNY per million output tokens")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if bool(args.model) != bool(args.output) or (args.input_rate is None) != (args.output_rate is None):
        parser.error("supply --model and --output together; legacy rates must be paired")
    if args.input_rate is not None and not args.model:
        parser.error("specify a model and output for a legacy profile")
    current = catalog()
    endpoint, models = current["endpoint"], current["models"]
    if args.output is None:
        print(json.dumps(dict(endpoint=endpoint, models=models), indent=2))
        return
    if args.model not in models:
        parser.error("select an exact model ID from the local catalog")
    billing = (dict(billing="magpie") if args.input_rate is None else
               dict(input_cny_per_million=args.input_rate, output_cny_per_million=args.output_rate))
    profile = validate_provider(dict(endpoint=endpoint, model=args.model, **billing))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(profile, stream, indent=2)
    print(args.output)


if __name__ == "__main__":
    main()
