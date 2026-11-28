"""Source-contract/patch replay checks, NOT Swift execution or a push test.

python3 -B ci/check_git_push_diagnostics.py SOURCE [--patch PATCH]
Without --patch the current source is checked (the unpatched baseline fails).
"""
import argparse
from pathlib import Path
from ci.check_patch_chain import DIFF, replay

REQUIRED = {
    'Packages/ApelinKit/Sources/ApelinGit/GitCredentials.swift': ['callbacks.sideband_progress', 'remoteDiagnostic.append', 'rememberSecret'],
    'Packages/ApelinKit/Sources/ApelinGit/GitSync.swift': ['callbacks.pushFailure', 'callbacks.rejectionFailure'],
    'Packages/ApelinKit/Sources/ApelinGit/GitError.swift': ['diagnostics: GitPushDiagnostics?'],
    'Packages/ApelinKit/Sources/ApelinProtocol/Envelope.swift': ['gitDiagnostics: GitPushDiagnostics?'],
    'Packages/ApelinKit/Sources/ApelinEnvironment/EnvironmentWorker.swift': ['payload["gitDiagnostics"]'],
    'Packages/ApelinAgent/Sources/ApelinAgentWorker/ChannelHostBackend.swift': ['gitDiagnostics', 'decode(GitPushDiagnostics.self)'],
    'Packages/ApelinAgent/Sources/ApelinAgent/Backend/HostGitTypes.swift': ['diagnostics: GitPushDiagnostics?'],
    'Packages/ApelinAgent/Sources/ApelinAgent/Tools/ToolRunner.swift': ['GitPushDiagnosticFailure'],
    'Packages/ApelinAgent/Sources/ApelinAgent/Tools/GitPushDiagnosticFailure.swift': ['LocalizedError', 'JSONCoding.encode(result)'],
    'Shared/Protocol/XPCEnvelope.swift': ['error.gitDiagnostics', 'gitDiagnostics:'],
}


def check(source, patch=None):
    names = set(REQUIRED)
    if patch:
        names |= set(DIFF.findall(patch.read_text(encoding='utf-8')))
    before = {name: (source / name).read_bytes() if (source / name).is_file() else None for name in names}
    after = replay(patch, before) if patch else before
    if patch and replay(patch, after, reverse=True) != before:
        raise ValueError('diagnostic patch rollback changed the baseline')
    missing = []
    for name, markers in REQUIRED.items():
        text = (after.get(name) or b'').decode('utf-8')
        missing += [f'{name}: missing {marker}' for marker in markers if marker not in text]
    if missing:
        raise ValueError('\n'.join(missing))
    print('Diagnostic source contracts' + (', exact patch replay and rollback' if patch else '') + ' verified; Swift NOT executed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--patch', type=Path)
    args = parser.parse_args()
    check(args.source, args.patch)
