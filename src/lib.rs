use std::ffi::OsStr;
use std::path::{Path, PathBuf};

use crate::io::Fasta;
use crate::pipeline::{Pipeline, ReportThreshold, StageResult};
use crate::search::{Queries, build_pipeline, read_queries, seed};
use crate::stats::Stats;
use crate::util::check_mmseqs_installed;
use anyhow::{Context, bail};
use clap::Parser;
use libnail::align::Bits;
use libnail::align::structs::{Alignment, Seed};
use libnail::structs::Profile;
use pyo3::prelude::*;
use rayon::prelude::*;

use crate::args::{CutoffKind, NailCli, NailSubCommands, SearchArgs};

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

#[derive(PartialEq)]
#[pyclass(eq, frozen, get_all, module = "pynail")]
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
    bias: Option<f32>,
    e_value: f64,
    cell_fraction: f32,
}

impl Hit {
    fn from_alignment(alignment: Alignment) -> anyhow::Result<Self> {
        let boundaries = alignment
            .boundaries
            .context("alignment has no boundaries")?;

        let alignments = alignment
            .display_strings
            .context("alignment has no aligned sequences")?;

        let cell_stats = alignment
            .cell_stats
            .context("alignment has no cell stats")?;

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
            bias: alignment.scores.null_two_score.map(|bias| bias.value()),
            e_value: alignment.scores.e_value,
            cell_fraction: cell_stats.fraction,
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

// Collect the domain score of each profile (GA, TC, NC)
fn domain_cutoffs(profiles: &[Profile], kind: CutoffKind) -> anyhow::Result<Vec<Bits>> {
    let mut cutoffs = vec![];
    for profile in profiles {
        let Some(cutoff) = kind.of(profile) else {
            bail!("profile {} has no {} line", profile.name, kind.line());
        };
        cutoffs.push(cutoff.domain);
    }
    Ok(cutoffs)
}

fn align_seed(
    pipeline: &mut Pipeline,
    seed: &Seed,
    threshold: &ReportThreshold,
) -> anyhow::Result<Option<Hit>> {
    let result = pipeline.run(seed)?;
    if let Some(StageResult::Passed { data, .. }) = result.align_result
        && threshold.passes(result.profile_pos, &data.scores)
    {
        Ok(Some(Hit::from_alignment(data)?))
    } else {
        Ok(None)
    }
}

fn run_search(mut args: SearchArgs) -> anyhow::Result<Vec<Hit>> {
    check_mmseqs_installed(&args.mmseqs_path)?;

    let queries = read_queries(&args.query_path)?;
    let threshold = match args.expert_args.cutoff_kind() {
        None => ReportThreshold::EValue(args.pipeline_args.e_value_threshold),
        Some(kind) => match &queries {
            Queries::Profile(profiles) => ReportThreshold::Score(domain_cutoffs(profiles, kind)?),
            Queries::Sequence(_) => bail!("cut_{} needs HMM queries", kind.line().to_lowercase()),
        },
    };

    let targets = Fasta::from_path(&args.target_path).context("failed to index target fasta")?;
    if targets.len() == 0 {
        bail!("no sequences found in {}", args.target_path.display());
    }
    args.expert_args
        .target_database_size
        .get_or_insert(targets.len());

    let mut stats = Stats::new(&queries, targets.len())?;
    let seeds = seed(&queries, &targets, &mut stats, &mut args)?;
    let pipeline = build_pipeline(&queries, targets, stats, &mut args)?;
    let hits = seeds
        .seeds
        .par_iter()
        .map_init(
            || pipeline.clone(),
            |pipeline, seed| align_seed(pipeline, seed, &threshold),
        )
        .collect::<anyhow::Result<Vec<_>>>()?;
    Ok(hits.into_iter().flatten().collect())
}

#[pyfunction]
#[expect(clippy::too_many_arguments)]
fn search_files(
    py: Python<'_>,
    query: PathBuf,
    target: PathBuf,
    tmp_dir: PathBuf,
    e_value: Option<f64>,
    cut_ga: bool,
    cut_tc: bool,
    cut_nc: bool,
    use_accession: bool,
    target_db_size: Option<usize>,
    mmseqs_path: Option<PathBuf>,
    threads: Option<usize>,
) -> anyhow::Result<Vec<Hit>> {
    let mut args = default_args(&query, &target)?;
    args.io_args.tmp_dir_path = Some(tmp_dir);
    args.io_args.tbl_results_path = None;

    if let Some(e_value) = e_value {
        args.pipeline_args.e_value_threshold = e_value;
    }

    args.expert_args.cut_ga = cut_ga;
    args.expert_args.cut_tc = cut_tc;
    args.expert_args.cut_nc = cut_nc;
    args.io_args.use_accession = use_accession;
    args.expert_args.target_database_size = target_db_size;

    if let Some(mmseqs_path) = mmseqs_path {
        args.mmseqs_path = mmseqs_path;
    }

    if let Some(threads) = threads {
        args.num_threads = threads;
    }

    let pool = rayon::ThreadPoolBuilder::new()
        .num_threads(args.num_threads)
        .build()?;

    py.detach(|| pool.install(|| run_search(args)))
}

#[pymodule]
mod _core {
    #[pymodule_export]
    use super::{Hit, search_files};
}
