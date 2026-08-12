# Product model

## Schema version 1

The canonical input is UTF-8 JSON:

```json
{
  "schema_version": 1,
  "product": {"id": "SYS-000", "name": "System", "revision": "A"},
  "root": "ASM-001",
  "parts": [
    {
      "id": "PART-001",
      "name": "Shaft",
      "revision": "A",
      "classification": "manufactured",
      "cad": {"source": "cad/shaft.py", "step": "cad/shaft.step"},
      "interfaces": {"output": {"type": "rotary_shaft", "axis": "Z"}}
    }
  ],
  "assemblies": [
    {
      "id": "ASM-001",
      "name": "Drive",
      "revision": "A",
      "components": [
        {"name": "shaft", "ref": "PART-001", "quantity": 1, "revision": "A"}
      ],
      "connections": []
    }
  ]
}
```

## Rules

- Component IDs are unique across `parts` and `assemblies`.
- `root` names one assembly. Other assemblies may be reusable subassemblies.
- A component definition describes identity; an occurrence in `components`
  describes use by one parent.
- `quantity` defaults to 1 and must be a positive integer.
- `name` defaults to `ref` when omitted, but explicit unique occurrence names
  are recommended and required for unambiguous connections.
- An occurrence `revision`, when present, must equal the referenced definition's
  revision.
- Part classification is `manufactured`, `cots`, or `reference`.
- `cad` is either one path or an object of named paths. Every declared path is
  resolved relative to the product definition and must exist.
- Unknown additive metadata is preserved in the source but is not interpreted
  by schema version 1.

The reference fixture is
`models/product-structure/motor-drive-module/motor-drive-module.product.json`.
