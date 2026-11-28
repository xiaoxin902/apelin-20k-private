"""Offline source/fixture contracts only; these do NOT execute Swift."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from ci.check_git_push_diagnostics import REQUIRED, check

ROOT = Path(__file__).resolve().parent.parent
PATCH = ROOT / 'apelin-0.4.10-git-push-diagnostics.patch'


class GitPushDiagnosticContractTests(unittest.TestCase):
    def test_unpatched_or_missing_error_chain_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'sideband_progress'):
                check(Path(directory))

    def test_checked_in_patch_contains_the_whole_error_chain(self):
        text = PATCH.read_text(encoding='utf-8')
        for name in REQUIRED:
            with self.subTest(path=name):
                self.assertIn(f'diff --git a/{name} b/{name}', text)
        for marker in (
            'maxCaptureBytes = 64 * 1024', 'maxLineBytes = 8 * 1024', 'maxOutputBytes = 32 * 1024',
            'testUTF8SplitAtEveryByte', 'testRawCapDropsEntireIncompleteSecretLine',
            'testJSONEscapingCountsTowardOutputLimit', 'agentLoopMarksTheStructuredPushFailureAsError',
            'testOldErrorAndStructuredErrorRoundTrips',
        ):
            self.assertIn(marker, text)
        additions = '\n'.join(line[1:] for line in text.splitlines() if line.startswith('+') and not line.startswith('+++'))
        self.assertNotIn('result.isError =', additions)  # No such field in the old SDK.
        self.assertNotIn('Data.write', additions)
        self.assertNotIn('NSLog(', additions)
        self.assertNotIn('fatalError(', additions)
        self.assertNotIn('git_push(', additions)

    def test_known_nonfastforward_service_fixtures_keep_the_no_force_invariant(self):
        text = PATCH.read_text(encoding='utf-8')
        for name in ('GitForcePushServiceTests.swift', 'GitRemoteTests.swift'):
            self.assertIn('ApelinEnvironmentTests/' + name, text)
        self.assertIn('+            XCTAssertEqual(GitService.apelinError($0).reason?.rawValue, "notFastForward", "never forced without a lease")', text)
        self.assertIn('the refused ordinary push must not change the remote branch', text)
        self.assertIn('+            XCTAssertEqual(GitService.apelinError(error).reason?.rawValue, "notFastForward")', text)
        self.assertIn('XCTAssertEqual(unknown.reason?.rawValue, "rejected")', text)
        self.assertIn('#expect(!failure.message.contains("compare the branches"))', text)

    def test_standalone_patch_is_not_activated_in_antigravity_workflow(self):
        workflow = (ROOT / '.github/workflows/apelin-rootless.yml').read_text()
        self.assertNotIn('git-push-diagnostics.patch', workflow)
        self.assertNotIn('git-push-diagnostics.patch', (ROOT / 'ci/plan.py').read_text())


if __name__ == '__main__':
    unittest.main()
