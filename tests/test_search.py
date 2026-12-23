import re
import shutil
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
        (HMM, {"cut_tc": True}, ["--cut-tc"]),
        (HMM, {"cut_nc": True}, ["--cut-nc"]),
        (HMM, {"target_db_size": 1_000_000}, ["-Z", "1000000"]),
        (HMM, {"use_accession": True}, ["--use-accession"]),
        (FASTA, {"use_accession": True}, ["--use-accession"]),
        (FASTA, {}, []),
    ],
)
def test_same_hits_as_nail(
    nail: Path, tmp_path: Path, query: str, options: dict, flags: list[str]
):
    subprocess.run([nail, "search", *flags, query, TARGET], cwd=tmp_path, check=True)
    lines = (tmp_path / "results.tbl").read_text().splitlines()
    rows = [line.split() for line in lines if not line.startswith("#")]
    expected = [(*row[:8], f"{float(row[8]):.1e}", row[9]) for row in rows]

    found = [
        (
            hit.target,
            hit.query,
            str(hit.target_start),
            str(hit.target_end),
            str(hit.query_start),
            str(hit.query_end),
            f"{hit.score:.1f}",
            f"{hit.bias:.1f}",
            f"{hit.e_value:.1e}",
            f"{hit.cell_fraction:.3f}",
        )
        for hit in pynail.search(query, TARGET, **options)
    ]
    assert expected
    assert sorted(found) == sorted(expected)


def test_each_cutoff_reads_its_own_line(tmp_path):
    # The GA, TC and NC lines of the test HMM are almost equal: make them differ
    text = re.sub(r"^TC .*$", "TC    1000.00 1000.00", HMM.read_text(), flags=re.M)
    text = re.sub(r"^NC .*$", "NC    0.00 0.00", text, flags=re.M)
    hmm = tmp_path / "cutoffs.hmm"
    hmm.write_text(text)

    gathering = pynail.search(hmm, TARGET, cut_ga=True)
    assert pynail.search(hmm, TARGET, cut_tc=True) == []
    assert len(pynail.search(hmm, TARGET, cut_nc=True)) > len(gathering) > 0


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
        (HMM, TARGET, {"cut_ga": True, "cut_tc": True}, ValueError, "can't be used together"),
        (HMM, TARGET, {"threads": -1}, ValueError, "threads can't be negative"),
        (HMM, TARGET, {"target_db_size": 0}, ValueError, "target_db_size must be at least 1"),
        (FASTA, TARGET, {"cut_ga": True}, RuntimeError, "cut_ga needs HMM queries"),
        (FASTA, TARGET, {"cut_nc": True}, RuntimeError, "cut_nc needs HMM queries"),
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


def test_mmseqs_path(tmp_path, monkeypatch):
    expected = pynail.search(HMM, TARGET)

    mmseqs = shutil.which("mmseqs")
    # removes mmseqs from PATH
    monkeypatch.setenv("PATH", str(tmp_path))

    assert pynail.search(HMM, TARGET, mmseqs_path=mmseqs) == expected
