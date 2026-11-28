"""Offline diagnostics-only isolation and dependency integrity tests."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from ci.check_diagnostics_dependencies import FILES, check


def run_blocks(text):
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = re.fullmatch(r'( *)run: \|', line)
        if not match:
            continue
        indent = len(match[1])
        block = []
        for following in lines[index + 1:]:
            if following.strip() and len(following) - len(following.lstrip()) <= indent:
                break
            block.append(following[indent + 2:])
        yield '\n'.join(block) + '\n'


ROOT = Path(__file__).resolve().parent.parent
FLOW = ROOT / '.github/workflows/apelin-git-diagnostics.yml'


class DiagnosticsOnlyWorkflowTests(unittest.TestCase):
    def test_explicit_manual_mode_and_fixed_official_source(self):
        text = FLOW.read_text()
        for expected in ('workflow_dispatch:', 'default: diagnostics-only', 'runs-on: xcode-27',
                         '55582a621ddc40e7d7cff13c8339669135a984f6',
                         'fdd68f4ac22d63ce4c68a77d3f66af33ded77bfc',
                         'apelin-0.4.10-git-push-diagnostics.patch',
                         'check_diagnostics_dependencies.py .', 'run_diagnostic_harness.py', 'make old-runtime',
                         'make deb-rootless', 'make sdk-tier', 'if-no-files-found: error',
                         'apelin-v0.4.10-git-diagnostics-only-rootless-', 'SHA256SUMS'):
            self.assertIn(expected, text)
        for forbidden in ('schedule:', 'push:', 'sdk_lock.py', 'antigravity-sdk-lock.json',
                          'instructions-20k.patch', 'ai-persona.patch', '-antigravity.patch',
                          'gh workflow run', 'make install'):
            self.assertNotIn(forbidden, text)
        self.assertIn('"$REQUESTED_MODE" == diagnostics-only', text)
        self.assertIn('"$GITHUB_REF" == "refs/heads/$branch"', text)
        self.assertEqual(text.count('python3 -B ../patches/ci/check_diagnostics_dependencies.py .'), 2)

    @unittest.skipUnless(shutil.which('bash'), 'bash required')
    def test_all_diagnostic_shell_blocks_parse(self):
        blocks = list(run_blocks(FLOW.read_text()))
        self.assertGreater(len(blocks), 5)
        for block in blocks:
            result = subprocess.run(['bash', '-n'], input=block, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_or_altered_dependency_inputs_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                check(Path(directory))
            first = next(iter(FILES))
            path = Path(directory) / first
            path.parent.mkdir(parents=True)
            path.write_text('different manifest')
            with self.assertRaisesRegex(ValueError, 'drifted'):
                check(Path(directory))


if __name__ == '__main__':
    unittest.main()
