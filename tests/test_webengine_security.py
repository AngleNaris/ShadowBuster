"""Regression guards for Qt WebEngine sandbox and local-content isolation."""
import ast
from pathlib import Path
import unittest


MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"


class WebEngineSecurityTests(unittest.TestCase):
    def test_main_does_not_disable_webengine_sandbox(self):
        source = MAIN_PY.read_text(encoding="utf-8")
        self.assertNotIn("QTWEBENGINE_DISABLE_SANDBOX", source)
        self.assertNotIn("--no-sandbox", source)
        self.assertNotIn("--disable-sandbox", source)

    def test_main_disables_local_content_remote_urls(self):
        source = MAIN_PY.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(MAIN_PY))
        matched = []
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "setAttribute"
                and len(node.args) >= 2
                and isinstance(node.args[0], ast.Attribute)
                and node.args[0].attr == "LocalContentCanAccessRemoteUrls"
            ):
                matched.append(node.args[1])

        self.assertEqual(len(matched), 1)
        self.assertIsInstance(matched[0], ast.Constant)
        self.assertIs(matched[0].value, False)


if __name__ == "__main__":
    unittest.main()
