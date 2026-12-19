use crate::util::guess_query_format_from_query_file;
use pyo3::prelude::*;
use std::path::PathBuf;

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

#[pyfunction]
fn search_files(query: PathBuf, target: PathBuf) -> anyhow::Result<String> {
    let query_format = guess_query_format_from_query_file(&query)?;
    Ok(format!("{query_format} vs {}", target.display()))
}

/// A Python module implemented in Rust.
#[pymodule]
mod _core {
    #[pymodule_export]
    use super::search_files;
}
