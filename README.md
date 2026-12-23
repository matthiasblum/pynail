# pynail

Python bindings for [nail](https://github.com/TravisWheelerLab/nail), a fast profile HMM search tool.

> [!WARNING]  
> pynail is under development and doesn't support all of nail's options yet.
> See [Feature parity with nail](#feature-parity-with-nail).

## Install

```sh
pip install pynail
```

pynail also needs [MMseqs2](https://github.com/soedinglab/MMseqs2) on your `PATH` (or pass `mmseqs_path`).
Conda can provide both Python and MMseqs2:

```sh
conda create -n pynail -c conda-forge -c bioconda python mmseqs2=18.8cc5c
conda activate pynail
pip install pynail
```

Wheels are available for Python 3.12+ on Linux and macOS, x86_64 and ARM.
Elsewhere, pip builds pynail from source, which needs a Rust toolchain ([rustup](https://rustup.rs/), or `rust` from conda-forge).

## Usage

`pynail.search(query, target, *, e_value=None, cut_ga=False, cut_tc=False, cut_nc=False, use_accession=False, target_db_size=None, mmseqs_path=None, tmp_dir=None, threads=None)`

| Argument         |                                                                       |
| ---------------- | --------------------------------------------------------------------- |
| `query`          | HMM file (e.g. Pfam) or FASTA file                                    |
| `target`         | FASTA file, or any iterable of `(header, sequence)` tuples            |
| `e_value`        | Report hits with an E-value up to this (default: 10)                  |
| `cut_ga`         | Use each profile's gathering threshold instead of an E-value          |
| `cut_tc`         | Use each profile's trusted cutoff instead of an E-value               |
| `cut_nc`         | Use each profile's noise cutoff instead of an E-value                 |
| `use_accession`  | Report profile accessions instead of names                            |
| `target_db_size` | Number of sequences used for E-values (default: number of targets)    |
| `mmseqs_path`    | MMseqs2 binary (default: `mmseqs` from your `PATH`)                   |
| `tmp_dir`        | Directory for temporary files (default: your system's, from `TMPDIR`) |
| `threads`        | Number of threads (default, or `0`: all available CPUs)               |

Each `Hit` has the following fields: 

- `query`
- `target`
- `query_start`
- `query_end`
- `target_start`
- `target_end`
- `query_aligned`
- `target_aligned`
- `score` (bits)
- `bias` (bits, composition bias correction)
- `e_value`
- `cell_fraction` (the fraction of the alignment matrix nail computed)

### Example

<!-- ```sh
gunzip -c Pfam-A.hmm.gz | sed -E '/^(GA|TC|NC) /s/;$//' > Pfam-A.hmm
``` -->

```python
import pynail

hits = pynail.search("Pfam-A.hmm", "proteins.fasta", cut_ga=True)

for hit in hits:
    print(hit.query, hit.target, hit.score, hit.e_value)
```

No FASTA file? Pass the sequences directly:

```python
hits = pynail.search("Pfam-A.hmm", [("seq1", "MKVLAAGIV..."), ("seq2", "MSTNPKPQR...")])
```

## Feature parity with nail

pynail vendors nail (commit `3da1874`). How the options of `nail search` map to pynail:

| nail | pynail |
|------|--------|
| HMM or FASTA query, FASTA target | ✅ |
| `--e-value`, `--cut-ga`, `--cut-tc`, `--cut-nc` | ✅ `e_value`, `cut_ga`, `cut_tc`, `cut_nc` |
| `--threads` | ✅  `threads` |
| `--target-db-size` | ✅ `target_db_size` |
| `--use-accession` | ✅ `use_accession` |
| `--no-null2` | ❌ |
| Cloud search: `--alpha`, `--beta`, `--gamma`, `--cloud-max-attempts`, `--cloud-scale-factor` | ❌ nail's defaults |
| Filters: `--seed-p`, `--cloud-p`, `--forward-p` | ❌ nail's defaults |
| Seeding: `--mmseqs-k`, `--mmseqs-s`, `--mmseqs-max-seqs`, `--max-seeds`, `--seed-mode`, `--prog-n`, `--prog-f` | ❌ nail's defaults |
| `--mmseqs-path` | ✅ `mmseqs_path` |
| `--tmp-dir` | ✅ `tmp_dir` |
| Seed files: `--seeds`, `--seeds-out`, `--seeds-format`, `--only-seed` | ❌ |
| `--summary` | ❌ |
| Results: composition bias and cell fraction | ✅ `bias`, `cell_fraction` |
| Output files: `--tbl-out`, `--ali-out`, `--tbl-format`, `-x`, `--allow-overwrite` | ❌ hits are Python objects |

## Development

You need a Rust toolchain and [maturin](https://www.maturin.rs/).

```sh
git clone --recursive https://github.com/matthiasblum/pynail.git
cd pynail
maturin develop --release --group dev
pytest
```
