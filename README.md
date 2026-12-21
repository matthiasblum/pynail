# pynail

Python bindings for [nail](https://github.com/TravisWheelerLab/nail), a fast profile HMM search tool.

> [!WARNING]  
> pynail is under development and doesn't support all of nail's options yet.
> See [Feature parity with nail](#feature-parity-with-nail).

## Install

You need a Rust toolchain ([rustup](https://rustup.rs/)), and [MMseqs2](https://github.com/soedinglab/MMseqs2) on your `PATH`.
Conda can provide all of them:

```sh
conda create -n pynail -c conda-forge -c bioconda python rust mmseqs2=18.8cc5c
conda activate pynail
```

Then:

```sh
pip install pynail
```

## Usage

`pynail.search(query, target, *, e_value=None, cut_ga=False, threads=None)`

| Argument  |                                                                 |
| --------- | --------------------------------------------------------------- |
| `query`   | HMM file (e.g. Pfam) or FASTA file                              |
| `target`  | FASTA file, or any iterable of `(header, sequence)` tuples      |
| `e_value` | Report hits with an E-value up to this (default: 10)            |
| `cut_ga`  | Use each profile's gathering threshold instead of an E-value    |
| `threads` | Number of threads (default, or `0`: all available CPUs)         |

Each `Hit` has `query`, `target`, `query_start`, `query_end`, `target_start`, `target_end`, `query_aligned`, `target_aligned`, `score` (bits) and `e_value`.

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

pynail vendors nail 0.8.0 (in `vendor/nail`). How the options of `nail search` map to pynail:

| nail                                                                                                           | pynail                                         |
|----------------------------------------------------------------------------------------------------------------|------------------------------------------------|
| HMM or FASTA query, FASTA target                                                                               | ✅                                              |
| `--e-value`, `--cut-ga`, `--threads`                                                                           | ✅ `e_value`, `cut_ga`, `threads`               |
| `--cut-tc`, `--cut-nc`                                                                                         | ❌                                              |
| `--target-db-size`, `--no-null2`, `--use-accession`                                                            | ❌                                              |
| Cloud search: `--alpha`, `--beta`, `--gamma`, `--cloud-max-attempts`, `--cloud-scale-factor`                   | ❌ nail's defaults                              |
| Filters: `--seed-p`, `--cloud-p`, `--forward-p`                                                                | ❌ nail's defaults                              |
| Seeding: `--mmseqs-k`, `--mmseqs-s`, `--mmseqs-max-seqs`, `--max-seeds`, `--seed-mode`, `--prog-n`, `--prog-f` | ❌ nail's defaults                              |
| `--mmseqs-path`                                                                                                | ❌ `mmseqs` from your `PATH`                    |
| `--tmp-dir`                                                                                                    | ❌ your system's temporary directory (`TMPDIR`) |
| Seed files: `--seeds`, `--seeds-out`, `--seeds-format`, `--only-seed`                                          | ❌                                              |
| `--summary`                                                                                                    | ❌                                              |
| Results: composition bias and cell fraction                                                                    | ❌                                              |
| Output files: `--tbl-out`, `--ali-out`, `--tbl-format`, `-x`, `--allow-overwrite`                              | ❌ hits are Python objects                      |

## Development

```sh
git clone --recursive https://github.com/matthiasblum/pynail.git
cd pynail
maturin develop --release --group dev
pytest
```
