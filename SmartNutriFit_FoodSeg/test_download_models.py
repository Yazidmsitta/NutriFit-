"""Synthetic downloader tests: no real credentials or network calls."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from download_models import install_models, filesystem_path, model_cache


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cached = self.root / 'cached'
        self.cached.write_bytes(b'synthetic-checkpoint')
        self.row = {'path': 'module/model.pt', 'bytes': self.cached.stat().st_size,
                    'sha256': hashlib.sha256(self.cached.read_bytes()).hexdigest(), 'required': True}
        self.manifest = {'huggingface': {'repo_id': 'synthetic/test', 'revision': 'a' * 40, 'private': False}, 'checkpoints': [self.row]}
        self.download = Mock(return_value=str(self.cached))
        self.token = Mock(return_value='synthetic-not-a-real-token')

    def install(self, **kwargs):
        return install_models(self.root, self.manifest, download=self.download, token_provider=self.token, **kwargs)

    def test_download_and_skip_valid_without_auth(self):
        self.assertEqual(self.install()[0][1], 'downloaded_verified')
        self.download.reset_mock(); self.token.reset_mock()
        self.assertEqual(self.install()[0][1], 'verified_existing')
        self.download.assert_not_called(); self.token.assert_not_called()

    def test_existing_mismatch_preserved(self):
        p=self.root / self.row['path'];p.parent.mkdir();p.write_bytes(b'old')
        with self.assertRaisesRegex(ValueError, 'preserved'): self.install()
        self.assertEqual(p.read_bytes(), b'old');self.download.assert_not_called()

    def test_wrong_download_not_installed(self):
        self.cached.write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'SHA-256'): self.install()
        self.assertFalse((self.root / self.row['path']).exists())

    def test_private_release_requires_auth(self):
        self.manifest['huggingface']['private'] = True
        self.token.return_value=None
        with self.assertRaisesRegex(RuntimeError, 'Authentication'): self.install()
        self.download.assert_not_called()

    def test_public_download_never_reads_or_sends_token(self):
        self.token.side_effect=AssertionError('Public download must not read credentials')
        self.install()
        self.token.assert_not_called()
        self.assertIs(self.download.call_args.kwargs['token'], False)

    def test_public_download_without_any_token(self):
        self.token.return_value=None
        self.assertEqual(self.install()[0][1], 'downloaded_verified')
        self.token.assert_not_called()
        self.assertIs(self.download.call_args.kwargs['token'], False)

    def test_long_cache_path_is_supported(self):
        cache=self.root / ('long-directory-' * 6) / ('nested-' * 12)
        self.install(cache_dir=cache)
        self.assertEqual(self.download.call_args.kwargs['cache_dir'], str(filesystem_path(cache)))
        if __import__('os').name == 'nt':
            self.assertTrue(str(model_cache(cache)).startswith('\\\\?\\'))

    def test_check_offline(self):
        self.assertEqual(self.install(check=True)[0][1], 'missing')
        self.download.assert_not_called();self.token.assert_not_called()

    def test_prevents_path_traversal(self):
        self.row['path']='../escape.pt'
        with self.assertRaises(ValueError): self.install()
        self.download.assert_not_called()

    def test_pinned_revision_and_arguments(self):
        self.install()
        self.assertEqual(self.download.call_args.kwargs['revision'], 'a'*40)
        self.assertEqual(self.download.call_args.kwargs['repo_id'], 'synthetic/test')

    def test_optional_model_not_required(self):
        self.row['required']=False
        self.assertEqual(self.install(), [])
        self.download.assert_not_called()

    def test_network_failure_no_destination(self):
        self.download.side_effect=OSError('synthetic network error')
        with self.assertRaises(OSError): self.install()
        self.assertFalse((self.root / self.row['path']).exists())


if __name__=='__main__': unittest.main()
