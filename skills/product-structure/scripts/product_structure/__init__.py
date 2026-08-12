"""Deterministic product-structure parsing, validation, and reporting."""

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

__all__ = [
    "Diagnostic",
    "ProductStructureError",
    "bom_rows",
    "inspect_summary",
    "interface_rows",
    "load_document",
    "tree_lines",
    "tree_payload",
    "validate_document",
    "where_used_rows",
]
