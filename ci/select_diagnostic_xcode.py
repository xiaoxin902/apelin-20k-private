"""Inspect installed Xcodes and select a real SDK meeting the upstream tier.

No xcode-select mutation, download or SDK-version override. A configured
XCODE_DIR is authoritative and must qualify; otherwise choose the highest
qualifying installed iPhoneOS SDK. Emit the inventory even when none qualifies.
"""
import json
import os
import re
import subprocess
from pathlib import Path


def version(text):
    if not isinstance(text, str) or not re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,2}', text):
        return None
    return tuple((list(map(int, text.split('.'))) + [0, 0])[:3])


def required_tier(makefile):
    matches = re.findall(r'^IOS_SDK_TIER\s*:=\s*([0-9.]+)\s*$', makefile.read_text(), re.MULTILINE)
    if len(matches) != 1 or version(matches[0]) is None:
        raise ValueError('upstream must state exactly one numeric IOS_SDK_TIER')
    return matches[0]


def invoke(argv, env):
    result = subprocess.run(argv, env=env, text=True, capture_output=True, timeout=30)
    return result.stdout.strip() if result.returncode == 0 else None


def inventory(applications, configured='', run=invoke):
    candidates = list(applications.glob('Xcode*.app/Contents/Developer'))
    if configured:
        candidates.append(Path(configured))
    entries, seen = [], set()
    for candidate in sorted(candidates):
        path = candidate.resolve()
        if str(path) in seen:
            continue
        seen.add(str(path))
        env = dict(os.environ, DEVELOPER_DIR=str(path))
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-version'], env) if path.is_dir() else None
        simulator = run(['xcrun', '--sdk', 'iphonesimulator', '--show-sdk-version'], env) if path.is_dir() else None
        xcode = run(['xcodebuild', '-version'], env) if path.is_dir() else None
        entries.append({'developerDirectory': str(path), 'xcode': xcode,
                        'iphoneosSDK': sdk, 'simulatorSDK': simulator})
    return entries


def select(entries, tier, configured=''):
    minimum = version(tier)
    if minimum is None:
        raise ValueError('invalid SDK tier')
    if configured:
        entries = [row for row in entries if row['developerDirectory'] == str(Path(configured).resolve())]
    usable = [row for row in entries if row['xcode'] and version(row['iphoneosSDK']) is not None
              and version(row['iphoneosSDK']) >= minimum and version(row['simulatorSDK']) is not None
              and version(row['simulatorSDK']) >= minimum]
    if not usable:
        raise ValueError(f'No installed Xcode has real iPhoneOS and Simulator SDKs >= {tier}. '
                         'This is an environment prerequisite failure, not a Swift compile failure. '
                         'Changing DEVELOPER_DIR cannot provide an SDK missing from the image.')
    return max(usable, key=lambda row: (version(row['iphoneosSDK']), row['developerDirectory']))


def annotation(message):
    return message.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')


def main():
    tier = required_tier(Path('Makefile'))
    configured = os.environ.get('XCODE_DIR', '')
    rows = inventory(Path('/Applications'), configured)
    print(json.dumps({'requiredSDK': tier, 'installedXcodes': rows}, indent=2), flush=True)
    for row in rows:
        print('::notice title=Installed Xcode::' + annotation(
            f'{row["developerDirectory"]}: iPhoneOS={row["iphoneosSDK"] or "missing"}, '
            f'Simulator={row["simulatorSDK"] or "missing"}'), flush=True)
    try:
        selected = select(rows, tier, configured)
    except ValueError as error:
        print('::error title=Diagnostic SDK prerequisite::' + annotation(str(error)), flush=True)
        raise SystemExit(69)
    path = selected['developerDirectory']
    if '\n' in path or '\r' in path:
        raise ValueError('invalid Developer directory')
    with open(os.environ['GITHUB_ENV'], 'a', encoding='utf-8') as out:
        print(f'DEVELOPER_DIR={path}', file=out)
    print(f'Selected real iPhoneOS SDK {selected["iphoneosSDK"]} from {path}', flush=True)


if __name__ == '__main__':
    main()
