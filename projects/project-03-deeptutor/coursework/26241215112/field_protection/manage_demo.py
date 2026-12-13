"""Switch the fictional field-protection demo without editing model settings."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from deeptutor.runtime.home import get_runtime_data_root
from deeptutor.services.file_io import atomic_write_json
from deeptutor.services.rag.field_protection import (
    FieldProtectionConfigError,
    load_field_policy,
)

DEMO_KB = "字段保护_虚构项目测试库"


def main() -> int:
    parser = argparse.ArgumentParser(description="虚构项目字段保护演示开关")
    parser.add_argument("action", choices=("status", "enable", "disable"))
    args = parser.parse_args()
    path = get_runtime_data_root() / "user" / "settings" / "rag_field_protection.json"
    try:
        # Validate an existing policy before changing it. Never silently replace
        # malformed rules or modify another operator's configured KB policies.
        policy = load_field_policy(DEMO_KB)
        if args.action == "status":
            print(f"演示库：{DEMO_KB}")
            print("保护状态：" + ("已开启" if policy is not None else "未开启"))
            return 0
        example = json.loads(
            Path(__file__).with_name("rag_field_protection.example.json").read_text(
                encoding="utf-8-sig"
            )
        )
        document = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else example
        rules = document.setdefault("knowledge_bases", {})
        if set(rules) - {DEMO_KB}:
            print("当前配置还有其他知识库规则，演示开关已停止，请由资料管理者检查。")
            return 1
        if DEMO_KB not in rules:
            rules[DEMO_KB] = example["knowledge_bases"][DEMO_KB]
        document["enabled"] = args.action == "enable"
        atomic_write_json(path, document)
        print("字段保护已" + ("开启" if document["enabled"] else "关闭"))
        print("仅演示库采用这条规则；新检索会读取当前开关。")
        return 0
    except (FieldProtectionConfigError, OSError, ValueError):
        print("未修改配置：请检查字段保护配置及文件访问权限。")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
