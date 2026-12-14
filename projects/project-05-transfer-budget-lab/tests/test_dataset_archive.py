"""Offline preparation and archive trust boundaries; only tiny synthetic data."""
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from transfer_budget_lab import assets


def archive_file(path, name, *, link=False):
    with tarfile.open(path,'w:gz') as stream:
        entry=tarfile.TarInfo(name)
        if link:
            entry.type=tarfile.SYMTYPE
            entry.linkname='../outside'
            stream.addfile(entry)
        else:
            payload=b'fixture content'
            entry.size=len(payload)
            stream.addfile(entry,io.BytesIO(payload))


class DatasetArchiveTests(unittest.TestCase):
    def test_safe_ordinary_member_is_extracted(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            archive=root/'cifar.tar.gz'
            archive_file(archive,assets.CIFAR10.base_folder+'/fixture')
            assets._extract_cifar(archive,root/'data')
            self.assertEqual((root/'data'/assets.CIFAR10.base_folder/'fixture').read_bytes(),b'fixture content')

    def test_path_traversal_links_and_unexpected_top_level_are_rejected(self):
        for name,link in [('../outside',False),('/absolute',False),
                          (assets.CIFAR10.base_folder+'/../outside',False),
                          ('unexpected/fixture',False),
                          (assets.CIFAR10.base_folder+'/link',True)]:
            with self.subTest(name=name),tempfile.TemporaryDirectory() as directory:
                root=Path(directory)
                archive=root/'cifar.tar.gz'
                archive_file(archive,name,link=link)
                with self.assertRaisesRegex(ValueError,'archive member'):
                    assets._extract_cifar(archive,root/'data')
                self.assertFalse((root/'outside').exists())

    def test_tampered_official_tar_is_rejected_before_extraction(self):
        for download in [False,True]:
            with self.subTest(download=download),tempfile.TemporaryDirectory() as directory:
                root=Path(directory)
                archive=root/'data'/assets.CIFAR10.filename
                archive.parent.mkdir()
                archive_file(archive,assets.CIFAR10.base_folder+'/fixture')
                original=archive.read_bytes()
                with (patch.object(assets,'_fetch_checked',side_effect=AssertionError('replacement download')),
                      patch.object(assets,'_extract_cifar',side_effect=AssertionError('extraction'))):
                    with self.assertRaisesRegex(ValueError,'full SHA256'):
                        assets._ensure_dataset(root,download)
                self.assertEqual(archive.read_bytes(),original)

    def test_missing_offline_archive_never_uses_network(self):
        with tempfile.TemporaryDirectory() as directory:
            with (patch.object(assets,'load_cifar',side_effect=RuntimeError('not found')),
                  patch.object(assets.urllib.request,'urlopen',side_effect=AssertionError('network')) as request):
                with self.assertRaisesRegex(FileNotFoundError,'Missing CIFAR'):
                    assets._ensure_dataset(Path(directory),False)
            request.assert_not_called()

    def test_offline_existing_tar_is_verified_then_extracted(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            archive=root/'data'/assets.CIFAR10.filename
            archive.parent.mkdir()
            archive_file(archive,assets.CIFAR10.base_folder+'/fixture')

            def load(*args,**kwargs):
                self.assertFalse(kwargs['download'])
                if not (root/'data'/assets.CIFAR10.base_folder/'fixture').exists():
                    raise RuntimeError('not extracted')
                return object()

            with (patch.object(assets,'_verify_archive') as verify,
                  patch.object(assets,'load_cifar',side_effect=load),
                  patch.object(assets.urllib.request,'urlopen',side_effect=AssertionError('network')) as request):
                assets._ensure_dataset(root,False)
            verify.assert_called_once_with(archive)
            request.assert_not_called()

    def test_bad_new_download_tries_only_same_hash_known_mirror(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            archive=root/'data'/assets.CIFAR10.filename
            attempts=[]

            def fetch(url,destination,expected,download):
                self.assertEqual(destination,archive)
                self.assertEqual(expected,assets.DATASET_SHA256)
                self.assertTrue(download)
                attempts.append(url)
                archive.parent.mkdir(parents=True,exist_ok=True)
                if len(attempts)==1:
                    archive.with_suffix('.part').write_bytes(b'not the dataset')
                    raise ValueError('SHA256 mismatch for downloaded asset')
                archive_file(archive,assets.CIFAR10.base_folder+'/fixture')
                return expected

            def load(*args,**kwargs):
                self.assertFalse(kwargs['download'])
                if not (root/'data'/assets.CIFAR10.base_folder/'fixture').exists():
                    raise RuntimeError('not extracted')
                return object()

            with (patch.object(assets,'_fetch_checked',side_effect=fetch),
                  patch.object(assets,'_verify_archive') as verify,
                  patch.object(assets,'load_cifar',side_effect=load),
                  patch.object(assets.urllib.request,'urlopen',side_effect=AssertionError('real network'))):
                assets._ensure_dataset(root,True)
            self.assertEqual(attempts,[assets.CIFAR10.url,assets.DATASET_MIRROR])
            verify.assert_called_once_with(archive)
            self.assertEqual((root/'data'/assets.CIFAR10.base_folder/'fixture').read_bytes(),b'fixture content')
