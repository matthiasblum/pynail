use std::ffi::OsStr;
use std::path::{Path, PathBuf};

use anyhow::{Context, bail};
use clap::Parser;
use libnail::align::structs::Alignment;
use pyo3::prelude::*;
use crate::io::Fasta;
use crate::pipeline::StageResult;
use crate::search::{build_pipeline, read_queries, seed};
use crate::stats::Stats;

use crate::args::{NailCli, NailSubCommands, SearchArgs};

#[allow(dead_code, clippy::all)]
#[rustfmt::skip]
#[path = "../vendor/nail/nail/src/args.rs"]
mod args;

#[allow(dead_code, clippy::all)]
#[rustfmt::skip]
#[path = "../vendor/nail/nail/src/io/mod.rs"]
mod io;

#[allow(dead_code, clippy::all)]
#[rustfmt::skip]
#[path = "../vendor/nail/nail/src/mmseqs.rs"]
mod mmseqs;

#[allow(dead_code, clippy::all)]
#[rustfmt::skip]
#[path = "../vendor/nail/nail/src/pipeline/mod.rs"]
mod pipeline;

#[allow(dead_code, clippy::all)]
#[rustfmt::skip]
#[path = "../vendor/nail/nail/src/search.rs"]
mod search;

#[allow(dead_code, clippy::all)]
#[rustfmt::skip]
#[path = "../vendor/nail/nail/src/stats.rs"]
mod stats;

#[allow(dead_code, clippy::all)]
#[rustfmt::skip]
#[path = "../vendor/nail/nail/src/util.rs"]
mod util;

fn default_args(query: &Path, target: &Path) -> anyhow::Result<SearchArgs> {
    let command_line = [
        OsStr::new("nail"),
        OsStr::new("search"),
        OsStr::new("--"),
        query.as_os_str(),
        target.as_os_str(),
    ];
    match NailCli::try_parse_from(command_line)?.command {
        NailSubCommands::Search(args) => Ok(args),
        NailSubCommands::Dev(_) => bail!("nail parsed a search as another command"),
    }
}

#[pyclass(frozen, get_all, module = "pynail")]
struct Hit {
    query: String,
    target: String,
    query_start: usize,
    query_end: usize,
    target_start: usize,
    target_end: usize,
    query_aligned: String,
    target_aligned: String,
    score: f32,
    e_value: f64,
}

impl Hit {
    fn from_alignment(alignment: Alignment) -> anyhow::Result<Self> {
        let boundaries = alignment
            .boundaries
            .context("alignment has no boundaries")?;        

        let alignments = alignment
            .display_strings
            .context("alignment has no aligned sequences")?;

        Ok(Self {
            query: alignment.profile_name.context("alignment has no query")?,
            target: alignment.target_name.context("alignment has no target")?,
            query_start: boundaries.profile_start,
            query_end: boundaries.profile_end,
            target_start: boundaries.target_start,
            target_end: boundaries.target_end,
            query_aligned: alignments.profile_string,
            target_aligned: alignments.target_string,
            score: alignment.scores.bit_score.value(),
            e_value: alignment.scores.e_value,
        })
    }
}

#[pymethods]
impl Hit {
    fn __repr__(&self) -> String {
        format!(
            "<Hit {}:{}-{} {}:{}-{} score={:.1} e_value={:.1e}>",
            self.query,
            self.query_start,
            self.query_end,
            self.target,
            self.target_start,
            self.target_end,
            self.score,
            self.e_value,
        )
    }
}

#[pyfunction]
fn search_files(query: PathBuf, target: PathBuf, tmp_dir: PathBuf) -> anyhow::Result<Vec<Hit>> {
    let mut args = default_args(&query, &target)?;
    args.io_args.tmp_dir_path = Some(tmp_dir);
    args.io_args.tbl_results_path = None;

    let queries = read_queries(&args.query_path)?;
    let targets = Fasta::from_path(&args.target_path).context("failed to index target fasta")?;
    if targets.len() == 0 {
        bail!("no sequences found in {}", target.display());
    }
    args.expert_args.target_database_size = Some(targets.len());

    let mut stats = Stats::new(&queries, targets.len())?;
    let seeds = seed(&queries, &targets, &mut stats, &mut args)?;
    let mut pipeline = build_pipeline(&queries, targets, stats, &mut args)?;
    let mut hits = vec![];
    for seed in &seeds.seeds {
        let result = pipeline.run(seed)?;
        if let Some(StageResult::Passed { data, .. }) = result.align_result
            && data.scores.e_value <= args.pipeline_args.e_value_threshold
        {
            hits.push(Hit::from_alignment(data)?);
        }
    }
    Ok(hits)
}

/// A Python module implemented in Rust.
#[pymodule]
mod _core {
    #[pymodule_export]
    use super::{Hit, search_files};
}
