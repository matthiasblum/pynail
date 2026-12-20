import subprocess
from pathlib import Path

import pynail
import pytest

ROOT = Path(__file__).parent.parent
NAIL = ROOT / "vendor" / "nail"
HMM = NAIL / "fixtures" / "query.hmm"
FASTA = NAIL / "fixtures" / "query.fa"
TARGET = NAIL / "fixtures" / "target.fa"


@pytest.fixture(scope="session")
def nail():
    # Build the nail command line tool, and return its path
    build_dir = ROOT / "target" / "nail-cli"
    subprocess.run(
        ["cargo", "build", "--release", "--quiet", "--package", "nail"]
        + ["--manifest-path", NAIL / "Cargo.toml", "--target-dir", build_dir],
        check=True,
    )
    return build_dir / "release" / "nail"


@pytest.mark.parametrize(
    "query, options, flags",
    [
        (HMM, {}, []),
        (HMM, {"e_value": 1e-30}, ["-E", "1e-30"]),
        (HMM, {"cut_ga": True}, ["--cut-ga"]),
        (FASTA, {}, []),
    ],
)
def test_same_hits_as_nail(
    nail: Path, tmp_path: Path, query: str, options: dict, flags: list[str]
):
    subprocess.run([nail, "search", *flags, query, TARGET], cwd=tmp_path, check=True)
    lines = (tmp_path / "results.tbl").read_text().splitlines()
    rows = [line.split() for line in lines if not line.startswith("#")]
    expected = [(*row[:7], f"{float(row[8]):.1e}") for row in rows]

    found = [
        (
            hit.target,
            hit.query,
            str(hit.target_start),
            str(hit.target_end),
            str(hit.query_start),
            str(hit.query_end),
            f"{hit.score:.1f}",
            f"{hit.e_value:.1e}",
        )
        for hit in pynail.search(query, TARGET, **options)
    ]
    assert expected
    assert sorted(found) == sorted(expected)
