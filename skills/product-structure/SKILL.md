---
name: product-structure
description: Create, inspect, validate, and query deterministic mechanical product structures and hierarchical engineering BOMs. Use for product decomposition, part and assembly IDs, nested assemblies, occurrence quantities, revisions, COTS/manufactured classification, CAD references, engineering interfaces, interface connections, where-used queries, or EBOM export from product-definition JSON.
---

# Product structure

Create or check the engineering definition around CAD artifacts. Keep product
identity, hierarchy, occurrences, interfaces, and BOM data separate from STEP
geometry and absolute assembly coordinates.

## Tool

Run the self-contained launcher from the skill directory or prefix its path from
the owning workspace:

```bash
python scripts/product-structure validate path/to/product.json
python scripts/product-structure inspect path/to/product.json
python scripts/product-structure tree path/to/product.json
python scripts/product-structure bom path/to/product.json
```

Use `--format json` on all commands. BOM additionally supports `yaml` and
`csv`. Query direct use and interfaces with:

```bash
python scripts/product-structure where-used path/to/product.json PART-001
python scripts/product-structure interfaces path/to/product.json PART-001
```

## Workflow

1. Extract the product identity, root assembly, reusable part/assembly
   definitions, and parent-local occurrences from the request.
2. Assign stable engineering IDs. Put quantities on occurrences, not reusable
   definitions. Keep CAD paths relative to the definition file.
3. Define typed engineering interfaces before connections. Reference
   connections as `occurrence.interface`; do not replace interfaces with global
   coordinates.
4. Read `references/product-model.md` while authoring or evolving a definition.
   Read `references/interfaces.md` when modeling endpoints or connections.
5. Run `validate`. Fix every error before generating a tree or BOM.
6. Run `tree` for hierarchy review and `bom` for the deterministic EBOM. Use a
   machine-readable format when another tool consumes the result.
7. Hand CAD generation or geometry validation to `$cad`; this skill validates
   only that declared CAD files exist. Hand geometric constraints and degrees
   of freedom to a constraint-solving capability when one exists.

## Success and failure

Success requires a valid schema, one defined assembly root, globally unique
component IDs, positive integer quantities, an acyclic hierarchy, existing CAD
references, and resolvable compatible connection endpoints. The same validated
definition must produce byte-identical canonical output on repeated runs.

Treat a nonzero exit status as failure. Do not emit or interpret a BOM from an
invalid structure. Preserve diagnostics in automation; each contains a code,
JSON path, message, and suggested action.

## Boundaries

- This is an EBOM/product-definition skill, not a geometric mate solver, PLM,
  MBOM, procurement system, cost rollup, mass-property engine, or
  manufacturability certification tool.
- JSON is the canonical Phase 1 input and is also valid YAML 1.2. YAML output is
  available without adding a YAML runtime dependency.
- Read `references/bom.md` before consuming quantities outside this tool.
- Read `references/partcad.md` before proposing PartCAD interoperability.
- Read `references/architecture.md` for upstream extension points and rationale.
