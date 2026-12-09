#!/usr/bin/env python3
"""Create the two editable working documents without replacing existing files."""

import argparse
import json
import hashlib
from pathlib import Path


def start_project(destination: Path, title: str, audience: str, source_paths=()) -> dict:
    destination = destination.expanduser().resolve()
    if destination.exists() and not destination.is_dir():
        raise ValueError(f"目标不是目录：{destination}")
    destination.mkdir(parents=True, exist_ok=True)
    skill = Path(__file__).resolve().parent.parent
    bindings = []
    for original in source_paths:
        source = Path(original).expanduser().resolve(strict=True)
        if not source.is_file():
            raise ValueError(f"材料不是文件：{source}")
        digest = hashlib.sha256()
        with source.open('rb') as handle:
            for block in iter(lambda: handle.read(1024*1024), b''):
                digest.update(block)
        bindings.append({"path": str(source), "bytes": source.stat().st_size, "sha256": digest.hexdigest()})
    source_text = "；".join(x["path"] + "（SHA256 " + x["sha256"] + "）" for x in bindings) or "从用户指定材料精确绑定"
    created, existing = [], []
    for source, name in [("project.md", "内容方案.md"), ("sources.md", "来源与数据说明.md")]:
        target = destination / name
        body = (skill / "assets" / source).read_text(encoding="utf-8")
        body = body.replace("{{PROJECT}}", title).replace("{{AUDIENCE}}", audience).replace("{{SOURCES}}", source_text)
        try:
            with target.open("x", encoding="utf-8") as handle:
                handle.write(body)
            created.append(str(target))
        except FileExistsError:
            existing.append(str(target))
    return {
        "project_directory": str(destination),
        "created": created,
        "existing": existing,
        "template": None,
        "starter_pptx": None,
        "layout_catalog": None,
        "source_bindings": bindings,
        "resource_search": str(skill / "scripts" / "find_resources.py"),
        "material_catalog": str(skill / "assets" / "material-library" / "catalog.json"),
        "reference_deck": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--title", default="客户汇报方案")
    parser.add_argument("--audience", default="待从需求与材料确认")
    parser.add_argument("--source", action="append", default=[], type=Path, help="精确原材料，可重复；仅计算文件指纹，不读取正文")
    args = parser.parse_args()
    try:
        result = start_project(args.destination, args.title, args.audience, args.source)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"创建底稿失败：{exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
