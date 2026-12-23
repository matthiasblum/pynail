import os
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
    cut_tc: bool = False,
    cut_nc: bool = False,
    use_accession: bool = False,
    target_db_size: int | None = None,
    mmseqs_path: str | PathLike | None = None,
    tmp_dir: str | PathLike | None = None,
    threads: int | None = None,
):
    if sum([e_value is not None, cut_ga, cut_tc, cut_nc]) > 1:
        raise ValueError("e_value, cut_ga, cut_tc and cut_nc can't be used together")
    elif target_db_size is not None and target_db_size < 1:
        raise ValueError("target_db_size must be at least 1")
    elif threads is not None and threads < 0:
        raise ValueError("threads can't be negative")

    if not threads:
        if hasattr(os, "sched_getaffinity"):
            threads = len(os.sched_getaffinity(0))
        else:
            threads = os.cpu_count()

    with TemporaryDirectory(dir=tmp_dir) as tmpdir:
        if not isinstance(target, (str, PathLike)):
            fasta = Path(tmpdir) / "sequences.fasta"
            with open(fasta, "wt") as fh:
                fh.writelines(f">{header}\n{sequences}\n" for header, sequences in target)

                target = fasta

        return search_files(
            query,
            target,
            tmpdir,
            e_value=e_value,
            cut_ga=cut_ga,
            cut_tc=cut_tc,
            cut_nc=cut_nc,
            use_accession=use_accession,
            target_db_size=target_db_size,
            mmseqs_path=mmseqs_path,
            threads=threads,
        )
