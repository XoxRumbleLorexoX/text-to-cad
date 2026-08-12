from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from .core import (
    Diagnostic,
    ProductStructureError,
    bom_rows,
    inspect_summary,
    interface_rows,
    load_document,
    tree_lines,
    tree_payload,
    validate_document,
    where_used_rows,
)


BOM_FIELDS = [
    "level",
    "path",
    "parent",
    "occurrence",
    "id",
    "kind",
    "name",
    "revision",
    "quantity",
    "extended_quantity",
    "classification",
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="product-structure",
        description="Inspect, validate, query, and emit deterministic BOMs from product definitions.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser("inspect", help="Summarize a product definition.")
    _add_definition(inspect_parser)
    inspect_parser.add_argument("--format", choices=("text", "json"), default="text")

    validate_parser = subparsers.add_parser("validate", help="Validate a product definition.")
    _add_definition(validate_parser)
    validate_parser.add_argument("--format", choices=("text", "json"), default="text")

    tree_parser = subparsers.add_parser("tree", help="Render the product hierarchy.")
    _add_definition(tree_parser)
    tree_parser.add_argument("--format", choices=("text", "json"), default="text")

    bom_parser = subparsers.add_parser("bom", help="Generate a hierarchical engineering BOM.")
    _add_definition(bom_parser)
    bom_parser.add_argument("--format", choices=("text", "json", "yaml", "csv"), default="text")

    where_used_parser = subparsers.add_parser("where-used", help="List direct parent occurrences of a component.")
    _add_definition(where_used_parser)
    where_used_parser.add_argument("component_id")
    where_used_parser.add_argument("--format", choices=("text", "json"), default="text")

    interfaces_parser = subparsers.add_parser("interfaces", help="List a component's engineering interfaces.")
    _add_definition(interfaces_parser)
    interfaces_parser.add_argument("component_id")
    interfaces_parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def _add_definition(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("definition", type=Path, help="Path to a schema_version 1 JSON product definition.")


def _json(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def _diagnostic_payload(diagnostics: Sequence[Diagnostic]) -> dict[str, Any]:
    return {"ok": not diagnostics, "diagnostics": [diagnostic.to_dict() for diagnostic in diagnostics]}


def _diagnostic_text(diagnostics: Sequence[Diagnostic]) -> str:
    if not diagnostics:
        return "PASS: product structure is valid\n"
    lines = [f"FAIL: product structure is invalid ({len(diagnostics)} error{'s' if len(diagnostics) != 1 else ''})"]
    for diagnostic in diagnostics:
        lines.extend(
            [
                f"- [{diagnostic.code}] {diagnostic.path}: {diagnostic.message}",
                f"  Suggested action: {diagnostic.suggestion}",
            ]
        )
    return "\n".join(lines) + "\n"


def _require_valid(document: dict[str, Any], definition_path: Path) -> list[Diagnostic]:
    diagnostics = validate_document(document, definition_path)
    if diagnostics:
        raise ProductStructureError(_diagnostic_text(diagnostics).rstrip())
    return diagnostics


def _bom_text(document: dict[str, Any]) -> str:
    product = document["product"]
    revision = f" Rev {product['revision']}" if product.get("revision") else ""
    lines = [f"{product['id']} {product['name']}{revision}"]
    for row in bom_rows(document):
        indent = "  " * row["level"]
        row_revision = f" Rev {row['revision']}" if row["revision"] else ""
        classification = f" [{row['classification']}]" if row["classification"] else ""
        lines.append(
            f"{indent}- {row['id']} {row['name']}{row_revision} ×{row['quantity']} "
            f"(extended {row['extended_quantity']}){classification}"
        )
    return "\n".join(lines) + "\n"


def _bom_csv(rows: list[dict[str, Any]]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=BOM_FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(str(value), ensure_ascii=False)


def _bom_yaml(document: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    product = document["product"]
    lines = ["schema_version: 1", "product:"]
    for key in ("id", "name", "revision"):
        if key in product:
            lines.append(f"  {key}: {_yaml_scalar(product[key])}")
    lines.append("rows:")
    for row in rows:
        first = True
        for key in BOM_FIELDS:
            prefix = "  - " if first else "    "
            lines.append(f"{prefix}{key}: {_yaml_scalar(row[key])}")
            first = False
    return "\n".join(lines) + "\n"


def _inspect_text(summary: dict[str, Any]) -> str:
    product = summary.get("product", {})
    validation = "PASS" if summary["valid"] else f"FAIL ({summary['diagnostic_count']} errors)"
    lines = [
        f"Product: {product.get('id', '<invalid>')} {product.get('name', '<invalid>')}",
        f"Root: {summary.get('root')}",
        f"Parts: {summary['parts']}",
        f"Assemblies: {summary['assemblies']}",
        f"Occurrences: {summary['occurrences']}",
        f"Interfaces: {summary['interfaces']}",
        f"Validation: {validation}",
    ]
    return "\n".join(lines) + "\n"


def run(args: argparse.Namespace) -> tuple[int, str, str]:
    document, definition_path = load_document(args.definition)
    diagnostics = validate_document(document, definition_path)

    if args.command == "validate":
        output = _json(_diagnostic_payload(diagnostics)) if args.format == "json" else _diagnostic_text(diagnostics)
        return (0 if not diagnostics else 1), output, ""

    if args.command == "inspect":
        summary = inspect_summary(document, diagnostics)
        output = _json(summary) if args.format == "json" else _inspect_text(summary)
        return (0 if not diagnostics else 1), output, ""

    _require_valid(document, definition_path)
    if args.command == "tree":
        output = _json(tree_payload(document)) if args.format == "json" else "\n".join(tree_lines(document)) + "\n"
        return 0, output, ""
    if args.command == "bom":
        rows = bom_rows(document)
        if args.format == "json":
            output = _json({"schema_version": 1, "product": document["product"], "rows": rows})
        elif args.format == "yaml":
            output = _bom_yaml(document, rows)
        elif args.format == "csv":
            output = _bom_csv(rows)
        else:
            output = _bom_text(document)
        return 0, output, ""
    if args.command == "where-used":
        rows = where_used_rows(document, args.component_id)
        if args.format == "json":
            output = _json({"component_id": args.component_id, "where_used": rows})
        elif rows:
            output = "\n".join(
                f"{row['parent_id']} {row['parent_name']}: {row['occurrence']} ×{row['quantity']}"
                for row in rows
            ) + "\n"
        else:
            output = f"{args.component_id} is not used by any assembly.\n"
        return 0, output, ""
    if args.command == "interfaces":
        rows = interface_rows(document, args.component_id)
        if args.format == "json":
            output = _json({"component_id": args.component_id, "interfaces": rows})
        elif rows:
            output = "\n".join(
                f"{row['name']}: {row['type']}"
                + (f" axis={row['axis']}" if row.get("axis") else "")
                for row in rows
            ) + "\n"
        else:
            output = f"{args.component_id} declares no interfaces.\n"
        return 0, output, ""
    raise ProductStructureError(f"Unsupported command: {args.command}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        code, stdout, stderr = run(args)
    except ProductStructureError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if stdout:
        print(stdout, end="")
    if stderr:
        print(stderr, end="", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
