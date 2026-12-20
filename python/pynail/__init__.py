from pathlib import Path
from tempfile import TemporaryDirectory

from ._core import search_files


def search(query: Path, target: Path, *, e_value: float | None =None, cut_ga: bool = False):
    if cut_ga and e_value is not None:
        raise ValueError("e_value and cut_ga can't be used together")

    with TemporaryDirectory() as tmpdir:
        return search_files(query, target, tmpdir, e_value, cut_ga)