# Engineering interfaces

An interface is a typed endpoint declared by a part or assembly:

```json
"interfaces": {
  "output_shaft": {
    "type": "rotary_shaft",
    "diameter": "8 mm",
    "axis": "Z"
  }
}
```

Only `type` is required. Axis, nominal size, standard, gender, datum, and other
engineering properties may be added without changing the core model.

Connections live on the parent assembly and identify parent-local occurrences:

```json
"connections": [
  {"from": "motor.output_shaft", "to": "shaft.input_shaft"}
]
```

Validation proves that both occurrences and both interfaces exist and that the
interface type strings match. It does not prove dimensional compatibility,
orientation, fit, tolerance, remaining degrees of freedom, or physical mating.
Those checks belong to CAD inspection and the later constraint graph.

Use stable semantic types such as `rotary_shaft`, `cylindrical_mount`,
`planar_mount`, or a documented project-specific type. Do not encode global XYZ
placement as the interface identity.
