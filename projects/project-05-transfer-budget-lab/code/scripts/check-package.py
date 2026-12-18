"""Check the received distribution before editing configurations; stdlib only."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            result.update(chunk)
    return result.hexdigest()


def check(root, records):
    for item in records:
        relative = Path(item['path'])
        path = (root / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(root):
            raise ValueError('Unsafe manifest path: ' + str(relative))
        if not path.is_file():
            raise FileNotFoundError('Missing distribution file: ' + str(relative))
        if digest(path) != item['sha256']:
            raise ValueError('File changed or incomplete: ' + str(relative))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', action='store_true', help='Also verify the optional offline assets bundle')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / 'package-manifest.json').read_text(encoding='utf-8'))
    check(root, manifest['files'])
    print('CODE_PACKAGE_VERIFIED', len(manifest['files']))
    if args.assets:
        assets = json.loads((root / 'offline-assets-manifest.json').read_text(encoding='utf-8'))
        check(root, assets['files'])
        print('OFFLINE_ASSETS_VERIFIED', len(assets['files']))
    print('If you intentionally edited a config, a checksum difference is expected; keep the original package for reference.')


if __name__ == '__main__':
    main()
