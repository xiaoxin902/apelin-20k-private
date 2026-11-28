# Standalone Git push diagnostic patch

`apelin-0.4.10-git-push-diagnostics.patch` targets clean official Apelin
v0.4.10, commit `55582a621ddc40e7d7cff13c8339669135a984f6`. It is separate
from the 20k/persona/Antigravity chain. Its only build entry is the explicit
manual `.github/workflows/apelin-git-diagnostics.yml`; the Antigravity workflow
never selects it. It runs only when manually dispatched after publishing the source.
It does not change the installed host or make a previously discarded server
message recoverable. No push was made to exercise it.

## Implemented path

libgit2 `sideband_progress` (explicit byte length) → bounded in-memory
collector → `GitError.diagnostics` → `ApelinError.gitDiagnostics` → task
failure event / XPC error → `GitToolFailure.diagnostics` → JSON error text.

The safe JSON identifies `kind=gitPushFailure` and `operation=git_push`,
with message and typed diagnostics. The old SDK's `AgentToolResult` has no `isError` property. The tool throws a
`LocalizedError` whose description is the bounded JSON result; the existing
SDK AgentLoop catches it, creates `TextContent`, and marks the execution
`isError=true`. This is JSON **inside the error text**, not a new native
`details` field. Success, approval, force-push lease and cancellation behavior
are unchanged. Only actual `GIT_ENONFASTFORWARD` sets the comparison hint;
GH013 alone no longer implies the remote is ahead.

## Bounds and privacy

- Raw sideband: at most 64 KiB in memory; append uses callback length, not
  zero-termination. Split UTF-8 bytes are joined before decoding.
- On capture overflow, discard the entire incomplete final line. Invalid
  UTF-8 and lines over 8 KiB are omitted wholesale; no partial secret prefix
  is displayed. At most 256 safe message lines and 64 rejection entries.
- Rejection C strings are length-checked before allocation. Rejection fields
  have an 8 KiB combined bound and a 64 KiB capture budget.
- Both the safe diagnostics JSON and final error JSON are capped at 32 KiB
  after encoding. Whole entries are removed until valid JSON fits, with
  `truncated=true`; encoded JSON is never cut in the middle.
- Offered token/username are retained only in memory for exact, URL-encoded
  and JSON-escaped replacement. Header credentials, common token/password/key
  values, GitHub token forms, URL userinfo and URL query/fragment values are
  redacted before propagation. Lines containing ANSI escape/CSI controls are
  conservatively omitted, and unterminated sensitive quoted values redact
  their full tail. Rules, source paths, line numbers and resolve
  URL paths remain when within bounds. Arbitrary unknown free-text secrets
  cannot be exhaustively recognized; an unrecognized secret can still be
  included by a hostile remote. This patch is diagnostic minimization, not a
  claim that arbitrary server prose is safe to publish without review.
- Raw bytes are never logged, journaled, put in a Codable value or written
  to disk. Existing task/event logs may retain **only the sanitized result**.

## Independent cloud build

The manual workflow **Apelin Git diagnostics only (rootless)** accepts only
`mode=diagnostics-only` on the default branch. It checks out fixed official
v0.4.10 and applies exactly the standalone diagnostic patch. It does not run
the release planner, 20k/persona/Antigravity patches, fork pin helper or null
SDK lock. `ci/check_diagnostics_dependencies.py` verifies SHA-256 of the
original Agent manifest and both SDK lockfiles before and after builds; the
SDK stays `fdd68f4ac22d63ce4c68a77d3f66af33ded77bfc` from official v0.4.10.
Any input drift fails the build rather than rewriting or deleting locks.

It uses macos-latest, preserves the original 27.1 iPhoneOS SDK tier and
Apple Silicon requirement, runs the official harness/old-runtime checks,
then `make deb-rootless`. It prints installed Xcodes and gives an explicit
error if the selected SDK is insufficient; no compatible runner or successful
compile is claimed until the workflow actually runs.

After authorized commit/push, on GitHub mobile: **Actions → Apelin Git
diagnostics only (rootless) → Run workflow → main → mode: diagnostics-only**.
No tag or SDK SHA input is needed. The artifact is
`apelin-v0.4.10-git-diagnostics-only-rootless-<run id>-<attempt>` and contains
`wiki.qaq.apelin_0.4.10_iphoneos-arm64.deb`, BUILD-INFO.txt, SHA256SUMS and,
when produced, `Apelin_0.4.10_GitDiagnostics_dSYMs.zip`. The provenance labels
the mode and excluded feature patches. The package keeps the official ID:
installing it replaces that App, it cannot be installed beside it, and this
source/build task is not installation permission.

No dispatch, build, install, server rejection reproduction or push retry is
performed by preparing or pushing this source workflow.

## Checks

Generate from ignored fixtures:

```sh
python3 -B -m ci.generate_git_push_diagnostics
python3 -B -m ci.check_git_push_diagnostics Builds/antigravity/source \
  --patch apelin-0.4.10-git-push-diagnostics.patch
python3 -B -m unittest discover -s ci -p 'test_*.py'
```

The source-contract command was run against the clean baseline and failed
for missing sideband/structured propagation, then passed on the modified
fixture. It is a source wiring regression, **not a behavioral red/green
Swift test**. Exact patch preimages, hunks, postimages and reverse replay are
checked by the replay command.

Swift fixtures are in ApelinGitTests, ApelinProtocolTests,
ApelinEnvironmentTests, ApelinAgentWorkerTests and ApelinAgentTests; they
cover per-byte UTF-8, overflow/escaping, multiline/encoded credential echoes,
multiple refs, both failure paths, Codable compatibility, task/direct errors
and a FauxProvider AgentSession asserting JSON output with isError=true.
They have been written, not compiled or run: this device lacks Swift/Xcode.
`make check SHELL=bash` passed the 51-item checklist and stopped at missing
xcodebuild. `check-objc-data.py` and `check-persisted-reads.py` were run
separately. No libgit2 remote, real credential, network push or installed
host was used for a diagnostic fixture.

To validate on macOS/Xcode, run the corresponding package tests and official
harness, including XPC envelope tests. Installation or a fresh push to
observe a real server rejection requires separate explicit approval; neither
is authorized by permission to write this source patch.
