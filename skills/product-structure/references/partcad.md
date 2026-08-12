# PartCAD interoperability assessment

PartCAD is an Apache-2.0 package manager and digital-thread platform for
physical products. Its package model, ASSY YAML, interface implementations,
ports, and interface-based connections are relevant to this skill.

Phase 1 does not require PartCAD. Its current runtime includes a broad OCCT,
build123d, configuration, network, AI, and container dependency surface. Tree,
validation, and BOM operations must remain lightweight and work when PartCAD is
absent.

Future interoperability should be an explicit adapter that maps:

- product-structure definitions to PartCAD package objects;
- part/assembly IDs to PartCAD object IDs;
- occurrences to ASSY links;
- typed interfaces to PartCAD interfaces/ports;
- CAD paths to PartCAD part declarations.

Do not claim round-trip compatibility until adapter fixtures prove identity,
quantity, nested hierarchy, interface, and path preservation against a pinned
PartCAD version.

Sources:

- https://github.com/PartCAD/partcad
- https://partcad.readthedocs.io/en/latest/configuration.html
- https://partcad.readthedocs.io/en/latest/assy.html
- https://partcad.readthedocs.io/en/latest/design.html
