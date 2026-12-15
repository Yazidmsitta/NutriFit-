"""Install verified checkpoints from the public, revision-pinned Hugging Face release."""
import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from uuid import uuid4

from huggingface_hub import get_token, hf_hub_download

ROOT = Path(__file__).resolve().parents[1]


def filesystem_path(path):
    """Use Windows extended paths without changing system security settings."""
    value = str(Path(path).resolve())
    if os.name == 'nt' and not value.startswith('\\\\?\\'):
        value = ('\\\\?\\UNC\\' + value[2:]) if value.startswith('\\\\') else '\\\\?\\' + value
    return Path(value)


def model_cache(cache_dir=None):
    # Short default, plus extended Windows paths for the Hub's deep snapshots.
    return filesystem_path(cache_dir if cache_dir is not None else Path.home() / '.snf' / 'hf')


def valid_file(path, row):
    if not path.is_file() or path.stat().st_size != row['bytes']:
        return False
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest() == row['sha256']


def install_models(root, manifest, *, download=None, token_provider=None, cache_dir=None, check=False):
    root = Path(root).resolve()
    release = manifest['huggingface']
    if not release['revision'] or len(release['revision']) != 40:
        raise ValueError('A fixed Hugging Face commit is required.')
    download = download or hf_hub_download
    statuses = []
    token = None
    for row in manifest['checkpoints']:
        if not row.get('required', True):
            continue
        relative = Path(row['path'])
        target = (root / relative).resolve()
        if relative.is_absolute() or not target.is_relative_to(root):
            raise ValueError('Invalid destination outside the installation root.')
        target = filesystem_path(target)
        if target.exists():
            if not valid_file(target, row):
                raise ValueError('Existing file differs; it was preserved: ' + row['path'])
            statuses.append((row['path'], 'verified_existing'))
            continue
        if check:
            statuses.append((row['path'], 'missing'))
            continue
        if release.get('private', False):
            token = token or (token_provider or get_token)()
            if not token:
                raise RuntimeError('Authentication required for the explicitly private release.')
        else:
            # Do not read or transmit a cached token, even if one exists.
            token = False
        cached = Path(download(repo_id=release['repo_id'], filename=row.get('hf_path', row['path']),
                               revision=release['revision'], token=token, cache_dir=str(model_cache(cache_dir))))
        if not valid_file(cached, row):
            raise ValueError('Downloaded checkpoint failed size/SHA-256 verification: ' + row['path'])
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + '.' + uuid4().hex + '.partial')
        try:
            shutil.copyfile(cached, partial)
            if not valid_file(partial, row):
                raise ValueError('Copy integrity verification failed: ' + row['path'])
            if target.exists():
                raise FileExistsError('Concurrent installation detected; existing file preserved.')
            # Hard-link creation fails atomically if another process installed the target.
            os.link(partial, target)
        finally:
            if partial.exists():
                partial.unlink()
        statuses.append((row['path'], 'downloaded_verified'))
    return statuses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT, help='Repository root, containing both module folders.')
    parser.add_argument('--cache-dir', type=Path, help='Hugging Face cache (default: ~/.snf/hf; extended Windows paths supported).')
    parser.add_argument('--check', action='store_true', help='Verify installed files without network or authentication.')
    args = parser.parse_args()
    try:
        manifest = json.loads((Path(__file__).parent / 'MODEL_MANIFEST.json').read_bytes())
        statuses = install_models(args.root, manifest, cache_dir=args.cache_dir, check=args.check)
        bundle = manifest.get('source_bundle')
        if bundle:
            statuses += install_models(args.root, {'huggingface': manifest['huggingface'], 'checkpoints': [bundle]},
                                       cache_dir=args.cache_dir, check=args.check)
        for path, status in statuses:
            print(status.upper(), path)
        return 1 if any(status == 'missing' for _, status in statuses) else 0
    except Exception as error:
        # Never print SDK exception bodies, URLs, headers or credentials.
        response = getattr(error, 'response', None)
        status = getattr(response, 'status_code', None)
        if status in (401, 403, 404):
            message = 'Repository or revision inaccessible. This release is public: check its URL, visibility and network; no token is required.'
        elif isinstance(error, (ValueError, FileExistsError, RuntimeError)) and type(error).__module__ == 'builtins':
            message = str(error)
        else:
            message = 'Download failed (' + type(error).__name__ + '). Check network/TLS, permissions and disk space; rerun safely.'
        print('ERROR:', message, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
