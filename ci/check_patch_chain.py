"""Check the v0.4.10 patch chain against a clean pinned source snapshot.

Usage: python3 -B ci/check_patch_chain.py /path/to/clean/Apelin
No Git dependency, no writes to the snapshot, and no fuzzy hunks. CI still
uses its real git apply --index checks before building.
"""

import hashlib
import re
import runpy
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "apelin-0.4.10-instructions-20k.patch"
PERSONA = ROOT / "apelin-0.4.10-ai-persona.patch"
ZERO = "0" * 40
DIFF = re.compile(r"^diff --git a/(\S+) b/\1\n", re.MULTILINE)
HUNK = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def blob(data):
    if data is None:
        return ZERO
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def lines(text):
    # A Unicode line separator inside a string is not a patch line boundary.
    parts = text.split("\n")
    if parts.pop():
        raise ValueError("unterminated line")
    return [line + "\n" for line in parts]


def replay(patch, source, *, reverse=False):
    updates = {}
    name_files = DIFF.split(patch.read_text(encoding="utf-8"))[1:]
    if not name_files:
        raise ValueError(f"{patch.name}: no file diffs")
    for name, diff in zip(name_files[::2], name_files[1::2]):
        if name in updates:
            raise ValueError(f"{patch.name}: duplicate diff for {name}")
        headers = lines(diff)
        before, after = next(line for line in headers if line.startswith("index ")).split()[1].split("..")
        if reverse:
            before, after = after, before
        current = source[name]
        if blob(current) != before:
            raise ValueError(f"{patch.name}: preimage mismatch for {name}")
        original = lines((current or b"").decode())
        output, cursor = [], 0
        cursor_in_diff = next(i for i, line in enumerate(headers) if HUNK.match(line))
        while cursor_in_diff < len(headers):
            old_at, nold, new_at, nnew = HUNK.match(headers[cursor_in_diff]).groups()
            old_at, nold, new_at, nnew = int(old_at), int(nold or 1), int(new_at), int(nnew or 1)
            if reverse:
                old_at, nold, new_at, nnew = new_at, nnew, old_at, nold
            start = old_at - (nold > 0)
            if start < cursor:
                raise ValueError(f"{patch.name}: overlapping hunks for {name}")
            output.extend(original[cursor:start])
            if len(output) != new_at - (nnew > 0):
                raise ValueError(f"{patch.name}: incorrect destination offset for {name}")
            cursor = start
            cursor_in_diff += 1
            read = written = 0
            while cursor_in_diff < len(headers) and not HUNK.match(headers[cursor_in_diff]):
                raw = headers[cursor_in_diff]
                mark, line = (" ", raw) if raw == "\n" else (raw[0], raw[1:])
                cursor_in_diff += 1
                if mark not in " +-" or (mark == "+" and (line[:-1].endswith((" ", "\t")) or line.startswith(" \t"))):
                    raise ValueError(f"{patch.name}: malformed or whitespace-invalid line for {name}")
                if reverse:
                    mark = {"+": "-", "-": "+", " ": " "}[mark]
                if mark in " -":
                    if cursor >= len(original) or original[cursor] != line:
                        raise ValueError(f"{patch.name}: hunk mismatch for {name} at line {cursor + 1}")
                    read += 1
                    cursor += 1
                if mark in " +":
                    output.append(line)
                    written += 1
            if (read, written) != (nold, nnew):
                raise ValueError(f"{patch.name}: invalid hunk lengths for {name}")
        output.extend(original[cursor:])
        result = "".join(output).encode()
        if after == ZERO and result:
            raise ValueError(f"{patch.name}: deletion left content in {name}")
        updates[name] = result if after != ZERO else None
        if blob(updates[name]) != after:
            raise ValueError(f"{patch.name}: postimage mismatch for {name}")
    return {**source, **updates}


def main(snapshot):
    paths = set(DIFF.findall(BASE.read_text(encoding="utf-8"))) | set(DIFF.findall(PERSONA.read_text(encoding="utf-8")))
    original = {name: (snapshot / name).read_bytes() if (snapshot / name).is_file() else None for name in paths}
    try:
        replay(PERSONA, original)
    except ValueError as error:
        if "preimage mismatch" not in str(error):
            raise
    else:
        raise ValueError("the persona must be applied after the 20k patch")
    base = replay(BASE, original)
    final = replay(PERSONA, base)
    if replay(PERSONA, final, reverse=True) != base:
        raise ValueError("removing persona did not restore the 20k state")
    print("Verified official source → 20k → persona; persona rollback restores 20k.")

    # Use the same catalog checker as make check, without the InfoPlist
    # .strings pass that requires Apple plutil. Check the actual patched bytes.
    check_catalog = runpy.run_path(str(snapshot / "Scripts/check-translations.py"))["check_catalog"]
    with tempfile.TemporaryDirectory() as directory:
        for name, body in sorted(final.items()):
            if not name.endswith(".xcstrings") or body == original[name] or body is None:
                continue
            catalog = Path(directory) / Path(name).name
            catalog.write_bytes(body)
            problems = check_catalog(catalog)
            if problems:
                for problem in problems:
                    print(problem.replace(str(catalog), name, 1), file=sys.stderr)
                raise SystemExit(65)
    print("The upstream checker accepts all patched string catalogs.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))
