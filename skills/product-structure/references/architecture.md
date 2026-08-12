# Upstream architecture audit

Audited against the vendored source and current upstream `develop` on
2026-08-12. Repository code and contributor guidance take precedence over this
summary.

## Repository and contribution model

- `skills/` is the published product. Each skill owns instructions,
  references, scripts, runtime dependencies, and a provider-facing
  `agents/openai.yaml` when useful.
- A skill must run without importing repository-root or sibling-skill code.
  Reusable runtime code belongs in a package and is bundled into consumers only
  when more than one skill truly needs it.
- Root `tests/python/skills/<skill>/` owns Python skill tests. The runner uses
  `unittest` and adds the matching skill's `scripts/` directory to `PYTHONPATH`.
- `models/` owns durable engineering fixtures. Source remains normal Git;
  generated CAD/mesh outputs use Git LFS. `.product.json` is the narrow source
  suffix introduced by this capability.
- `develop` is the editable symlink layout and PR target. `main` is a generated
  publish branch. Release versions are not changed on feature branches.
- CI checks development symlinks, generated-bundle freshness, production
  bundle layout, documentation, JavaScript, Python, global policy, and canonical
  release metadata.

## Existing capability matrix

| Area | Existing owner and behavior | Product-structure decision |
| --- | --- | --- |
| Parametric modeling | `$cad` authors source-controlled build123d Python with named parameters and `gen_step()`. | Reuse; store paths only. |
| build123d / OCCT | build123d is primary BREP authoring and uses OCP/OCCT underneath; `cadgen` wraps artifact operations. | Do not add another OCCT or CadQuery layer. |
| STEP | `$cad` generates/inspects STEP and treats it as the primary CAD artifact. | Validate declared path existence; do not parse geometry. |
| STL / 3MF / GLB | `$cad` creates secondary exports and Viewer sidecars; reusable handling is in `cadgen`/`cadjs`. | Accept named CAD paths without owning export logic. |
| DXF | `$dxf` owns generated 2D drawings and deterministic ezdxf validation. | Reference only when declared. |
| Assemblies | `$cad` and `cadgen` build labeled compounds and nested functional modules. | Own logical definitions/occurrences before geometry. |
| Mating and joints | build123d joints and named frames author static placement; CAD inspection checks alignment. | Own typed endpoints/connections, not placement or DOF. |
| Collision | URDF/SRDF/MoveIt and viewer paths expose collision-related robot semantics; no general product collision certification exists. | Defer to constraints/verification phases. |
| Rendering and review | `$cad-viewer`/Viewer render STEP, mesh, DXF, URDF, SRDF, and SDF; snapshot tooling provides review media. | No viewer dependency for tree/BOM commands. |
| Geometry inspection | `$cad` provides refs, facts, planes, topology, measure, frame, align/diff workflows. | Hand off geometry facts; never infer them from metadata. |
| Geometry validation | `$cad` checks STEP generation, solid structure, bounds, labels, and targeted dimensions. | File existence only, explicitly documented. |
| URDF | `$urdf` owns robot links, joints, limits, inertials, visuals, collisions, and mesh references. | A future adapter may map product components; no duplication. |
| SRDF | `$srdf` owns MoveIt planning groups, poses, end effectors, passive joints, and disabled collisions. | Out of Phase 1. |
| SDF | `$sdf` owns simulator models/worlds, frames, inertials, sensors, plugins, and validation. | Out of Phase 1. |
| G-code | `$gcode` orchestrates real slicer CLIs and validates printer-oriented output. | Out of Phase 1. |
| Fabrication | `$sendcutsend`, `$gcode`, and `$bambu-labs` own scoped vendor/slicer/printer flows. | EBOM classification is not DFM or MBOM evidence. |
| Sourcing | `$step-parts` searches and downloads canonical off-the-shelf STEP parts with checksums. | `cots` identifies class only; no procurement duplication. |
| Repair/regeneration | `$cad` requires source edits, explicit regeneration, deterministic reinspection, and visual review. | Product definitions are authoritative source; BOMs are derived. |
| External CLIs | Skills wrap external applications narrowly and degrade explicitly when unavailable. | Core product CLI uses only Python standard library. |
| Packaging | Repo-root provider manifests publish every directory containing `SKILL.md`; install scripts discover skills dynamically. | Adding this directory is sufficient; no version bump. |

## Missing engineering layer

The existing CAD assembly is a geometric output and URDF/SDF structures are
robot/simulator descriptions. None owns all of:

- stable product, part, and assembly identities independent of file paths;
- definition-versus-occurrence semantics and occurrence quantities;
- reusable nested assemblies with multiplicative quantity rollup;
- a deterministic hierarchical EBOM in text, JSON, YAML, and CSV;
- direct where-used queries;
- typed, pre-geometric component interfaces and occurrence endpoint links;
- structural validation of cycles, broken references, revision expectations,
  CAD provenance paths, and dangling/incompatible interface connections.

## Extension point and boundary

`skills/product-structure` is a self-contained upstream-shaped skill. It reads
one `.product.json` engineering source and emits derived reports. It calls no
sibling skill and imports no heavyweight CAD backend.

```text
natural-language requirement
        ↓ agent applies $product-structure
.product.json engineering source
        ↓ deterministic CLI
validate ─ tree ─ hierarchical EBOM ─ where-used ─ interfaces
        ↓                          ↓
CAD source / STEP paths        future adapters
        ↓                  constraints / requirements / PLM
$cad geometry pipeline
```

Connections prove only logical endpoint existence and matching type strings.
Source-level mates, transforms, dimensional compatibility, degrees of freedom,
collision, and solver-backed verification remain downstream responsibilities.

## PartCAD adapter boundary

PartCAD is relevant and Apache-2.0 compatible, but its broad runtime is not
required for Phase 1. A later optional adapter can map package objects, ASSY
links, interfaces/ports, and CAD declarations after pinned-version round-trip
fixtures prove identity, hierarchy, quantities, paths, and connections. See
`partcad.md`.

## Compatibility assessment

The capability is additive. It changes no existing schema, CAD command,
artifact parser, package API, viewer state, robot format, or release version.
Its only shared-policy change is permitting the specific `.product.json`
authoritative source suffix under `models/`; generic JSON remains prohibited.
