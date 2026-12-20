from collections.abc import Iterable
from os import PathLike
from pathlib import Path
from tempfile import TemporaryDirectory

from ._core import search_files


def search(
    query: str | PathLike,
    target: str | PathLike | Iterable[tuple[str, str]],
    *,
    e_value: float | None = None,
    cut_ga: bool = False,
    threads: int | None = None,
):
    if cut_ga and e_value is not None:
        raise ValueError("e_value and cut_ga can't be used together")
    elif threads is not None and threads < 1:
        raise ValueError("threads must be at least 1")

    with TemporaryDirectory() as tmpdir:
        if not isinstance(target, (str, PathLike)):
            fasta = Path(tmpdir) / "sequences.fasta"
            with open(fasta, "wt") as fh:
                for header, sequences in target:
                    fh.write(f">{header}\n{sequences}\n")

                target = fasta
                
        return search_files(query, target, tmpdir, e_value, cut_ga)
