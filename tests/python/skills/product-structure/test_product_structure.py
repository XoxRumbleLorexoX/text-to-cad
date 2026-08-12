from __future__ import annotations

import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from tests.python.support.paths import add_repo_path, repo_path

add_repo_path("skills/product-structure/scripts")

from product_structure.cli import main
from product_structure.core import bom_rows, load_document, validate_document


REFERENCE_DEFINITION = repo_path(
    "models",
    "product-structure",
    "motor-drive-module",
    "motor-drive-module.product.json",
)


def valid_document() -> dict:
    return {
        "schema_version": 1,
        "product": {"id": "TEST-000", "name": "Test Drive", "revision": "A"},
        "root": "ASM-ROOT",
        "parts": [
            {
                "id": "PART-MOTOR",
                "name": "Motor",
                "revision": "A",
                "classification": "cots",
                "cad": {"step": "motor.step"},
                "interfaces": {"shaft": {"type": "rotary_shaft", "axis": "Z"}},
            },
            {
                "id": "PART-ROTOR",
                "name": "Rotor",
                "revision": "A",
                "classification": "manufactured",
                "interfaces": {"shaft": {"type": "rotary_shaft", "axis": "Z"}},
            },
            {
                "id": "PART-BEARING",
                "name": "Bearing",
                "revision": "A",
                "classification": "cots",
                "interfaces": {"bore": {"type": "rotary_shaft", "axis": "Z"}},
            },
        ],
        "assemblies": [
            {
                "id": "ASM-SUPPORT",
                "name": "Bearing Support",
                "revision": "A",
                "components": [
                    {"name": "bearings", "ref": "PART-BEARING", "quantity": 2, "revision": "A"}
                ],
                "connections": [],
            },
            {
                "id": "ASM-ROOT",
                "name": "Drive Assembly",
                "revision": "A",
                "components": [
                    {"name": "motor", "ref": "PART-MOTOR", "quantity": 1, "revision": "A"},
                    {"name": "rotor", "ref": "PART-ROTOR", "quantity": 1, "revision": "A"},
                    {"name": "supports", "ref": "ASM-SUPPORT", "quantity": 2, "revision": "A"},
                ],
                "connections": [{"from": "motor.shaft", "to": "rotor.shaft"}],
            },
        ],
    }


class ProductStructureTests(unittest.TestCase):
    def write_document(self, root: Path, document: dict) -> Path:
        path = root / "product.product.json"
        path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        return path

    def validate(self, document: dict) -> list:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "motor.step").write_text("STEP fixture\n", encoding="utf-8")
            path = self.write_document(root, document)
            return validate_document(document, path)

    def run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_valid_nested_assembly_multiplies_exact_quantities(self) -> None:
        document = valid_document()
        self.assertEqual(self.validate(document), [])
        quantities = {
            (row["id"], row["path"]): row["extended_quantity"]
            for row in bom_rows(document)
        }
        self.assertEqual(quantities[("PART-MOTOR", "ASM-ROOT/motor")], 1)
        self.assertEqual(quantities[("PART-ROTOR", "ASM-ROOT/rotor")], 1)
        self.assertEqual(quantities[("PART-BEARING", "ASM-ROOT/supports/bearings")], 4)

    def test_reference_engineering_assembly_is_valid(self) -> None:
        document, definition_path = load_document(REFERENCE_DEFINITION)
        self.assertEqual(validate_document(document, definition_path), [])

    def test_undefined_component_reference_fails_actionably(self) -> None:
        document = valid_document()
        document["assemblies"][1]["components"][1]["ref"] = "PART-MISSING"
        matching = [item for item in self.validate(document) if item.code == "undefined_reference"]
        self.assertEqual(len(matching), 1)
        self.assertIn("PART-MISSING", matching[0].message)
        self.assertIn("Define", matching[0].suggestion)

    def test_circular_dependency_fails_with_cycle_path(self) -> None:
        document = valid_document()
        document["assemblies"][0]["components"].append(
            {"name": "root_again", "ref": "ASM-ROOT", "quantity": 1, "revision": "A"}
        )
        matching = [item for item in self.validate(document) if item.code == "cyclic_product_structure"]
        self.assertEqual(len(matching), 1)
        self.assertIn("ASM-ROOT -> ASM-SUPPORT -> ASM-ROOT", matching[0].message)

    def test_missing_cad_reference_fails(self) -> None:
        document = valid_document()
        document["parts"][0]["cad"]["step"] = "missing.step"
        matching = [item for item in self.validate(document) if item.code == "missing_cad"]
        self.assertEqual(len(matching), 1)
        self.assertEqual(matching[0].path, "parts[0].cad.step")

    def test_duplicate_ids_and_invalid_quantities_fail(self) -> None:
        document = valid_document()
        document["parts"][2]["id"] = "PART-ROTOR"
        document["assemblies"][1]["components"][0]["quantity"] = 0
        codes = {item.code for item in self.validate(document)}
        self.assertIn("duplicate_id", codes)
        self.assertIn("invalid_quantity", codes)

    def test_dangling_and_incompatible_interfaces_fail(self) -> None:
        dangling = valid_document()
        dangling["assemblies"][1]["connections"][0]["to"] = "rotor.missing"
        self.assertIn("dangling_interface", {item.code for item in self.validate(dangling)})

        incompatible = valid_document()
        incompatible["parts"][1]["interfaces"]["shaft"]["type"] = "planar_mount"
        self.assertIn("incompatible_interfaces", {item.code for item in self.validate(incompatible)})

    def test_revision_mismatch_and_malformed_schema_fail(self) -> None:
        document = valid_document()
        document["schema_version"] = 99
        document["assemblies"][1]["components"][0]["revision"] = "B"
        codes = {item.code for item in self.validate(document)}
        self.assertIn("unsupported_schema_version", codes)
        self.assertIn("revision_mismatch", codes)

    def test_identical_definition_produces_identical_all_format_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "motor.step").write_text("STEP fixture\n", encoding="utf-8")
            path = self.write_document(root, valid_document())
            for command, formats in (
                ("tree", ("text", "json")),
                ("bom", ("text", "json", "yaml", "csv")),
            ):
                for output_format in formats:
                    with self.subTest(command=command, output_format=output_format):
                        argv = [command, str(path), "--format", output_format]
                        first = self.run_cli(argv)
                        second = self.run_cli(argv)
                        self.assertEqual(first, second)
                        self.assertEqual(first[0], 0)
                        self.assertEqual(first[2], "")

    def test_json_yaml_and_csv_bom_outputs_are_machine_readable(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "motor.step").write_text("STEP fixture\n", encoding="utf-8")
            path = self.write_document(root, valid_document())

            json_result = self.run_cli(["bom", str(path), "--format", "json"])
            payload = json.loads(json_result[1])
            self.assertEqual(payload["schema_version"], 1)
            self.assertEqual(payload["rows"][-1]["extended_quantity"], 4)

            yaml_result = self.run_cli(["bom", str(path), "--format", "yaml"])
            self.assertIn("schema_version: 1\n", yaml_result[1])
            self.assertIn("extended_quantity: 4\n", yaml_result[1])

            csv_result = self.run_cli(["bom", str(path), "--format", "csv"])
            csv_rows = list(csv.DictReader(io.StringIO(csv_result[1])))
            self.assertEqual(csv_rows[-1]["extended_quantity"], "4")

    def test_cli_validation_exit_status_and_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            document = valid_document()
            document["assemblies"][1]["components"][0]["ref"] = "UNDEFINED"
            path = self.write_document(root, document)
            code, stdout, stderr = self.run_cli(["validate", str(path), "--format", "json"])
            self.assertEqual(code, 1)
            self.assertEqual(stderr, "")
            payload = json.loads(stdout)
            self.assertFalse(payload["ok"])
            self.assertIn("undefined_reference", {item["code"] for item in payload["diagnostics"]})

    def test_where_used_and_interfaces_queries_are_stable(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "motor.step").write_text("STEP fixture\n", encoding="utf-8")
            path = self.write_document(root, valid_document())
            code, output, _ = self.run_cli(["where-used", str(path), "PART-BEARING", "--format", "json"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(output)["where_used"][0]["quantity"], 2)

            code, output, _ = self.run_cli(["interfaces", str(path), "PART-MOTOR", "--format", "json"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(output)["interfaces"][0]["name"], "shaft")


if __name__ == "__main__":
    unittest.main()
