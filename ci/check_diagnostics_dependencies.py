"""Verify diagnostics-only uses the untouched official v0.4.10 SDK inputs.

No fork lookup, lock rewrite or Antigravity configuration is used here.
"""
import argparse
import hashlib
import json
from pathlib import Path

UPSTREAM = '55582a621ddc40e7d7cff13c8339669135a984f6'
SDK = 'fdd68f4ac22d63ce4c68a77d3f66af33ded77bfc'
URL = 'https://github.com/yellowplushq/kwwk.git'
FILES = {
    'Packages/ApelinAgent/Package.swift': 'e9498db4ef9ce74bb4ab8b8561fe2b2de56fd63c4453a5a2f6dd71cbbfbb120f',
    'Packages/ApelinAgent/Package.resolved': '07478678b61d7e6125af1cf89a7b5f82fa44f280c61d402bb3961d82be8e9bb1',
    'Apelin.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved': '5f4ca532058bb40cfe5a1214ac5e8559f918791b75f1dc1f65d14fa59b3ca81a',
}


def check(source):
    for name, expected in FILES.items():
        path = source / name
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f'{name}: official diagnostics-only dependency input drifted')
        if path.name == 'Package.resolved':
            pins = [pin for pin in json.loads(data)['pins'] if pin.get('identity') == 'kwwk']
            if len(pins) != 1 or pins[0].get('location') != URL or pins[0].get('state') != {'revision': SDK}:
                raise ValueError(f'{name}: not the original v0.4.10 SDK lock')
    print(f'Diagnostics-only retains official App {UPSTREAM}, SDK {SDK}; all dependency inputs unchanged.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    check(args.source)
