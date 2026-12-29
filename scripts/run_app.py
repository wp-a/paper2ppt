#!/usr/bin/env python3
"""Launch the desktop app or use the same pipeline from any agent/runtime."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Paper2PPT desktop app and portable generation pipeline")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("gui", help="Open the sharing-options window")
    for command in ("prepare", "generate"):
        task = sub.add_parser(command)
        task.add_argument("source", help="Local PDF, DOI, arXiv ID, open article or PDF URL")
        task.add_argument("--output", required=True, type=Path)
        task.add_argument("--settings", type=Path, help="SharingConfig JSON or YAML, no API secrets")
        task.add_argument("--supplement", action="append", default=[])
        task.add_argument("--reference")
        if command == "generate":
            task.add_argument("--base-url", help="Or set PAPER2PPT_BASE_URL")
            task.add_argument("--model", help="Or set PAPER2PPT_MODEL")
            task.add_argument("--reference-vision", action="store_true", help="Send reference images to your explicitly configured vision-capable model")
    final = sub.add_parser("finalize")
    final.add_argument("output", type=Path)
    final.add_argument("--plan", type=Path)
    args = parser.parse_args(argv)
    if not args.command or args.command == "gui":
        from paper2ppt_app.gui import launch
        launch()
        return 0
    from paper2ppt_app.config import SharingConfig
    from paper2ppt_app.pipeline import finalize, generate, prepare
    try:
        if args.command == "finalize":
            print(finalize(args.output, plan_path=args.plan))
            return 0
        values = {}
        if args.settings:
            import yaml
            values = yaml.safe_load(args.settings.read_text(encoding="utf-8"))
            if not isinstance(values, dict):
                raise ValueError("设置文件必须为 JSON 或 YAML 对象")
        config = SharingConfig(**values)
        for warning in config.validate():
            print(warning)
        options = {"supplements": args.supplement, "reference": args.reference}
        if args.command == "prepare":
            prepare(args.source, args.output, config, **options)
            print(args.output / ".work" / "generation_request.json")
        else:
            from paper2ppt_app.model import ChatClient
            client = ChatClient(args.base_url, args.model)
            print(generate(args.source, args.output, config, client, reference_vision=args.reference_vision, **options))
        return 0
    except (ValueError, RuntimeError, OSError, KeyError, TypeError) as error:
        print(f"生成未完成。{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
