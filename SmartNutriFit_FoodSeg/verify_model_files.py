"""Verify externally installed local models without loading or downloading them."""
import hashlib
import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent.parent
    manifest = json.loads((root / 'SmartNutriFit_FoodSeg/MODEL_MANIFEST.json').read_bytes())
    failed = False
    for record in manifest['checkpoints']:
        relative = Path(record['path'])
        path = (root / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(root):
            raise ValueError('Invalid model path outside repository.')
        if not path.is_file():
            print('MISSING:' if record.get('required', True) else 'OPTIONAL MISSING:', record['path'])
            failed |= record.get('required', True)
            continue
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        ok = path.stat().st_size == record['bytes'] and digest == record['sha256']
        print('OK:' if ok else 'MISMATCH:', record['path'])
        failed |= not ok
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
