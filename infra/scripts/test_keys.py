"""Executar com python3 infra/scripts/test_keys.py. Só usa diretórios temporários."""
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from init_env import API_KEYS, DB_KEYS, ROOT, prepare, read_private, validate


class LocalSecrets(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        old = os.umask(0o077)
        self.addCleanup(os.umask, old)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.db = self.root / ".env"
        self.api = self.root / "services/api-python/.env"
        self.api.parent.mkdir(parents=True)
        prepare(self.root)

    def test_new_and_existing(self):
        for p in (self.db, self.api):
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
        before = self.api.read_bytes()
        prepare(self.root)
        self.assertTrue(before == self.api.read_bytes())
        self.assertEqual(read_private(self.api)[0]["DNS_ADMIN_EMAILS"], "")

    def test_reject_bad_secrets(self):
        for path, names in [(self.api, API_KEYS), (self.db, DB_KEYS)]:
            original = path.read_text()
            values = read_private(path)[0]
            for name in names:
                for value in ("", "CHANGE_ME", "short", "0" * 64, "!" * 44):
                    with self.subTest(name=name, length=len(value)):
                        bad = original.replace(values[name], value)
                        path.write_text(bad)
                        with self.assertRaises(ValueError) as err:
                            prepare(self.root)
                        if value:
                            self.assertNotIn(value, str(err.exception))
                        self.assertTrue(path.read_text() == bad)
            path.write_text(original)

    def test_missing_duplicate_reused(self):
        values = read_private(self.api)[0]
        with self.assertRaises(ValueError):
            validate({})
        values["SECRET_KEY"] = values["SESSION_JWT_SECRET"]
        with self.assertRaises(ValueError):
            validate(values)
        with self.api.open("a") as out:
            out.write("SECRET_KEY=CHANGE_ME\n")
        with self.assertRaises(ValueError):
            prepare(self.root)

    def test_permissions_links_and_partial(self):
        self.api.chmod(0o644)
        with self.assertRaises(ValueError):
            prepare(self.root)
        self.api.unlink()
        with self.assertRaises(ValueError):
            prepare(self.root)
        self.api.symlink_to(self.db)
        with self.assertRaises(ValueError):
            prepare(self.root)

    def test_cancel_and_rotate(self):
        db = self.db.read_bytes()
        original = self.api.read_bytes()
        old = read_private(self.api)[0]
        with patch("builtins.input", return_value="cancelar"), self.assertRaises(ValueError):
            prepare(self.root, True)
        self.assertTrue(original == self.api.read_bytes())
        with patch("builtins.input", return_value="RODAR"):
            prepare(self.root, True)
        new = read_private(self.api)[0]
        validate(new)
        self.assertTrue(all(new[k] != old[k] for k in API_KEYS))
        self.assertTrue(all(new[k] == old[k] for k in old if k not in API_KEYS))
        self.assertTrue(db == self.db.read_bytes())

    def test_api_refuses_invalid_configuration(self):
        values = read_private(self.api)[0]
        values["SESSION_ENC_KEY"] = "CHANGE_ME"
        result = subprocess.run([sys.executable, "-c", "import src.app.main"],
                                cwd=ROOT / "services/api-python", env=values,
                                capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"ValueError: SESSION_ENC_KEY", result.stderr)
        self.assertNotIn(b"CHANGE_ME", result.stderr)


if __name__ == "__main__":
    unittest.main()
