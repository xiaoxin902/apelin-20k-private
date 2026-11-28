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

It uses the dedicated xcode-27 image, preserves the original 27.1 iPhoneOS SDK tier and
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

## Observed environment failure (2026-11-28)

Run [46130012529](https://github.com/xiaoxin902/apelin-20k-private/actions/runs/46130012529)
at patch-repository commit `af0ca71b16a289a6b157f5b5f5daedebd83c9b38`
passed offline checks and the real `git apply --index` step, then failed
`Check actual Xcode and required SDK tier`. GitHub jobs/annotations confirm
harness, old-runtime, compile/package and artifact stages were all skipped.
This was an SDK prerequisite failure, not a Swift compilation failure.
Full runner logs and its actual /Applications listing were not read.

The current [official macOS 26 ARM image inventory](https://github.com/actions/runner-images/blob/main/images/macos/macos-26-arm64-Readme.md)
(image 20261123.0526.1 when inspected) lists Xcode 26.0.1–26.6 and iOS SDKs
only through 26.5. It does not list a hidden installed Xcode 27.1.
The separate [official xcode-27 ARM image inventory](https://github.com/actions/runner-images/blob/main/images/macos/xcode-27-arm64-Readme.md)
(image 20261123.0387.2 when inspected) explicitly lists Xcode 27.1 / iOS SDK
27.1 and Xcode 27.2 / SDK 27.2. Its listed availability is evidence for a
possible runner change, not proof that a job in this repository can run or
compile successfully. Following approval, the diagnostic workflow now targets
that dedicated xcode-27 label instead of macos-latest; real SDK probes and
upstream checks remain required before any compile.

The fixed upstream Makefile declares 27.1 as a link-SDK policy for iPhone Duo
edge-to-edge layout, separately from the iOS 16 deployment floor; `_package`
also reads the linked SDK from the resulting binary. No specific mandatory
27.1-only API was established by the targeted source scan. Local package
manifests require Swift tools up to 6.1; that is distinct from the SDK tier.
Removing just the early guard would not satisfy the packaging policy.

The preflight in `ci/select_diagnostic_xcode.py` probes
all actual installed Xcodes with their own DEVELOPER_DIR and queries real
iPhoneOS/Simulator SDK versions, emits a notice per Xcode, then selects a
qualifying installation or fails clearly. It reads the tier from upstream,
never changes xcode-select globally, downloads nothing and never fakes a
version. A specified XCODE_DIR must qualify; it is not silently ignored.
Tests use synthetic probe results, not an actual macOS runner. This selector
cannot conjure SDK 27.1 on an image that lacks it. The runner change and probe
logic still need a fresh manual GitHub run; no build success is inferred from
the official inventory or the mocked tests.

## Harness failure on Xcode 27 (2026-11-28)

Run [46131293160](https://github.com/xiaoxin902/apelin-20k-private/actions/runs/46131293160)
at `63680d8a4939899d965193294875fbfeabf947ed` passed SDK selection,
upstream SDK tier and translations. Notices explicitly listed real iOS and
Simulator SDKs 27.1 and 27.2. The official harness then failed; old-runtime,
rootless package and artifact steps were skipped. Available annotations
contain only exit code 2, not the failing XCTest assertion. The screenshot
reported ApelinEnvironmentTests failure, which is not enough to identify
which test or root cause. Full logs were not read through the API.

The wrapper `ci/run_diagnostic_harness.py` runs the same complete
make harness target, prints bounded sanitized lines and adds up to 20
failure-evidence annotations while returning the actual process exit code.
It creates no raw log artifact and does not skip or filter test targets.
Synthetic subprocess tests verify code 2 stays code 2 and successful runs
stay successful. A fresh cloud run is still required to verify this wrapper
against the complete official harness.
The complete Actions log subsequently supplied to the parent conversation
identified exactly two XCTest failures among 223 ApelinEnvironmentTests:
`GitForcePushServiceTests.testAForcedPushOverwritesTheBranchAndSaysWhatItReplaced`
and `GitRemoteTests.testFetchPullAndPushThroughTheService`. Both expected
`rejected` but received `notFastForward`. The parent conversation also verified these actual cloud passes in that
complete log: all 11 GitRemoteDiagnosticTests methods, the complete
ApelinGitTests.xctest suite, GitPushDiagnosticsWireTests' old/structured
round-trip test, and GitPushDiagnosticMappingTests' failure-kind mapping
test. Thus the diagnostic Git/protocol/mapping code did compile and those
fixtures executed successfully on this run. This is not evidence that all
Agent backend/tool fixtures ran: the harness stopped in ApelinEnvironmentTests
before later package stages. Earlier statements that all diagnostic Swift
tests were unexecuted describe only the pre-CI state.

The source fixtures create truly
diverged local branches, so the diagnostic patch's explicit libgit2
non-fast-forward classification is appropriate; the two old expectations
were not adapted. The local fix updates only those expectations and adds an
assertion that the refused ordinary push left the remote branch unchanged.
The subsequent lease-only forced push assertions remain intact. The GH013
mapping test still requires `rejected`, and its backend fixture prohibits
both an assumed remote-ahead statement and a branch-comparison hint.

Caller review found `ApelinError.Reason` is open-ended, not an exhaustive
new enum case; GitService maps the explicit libgit2 signal and GitFailure
recognizes it. No UI Git reason switch or automatic force behavior was
found in the targeted search. This is static compatibility evidence, not a
complete caller audit. The two Swift fixtures must pass in a fresh CI run;
local source/patch checks cannot execute XCTest on this device.

No further screenshot is required to explain those two failures. No failing
target is disabled to manufacture a package.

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
