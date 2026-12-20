from tempfile import TemporaryDirectory

from ._core import search_files


def search(query, target):
    with TemporaryDirectory() as tmpdir:
        return search_files(query, target, tmpdir)
