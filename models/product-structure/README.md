# Product-structure fixtures

`motor-drive-module/` is a deliberately small reference engineering product.
Its `.product.json` source defines one root assembly, a reusable bearing-support
subassembly, manufactured and COTS parts, occurrence quantities, revisions,
typed interfaces, connections, and relative CAD references.

Run from the repository root:

```bash
skills/product-structure/scripts/product-structure validate \
  models/product-structure/motor-drive-module/motor-drive-module.product.json
skills/product-structure/scripts/product-structure tree \
  models/product-structure/motor-drive-module/motor-drive-module.product.json
skills/product-structure/scripts/product-structure bom \
  models/product-structure/motor-drive-module/motor-drive-module.product.json
```

The CAD sources are simplified geometric envelopes for exercising artifact
traceability. They are not vendor-certified part models or manufacturing
claims.

Regenerate an explicit source with the CAD skill launcher, for example:

```bash
/tmp/text-to-cad-product-structure-venv/bin/python \
  skills/cad/scripts/gen \
  models/product-structure/motor-drive-module/cad/motor.step.py --write
```
