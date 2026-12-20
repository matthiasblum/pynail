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


def read_fasta(path):
    for record in path.read_text().split(">")[1:]:
        header, *lines = record.splitlines()
        yield header, "".join(lines)


def test_sequences_from_memory():
    from_file = pynail.search(HMM, TARGET)
    from_memory = pynail.search(HMM, read_fasta(TARGET))
    assert from_memory == from_file


def test_threads_do_not_change_the_hits():
    one = pynail.search(HMM, TARGET, threads=1)
    four = pynail.search(HMM, TARGET, threads=2)
    assert sorted(repr(hit) for hit in one) == sorted(repr(hit) for hit in four)


def test_aligned_target_matches_its_coordinates():
    sequences = {header.split()[0]: sequence for header, sequence in read_fasta(TARGET)}
    for hit in pynail.search(HMM, TARGET):
        residues = hit.target_aligned.replace("-", "").upper()
        assert residues == sequences[hit.target][hit.target_start - 1 : hit.target_end]
        assert len(hit.query_aligned) == len(hit.target_aligned)


@pytest.mark.parametrize(
    "query, target, options, error, message",
    [
        (HMM, TARGET, {"e_value": 1, "cut_ga": True}, ValueError, "can't be used together"),
        (HMM, TARGET, {"threads": 0}, ValueError, "threads must be at least 1"),
        (FASTA, TARGET, {"cut_ga": True}, RuntimeError, "cut_ga needs HMM queries"),
        (HMM, [], {}, RuntimeError, "no sequences found"),
        (HMM, [("a", "MKV"), ("a", "MKV")], {}, RuntimeError, 'more than one record named "a"'),
        ("missing.hmm", TARGET, {}, RuntimeError, "failed to open query file"),
        (HMM, "missing.fa", {}, RuntimeError, "failed to index target fasta"),
    ],
)
def test_errors(query, target, options, error, message):
    with pytest.raises(error, match=message):
        pynail.search(query, target, **options)


def test_leaves_no_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    pynail.search(HMM, TARGET)
    assert list(tmp_path.iterdir()) == []
