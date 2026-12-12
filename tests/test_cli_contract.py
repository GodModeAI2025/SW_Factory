"""Contract checks use the installed Herdr binary without opening a session."""

import shutil
import unittest

import herdr_link


class InstalledCLI(unittest.TestCase):
    @unittest.skipUnless(shutil.which("herdr"), "Herdr optional")
    def test_installed_herdr_has_the_acknowledgements_we_consume(self):
        self.assertTrue(hasattr(herdr_link, "protocol"), "Offline-Schemaprüfung fehlt")
        self.assertIsInstance(herdr_link.protocol(), int)

    def test_reject_schema_without_pane_data(self):
        self.assertTrue(hasattr(herdr_link, "check_schema"), "Schutz gegen Schemaänderungen fehlt")
        with self.assertRaises(RuntimeError):
            herdr_link.check_schema({"protocol": 22, "schemas": {}})

    @unittest.skipUnless(shutil.which("herdr"), "Herdr optional")
    def test_controller_cannot_start_without_known_readback(self):
        import json
        import subprocess

        schema = json.loads(subprocess.check_output(["herdr", "api", "schema", "--json"], timeout=10))
        del schema["schemas"]["success_response"]["$defs"]["PaneReadResult"]["properties"]["text"]
        with self.assertRaises(RuntimeError):
            herdr_link.check_schema(schema)
