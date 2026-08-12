# Hierarchical EBOM

The BOM contains one row per occurrence path, including the root assembly.

- `quantity` is the count in the immediate parent.
- `extended_quantity` is the product of quantities along that occurrence path.
- Repeated uses of the same component remain separate hierarchical rows.
- Rows are emitted in deterministic source occurrence order; fields and
  serialization are stable.

This is an engineering BOM, not a manufacturing BOM. It does not flatten
alternate occurrences, choose suppliers, calculate cost or mass, account for
scrap, or infer manufacturing operations.

Use JSON for lossless machine interchange. YAML contains the same canonical
rows. CSV is a fixed-column projection suitable for spreadsheets. Text is for
human review.
