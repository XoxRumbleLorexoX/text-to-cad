from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping


SUPPORTED_SCHEMA_VERSION = 1
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


class ProductStructureError(RuntimeError):
    """An expected, user-facing product-structure failure."""


@dataclass(frozen=True, order=True)
class Diagnostic:
    path: str
    code: str
    message: str
    suggestion: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


def load_document(path: str | Path) -> tuple[dict[str, Any], Path]:
    definition_path = Path(path).expanduser().resolve()
    try:
        content = definition_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ProductStructureError(f"Unable to read product definition {definition_path}: {exc}") from exc
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ProductStructureError(
            f"Malformed JSON in {definition_path} at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    if not isinstance(data, dict):
        raise ProductStructureError(f"Product definition must be a JSON object: {definition_path}")
    return data, definition_path


def validate_document(document: Mapping[str, Any], definition_path: str | Path) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    definition_path = Path(definition_path).resolve()

    schema_version = document.get("schema_version")
    if schema_version != SUPPORTED_SCHEMA_VERSION:
        _add(
            diagnostics,
            "schema_version",
            "unsupported_schema_version",
            f"Expected schema_version {SUPPORTED_SCHEMA_VERSION}, found {schema_version!r}.",
            f"Set schema_version to {SUPPORTED_SCHEMA_VERSION} or use a compatible tool version.",
        )

    product = document.get("product")
    if not isinstance(product, dict):
        _add(diagnostics, "product", "malformed_product", "product must be an object.", "Define product.id and product.name.")
    else:
        _validate_identity(diagnostics, product, "product")

    parts = _object_list(diagnostics, document, "parts")
    assemblies = _object_list(diagnostics, document, "assemblies")

    definitions: dict[str, dict[str, Any]] = {}
    definition_kind: dict[str, str] = {}
    definition_path_by_id: dict[str, str] = {}
    for kind, entries in (("part", parts), ("assembly", assemblies)):
        plural = f"{kind}s"
        for index, entry in enumerate(entries):
            path = f"{plural}[{index}]"
            _validate_identity(diagnostics, entry, path)
            component_id = entry.get("id")
            if not isinstance(component_id, str) or not component_id:
                continue
            if component_id in definitions:
                _add(
                    diagnostics,
                    f"{path}.id",
                    "duplicate_id",
                    f"Component ID {component_id!r} is already defined at {definition_path_by_id[component_id]}.",
                    "Assign a globally unique ID across parts and assemblies.",
                )
                continue
            definitions[component_id] = entry
            definition_kind[component_id] = kind
            definition_path_by_id[component_id] = path
            _validate_interfaces(diagnostics, entry.get("interfaces", {}), f"{path}.interfaces")
            _validate_revision(diagnostics, entry, path)
            if kind == "part":
                _validate_part(diagnostics, entry, path, definition_path.parent)

    root = document.get("root")
    if not isinstance(root, str) or not root:
        _add(diagnostics, "root", "invalid_root", "root must name one assembly ID.", "Set root to a defined assembly ID.")
    elif root not in definitions:
        _add(diagnostics, "root", "undefined_root", f"Root assembly {root!r} is not defined.", "Define the assembly or correct root.")
    elif definition_kind[root] != "assembly":
        _add(diagnostics, "root", "root_not_assembly", f"Root {root!r} is a part, not an assembly.", "Set root to an assembly ID.")

    adjacency: dict[str, list[tuple[str, str]]] = {component_id: [] for component_id in definitions if definition_kind[component_id] == "assembly"}
    for index, assembly in enumerate(assemblies):
        assembly_path = f"assemblies[{index}]"
        assembly_id = assembly.get("id")
        components = assembly.get("components")
        if not isinstance(components, list):
            _add(
                diagnostics,
                f"{assembly_path}.components",
                "malformed_components",
                "components must be an array.",
                "Define an array of component occurrences.",
            )
            components = []
        occurrence_map: dict[str, dict[str, Any]] = {}
        for component_index, occurrence in enumerate(components):
            occurrence_path = f"{assembly_path}.components[{component_index}]"
            if not isinstance(occurrence, dict):
                _add(diagnostics, occurrence_path, "malformed_occurrence", "Occurrence must be an object.", "Define ref and quantity fields.")
                continue
            reference = occurrence.get("ref")
            if not isinstance(reference, str) or not reference:
                _add(diagnostics, f"{occurrence_path}.ref", "invalid_reference", "ref must be a non-empty component ID.", "Set ref to a defined part or assembly ID.")
            elif reference not in definitions:
                _add(
                    diagnostics,
                    f"{occurrence_path}.ref",
                    "undefined_reference",
                    f"Assembly {assembly_id!r} references undefined component {reference!r}.",
                    f"Define {reference}, correct the component ID, or remove the occurrence.",
                )
            elif isinstance(assembly_id, str) and definition_kind[reference] == "assembly":
                adjacency.setdefault(assembly_id, []).append((reference, occurrence_path))

            quantity = occurrence.get("quantity", 1)
            if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
                _add(
                    diagnostics,
                    f"{occurrence_path}.quantity",
                    "invalid_quantity",
                    f"Quantity must be a positive integer, found {quantity!r}.",
                    "Use an integer quantity of 1 or greater.",
                )

            occurrence_name = _occurrence_name(occurrence)
            if not occurrence_name or not NAME_RE.fullmatch(occurrence_name):
                _add(
                    diagnostics,
                    f"{occurrence_path}.name",
                    "invalid_occurrence_name",
                    f"Occurrence name {occurrence_name!r} is invalid.",
                    "Use letters, digits, hyphens, or underscores; dots are reserved for interface endpoints.",
                )
            elif occurrence_name in occurrence_map:
                _add(
                    diagnostics,
                    f"{occurrence_path}.name",
                    "duplicate_occurrence_name",
                    f"Occurrence name {occurrence_name!r} is duplicated in assembly {assembly_id!r}.",
                    "Give every occurrence in an assembly a unique name.",
                )
            else:
                occurrence_map[occurrence_name] = occurrence

            expected_revision = occurrence.get("revision")
            if expected_revision is not None and isinstance(reference, str) and reference in definitions:
                actual_revision = definitions[reference].get("revision")
                if expected_revision != actual_revision:
                    _add(
                        diagnostics,
                        f"{occurrence_path}.revision",
                        "revision_mismatch",
                        f"Occurrence expects revision {expected_revision!r}, but {reference!r} defines {actual_revision!r}.",
                        "Update the occurrence revision or reference the intended component definition.",
                    )

        _validate_connections(
            diagnostics,
            assembly,
            assembly_path,
            occurrence_map,
            definitions,
        )

    _validate_cycles(diagnostics, adjacency)
    return sorted(set(diagnostics))


def _object_list(diagnostics: list[Diagnostic], document: Mapping[str, Any], key: str) -> list[dict[str, Any]]:
    value = document.get(key)
    if not isinstance(value, list):
        _add(diagnostics, key, f"malformed_{key}", f"{key} must be an array.", f"Define {key} as an array, even when empty.")
        return []
    entries: list[dict[str, Any]] = []
    for index, entry in enumerate(value):
        if not isinstance(entry, dict):
            _add(diagnostics, f"{key}[{index}]", "malformed_definition", "Definition must be an object.", "Replace it with an object containing id and name.")
            continue
        entries.append(entry)
    return entries


def _validate_identity(diagnostics: list[Diagnostic], entry: Mapping[str, Any], path: str) -> None:
    component_id = entry.get("id")
    if not isinstance(component_id, str) or not component_id or not ID_RE.fullmatch(component_id):
        _add(
            diagnostics,
            f"{path}.id",
            "invalid_id",
            f"ID must be a non-empty engineering identifier, found {component_id!r}.",
            "Use letters, digits, periods, colons, underscores, or hyphens.",
        )
    name = entry.get("name")
    if not isinstance(name, str) or not name.strip():
        _add(diagnostics, f"{path}.name", "invalid_name", "name must be a non-empty string.", "Provide a human-readable engineering name.")


def _validate_revision(diagnostics: list[Diagnostic], entry: Mapping[str, Any], path: str) -> None:
    revision = entry.get("revision")
    if revision is not None and (not isinstance(revision, str) or not revision.strip()):
        _add(diagnostics, f"{path}.revision", "invalid_revision", "revision must be a non-empty string when present.", "Use a revision such as A, B, or 1.")


def _validate_part(diagnostics: list[Diagnostic], part: Mapping[str, Any], path: str, base_dir: Path) -> None:
    classification = part.get("classification")
    if classification is not None and classification not in {"manufactured", "cots", "reference"}:
        _add(
            diagnostics,
            f"{path}.classification",
            "invalid_classification",
            f"Unsupported classification {classification!r}.",
            "Use manufactured, cots, or reference.",
        )
    cad = part.get("cad")
    if cad is None:
        return
    cad_paths: list[tuple[str, Any]] = []
    if isinstance(cad, str):
        cad_paths.append((f"{path}.cad", cad))
    elif isinstance(cad, dict) and cad:
        cad_paths.extend((f"{path}.cad.{key}", value) for key, value in sorted(cad.items()))
    else:
        _add(diagnostics, f"{path}.cad", "malformed_cad", "cad must be a path string or a non-empty object of artifact paths.", "Provide source, step, or another named CAD path.")
        return
    for cad_path, value in cad_paths:
        if not isinstance(value, str) or not value.strip():
            _add(diagnostics, cad_path, "invalid_cad_path", "CAD path must be a non-empty string.", "Provide a file path relative to the product definition.")
            continue
        resolved = Path(value).expanduser()
        if not resolved.is_absolute():
            resolved = base_dir / resolved
        if not resolved.is_file():
            _add(
                diagnostics,
                cad_path,
                "missing_cad",
                f"Declared CAD file does not exist: {value}",
                f"Create {value}, correct the path, or remove the stale CAD reference.",
            )


def _validate_interfaces(diagnostics: list[Diagnostic], interfaces: Any, path: str) -> None:
    if not isinstance(interfaces, dict):
        _add(diagnostics, path, "malformed_interfaces", "interfaces must be an object keyed by interface name.", "Define interfaces as a name-to-definition object.")
        return
    for name, interface in sorted(interfaces.items(), key=lambda item: str(item[0])):
        interface_path = f"{path}.{name}"
        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            _add(diagnostics, interface_path, "invalid_interface_name", f"Interface name {name!r} is invalid.", "Use letters, digits, hyphens, or underscores.")
        if not isinstance(interface, dict):
            _add(diagnostics, interface_path, "malformed_interface", "Interface definition must be an object.", "Define at least an interface type.")
            continue
        interface_type = interface.get("type")
        if not isinstance(interface_type, str) or not interface_type.strip():
            _add(diagnostics, f"{interface_path}.type", "invalid_interface_type", "Interface type must be a non-empty string.", "Use an engineering type such as rotary_shaft or planar_mount.")
        axis = interface.get("axis")
        if axis is not None and axis not in {"X", "Y", "Z", "-X", "-Y", "-Z"}:
            _add(diagnostics, f"{interface_path}.axis", "invalid_interface_axis", f"Unsupported axis {axis!r}.", "Use X, Y, Z, -X, -Y, or -Z.")


def _validate_connections(
    diagnostics: list[Diagnostic],
    assembly: Mapping[str, Any],
    assembly_path: str,
    occurrences: Mapping[str, Mapping[str, Any]],
    definitions: Mapping[str, Mapping[str, Any]],
) -> None:
    connections = assembly.get("connections", [])
    if not isinstance(connections, list):
        _add(diagnostics, f"{assembly_path}.connections", "malformed_connections", "connections must be an array.", "Define connection endpoint pairs in an array.")
        return
    for index, connection in enumerate(connections):
        path = f"{assembly_path}.connections[{index}]"
        if not isinstance(connection, dict):
            _add(diagnostics, path, "malformed_connection", "Connection must be an object.", "Define from and to endpoints.")
            continue
        resolved: dict[str, tuple[str, str, Mapping[str, Any]] | None] = {}
        for side in ("from", "to"):
            endpoint = connection.get(side)
            endpoint_path = f"{path}.{side}"
            if not isinstance(endpoint, str) or endpoint.count(".") != 1:
                _add(diagnostics, endpoint_path, "invalid_endpoint", f"Endpoint must use occurrence.interface syntax, found {endpoint!r}.", "Reference one occurrence and one of its declared interfaces.")
                resolved[side] = None
                continue
            occurrence_name, interface_name = endpoint.split(".", 1)
            occurrence = occurrences.get(occurrence_name)
            if occurrence is None:
                _add(diagnostics, endpoint_path, "dangling_occurrence", f"Connection references unknown occurrence {occurrence_name!r}.", "Correct the occurrence name or add it to components.")
                resolved[side] = None
                continue
            reference = occurrence.get("ref")
            definition = definitions.get(reference) if isinstance(reference, str) else None
            interfaces = definition.get("interfaces", {}) if isinstance(definition, dict) else {}
            interface = interfaces.get(interface_name) if isinstance(interfaces, dict) else None
            if not isinstance(interface, dict):
                _add(
                    diagnostics,
                    endpoint_path,
                    "dangling_interface",
                    f"Component {reference!r} does not declare interface {interface_name!r}.",
                    "Declare the interface on the component or correct the endpoint.",
                )
                resolved[side] = None
                continue
            resolved[side] = (occurrence_name, interface_name, interface)
        if resolved.get("from") and resolved.get("to"):
            from_type = resolved["from"][2].get("type")  # type: ignore[index]
            to_type = resolved["to"][2].get("type")  # type: ignore[index]
            if isinstance(from_type, str) and isinstance(to_type, str) and from_type != to_type:
                _add(
                    diagnostics,
                    path,
                    "incompatible_interfaces",
                    f"Connection joins incompatible interface types {from_type!r} and {to_type!r}.",
                    "Use compatible endpoints or correct the declared interface types.",
                )


def _validate_cycles(diagnostics: list[Diagnostic], adjacency: Mapping[str, list[tuple[str, str]]]) -> None:
    state: dict[str, int] = {}
    stack: list[str] = []

    def visit(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for child, reference_path in adjacency.get(node, []):
            if state.get(child, 0) == 0:
                visit(child)
            elif state.get(child) == 1:
                start = stack.index(child)
                cycle = stack[start:] + [child]
                _add(
                    diagnostics,
                    f"{reference_path}.ref",
                    "cyclic_product_structure",
                    f"Cyclic product structure detected: {' -> '.join(cycle)}.",
                    "Remove or redirect one assembly reference in the cycle.",
                )
        stack.pop()
        state[node] = 2

    for assembly_id in sorted(adjacency):
        if state.get(assembly_id, 0) == 0:
            visit(assembly_id)


def _add(diagnostics: list[Diagnostic], path: str, code: str, message: str, suggestion: str) -> None:
    diagnostics.append(Diagnostic(path=path, code=code, message=message, suggestion=suggestion))


def _occurrence_name(occurrence: Mapping[str, Any]) -> str:
    value = occurrence.get("name", occurrence.get("ref", ""))
    return value if isinstance(value, str) else ""


def _indexes(document: Mapping[str, Any]) -> tuple[dict[str, Mapping[str, Any]], dict[str, str]]:
    definitions: dict[str, Mapping[str, Any]] = {}
    kinds: dict[str, str] = {}
    for kind, key in (("part", "parts"), ("assembly", "assemblies")):
        for entry in document.get(key, []):
            if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                definitions[entry["id"]] = entry
                kinds[entry["id"]] = kind
    return definitions, kinds


def _revision_label(entry: Mapping[str, Any]) -> str:
    revision = entry.get("revision")
    return f" Rev {revision}" if isinstance(revision, str) and revision else ""


def _component_children(entry: Mapping[str, Any]) -> Iterable[Mapping[str, Any]]:
    components = entry.get("components", [])
    return (component for component in components if isinstance(component, dict)) if isinstance(components, list) else ()


def tree_lines(document: Mapping[str, Any]) -> list[str]:
    definitions, kinds = _indexes(document)
    product = document["product"]
    root_id = document["root"]
    lines = [f"{product['id']} {product['name']}{_revision_label(product)}"]

    def append_component(component_id: str, quantity: int, prefix: str, connector: str) -> None:
        definition = definitions[component_id]
        lines.append(f"{prefix}{connector}{component_id} {definition['name']}{_revision_label(definition)} ×{quantity}")
        if kinds[component_id] != "assembly":
            return
        children = list(_component_children(definition))
        child_prefix = prefix + ("    " if connector == "└── " else "│   ")
        for index, occurrence in enumerate(children):
            child_id = occurrence["ref"]
            child_quantity = occurrence.get("quantity", 1)
            append_component(child_id, child_quantity, child_prefix, "└── " if index == len(children) - 1 else "├── ")

    append_component(root_id, 1, "", "└── ")
    return lines


def tree_payload(document: Mapping[str, Any]) -> dict[str, Any]:
    definitions, kinds = _indexes(document)

    def node(component_id: str, quantity: int, occurrence: str) -> dict[str, Any]:
        definition = definitions[component_id]
        payload: dict[str, Any] = {
            "id": component_id,
            "kind": kinds[component_id],
            "name": definition["name"],
            "occurrence": occurrence,
            "quantity": quantity,
        }
        if definition.get("revision") is not None:
            payload["revision"] = definition["revision"]
        if kinds[component_id] == "assembly":
            payload["components"] = [
                node(child["ref"], child.get("quantity", 1), _occurrence_name(child))
                for child in _component_children(definition)
            ]
        return payload

    product = document["product"]
    return {
        "schema_version": SUPPORTED_SCHEMA_VERSION,
        "product": {key: product[key] for key in ("id", "name", "revision") if key in product},
        "root": node(document["root"], 1, document["root"]),
    }


def bom_rows(document: Mapping[str, Any]) -> list[dict[str, Any]]:
    definitions, kinds = _indexes(document)
    rows: list[dict[str, Any]] = []

    def append(component_id: str, occurrence: str, quantity: int, extended: int, level: int, path: str, parent: str) -> None:
        definition = definitions[component_id]
        row = {
            "level": level,
            "path": path,
            "parent": parent,
            "occurrence": occurrence,
            "id": component_id,
            "kind": kinds[component_id],
            "name": definition["name"],
            "revision": definition.get("revision", ""),
            "quantity": quantity,
            "extended_quantity": extended,
            "classification": definition.get("classification", ""),
        }
        rows.append(row)
        if kinds[component_id] == "assembly":
            for child in _component_children(definition):
                child_occurrence = _occurrence_name(child)
                child_quantity = child.get("quantity", 1)
                append(
                    child["ref"],
                    child_occurrence,
                    child_quantity,
                    extended * child_quantity,
                    level + 1,
                    f"{path}/{child_occurrence}",
                    component_id,
                )

    root_id = document["root"]
    append(root_id, root_id, 1, 1, 0, root_id, document["product"]["id"])
    return rows


def where_used_rows(document: Mapping[str, Any], component_id: str) -> list[dict[str, Any]]:
    definitions, kinds = _indexes(document)
    if component_id not in definitions:
        raise ProductStructureError(f"Unknown component ID: {component_id}")
    rows: list[dict[str, Any]] = []
    for parent_id, parent in definitions.items():
        if kinds[parent_id] != "assembly":
            continue
        for occurrence in _component_children(parent):
            if occurrence.get("ref") == component_id:
                rows.append(
                    {
                        "parent_id": parent_id,
                        "parent_name": parent["name"],
                        "occurrence": _occurrence_name(occurrence),
                        "quantity": occurrence.get("quantity", 1),
                        "component_id": component_id,
                    }
                )
    return sorted(rows, key=lambda row: (row["parent_id"], row["occurrence"]))


def interface_rows(document: Mapping[str, Any], component_id: str) -> list[dict[str, Any]]:
    definitions, kinds = _indexes(document)
    if component_id not in definitions:
        raise ProductStructureError(f"Unknown component ID: {component_id}")
    definition = definitions[component_id]
    rows = []
    for name, interface in sorted(definition.get("interfaces", {}).items()):
        rows.append({"component_id": component_id, "component_kind": kinds[component_id], "name": name, **interface})
    return rows


def inspect_summary(document: Mapping[str, Any], diagnostics: Iterable[Diagnostic]) -> dict[str, Any]:
    definitions, kinds = _indexes(document)
    product = document.get("product", {})
    interfaces = sum(
        len(definition.get("interfaces", {}))
        for definition in definitions.values()
        if isinstance(definition.get("interfaces", {}), dict)
    )
    occurrences = sum(
        len(list(_component_children(definition)))
        for component_id, definition in definitions.items()
        if kinds[component_id] == "assembly"
    )
    diagnostic_list = list(diagnostics)
    return {
        "schema_version": document.get("schema_version"),
        "product": {key: product.get(key) for key in ("id", "name", "revision") if product.get(key) is not None},
        "root": document.get("root"),
        "parts": sum(1 for kind in kinds.values() if kind == "part"),
        "assemblies": sum(1 for kind in kinds.values() if kind == "assembly"),
        "occurrences": occurrences,
        "interfaces": interfaces,
        "valid": not diagnostic_list,
        "diagnostic_count": len(diagnostic_list),
    }
