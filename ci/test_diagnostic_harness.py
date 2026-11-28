"""Exercise failure annotation wrapper with synthetic local subprocesses."""
import contextlib
import io
import sys
import unittest
from unittest.mock import patch
from ci.run_diagnostic_harness import run, safe


class DiagnosticHarnessWrapperTests(unittest.TestCase):
    def test_nonzero_exit_is_preserved_and_assertion_is_annotated(self):
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture):
            code = run([sys.executable, '-c', 'import sys; print("Tests/File.swift:12: error: expected true"); sys.exit(2)'])
        self.assertEqual(code, 2)
        self.assertIn('::error title=Harness failure evidence::Tests/File.swift:12: error: expected true', capture.getvalue())

    def test_success_does_not_get_failure_annotation(self):
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture):
            code = run([sys.executable, '-c', 'print("tests passed")'])
        self.assertEqual(code, 0)
        self.assertNotIn('::error', capture.getvalue())

    def test_secrets_and_url_values_are_removed(self):
        with patch.dict('os.environ', {'GH_TOKEN': 'fixture-secret'}):
            text = safe('error: fixture-secret https://user:pass@example.invalid/rule?token=private#secret')
        self.assertNotIn('fixture-secret', text)
        self.assertNotIn('user:pass', text)
        self.assertNotIn('private', text)
        self.assertIn('/rule', text)

    def test_oversized_line_is_omitted_not_partially_printed(self):
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture):
            code = run([sys.executable, '-c', 'import sys; print("private"*1000); print("Test failed"); sys.exit(1)'])
        self.assertEqual(code, 1)
        self.assertNotIn('private', capture.getvalue())
        self.assertIn('Test failed', capture.getvalue())


if __name__ == '__main__':
    unittest.main()
