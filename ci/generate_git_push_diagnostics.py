"""Generate a standalone diagnostics patch from a clean v0.4.10 snapshot.

No Git metadata, package or installed host is modified. The independent patch
is not added to the Antigravity workflow or its cache key.
"""
import difflib
from pathlib import Path
from ci.check_patch_chain import blob

ROOT = Path(__file__).resolve().parent.parent


def main():
    source = ROOT / 'Builds/antigravity/source'
    work = ROOT / 'Builds/git-diagnostics/work'
    if not source.is_dir() or not work.is_dir():
        raise ValueError('clean source and independent diagnostic work fixtures are required')
    names = {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}
    names |= {p.relative_to(work).as_posix() for p in work.rglob('*') if p.is_file()}
    output = ['Subject: [PATCH] Preserve bounded redacted Git push diagnostics\n',
              'Base: owngoal-dev/Apelin v0.4.10 (55582a621ddc40e7d7cff13c8339669135a984f6)\n',
              'Standalone: not part of the Antigravity patch chain\n\n']
    count = 0
    for name in sorted(names):
        before, after = source / name, work / name
        old = before.read_bytes() if before.is_file() else None
        new = after.read_bytes() if after.is_file() else None
        if old == new:
            continue
        if (old is not None and not old.endswith(b'\n')) or (new is not None and not new.endswith(b'\n')):
            raise ValueError(f'{name}: unterminated text')
        output.append(f'diff --git a/{name} b/{name}\n')
        if old is None:
            output.append('new file mode 100644\n')
        elif new is None:
            output.append('deleted file mode 100644\n')
        output.append(f'index {blob(old)}..{blob(new)}' + (' 100644\n' if old is not None and new is not None else '\n'))
        output.extend(difflib.unified_diff((old or b'').decode().splitlines(keepends=True),
            (new or b'').decode().splitlines(keepends=True),
            fromfile=f'a/{name}' if old is not None else '/dev/null',
            tofile=f'b/{name}' if new is not None else '/dev/null'))
        count += 1
    if not count:
        raise ValueError('no diagnostic changes')
    target = ROOT / 'apelin-0.4.10-git-push-diagnostics.patch'
    target.write_text(''.join(output), encoding='utf-8')
    print(f'Generated standalone diagnostic patch: {count} paths')


if __name__ == '__main__':
    main()
