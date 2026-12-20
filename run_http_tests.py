import argparse
import logging
import multiprocessing
import os
import platform
import random
import shutil
import statistics
import sys
import tempfile
import time
from multiprocessing import Pool
from pathlib import Path

# ── Constants ──────────────────────────────────────────────────────────────────

WARMUP_HOST = "www.imdb.com"
WARMUP_PORT = 443
WARMUP_TIMEOUT = 5

IMDB_IDS = [
    "tt0059742",  # The Godfather (1972)
    "tt0111161",  # The Shawshank Redemption (1994)
    "tt0468569",  # The Dark Knight (2008)
    "tt0071562",  # The Godfather Part II (1974)
    "tt0108778",  # Friends (1994–2004, TV series)
    "tt0133093",  # The Matrix (1999)
    "tt0167260",  # Return of the King (2003)
    "tt0110912",  # Pulp Fiction (1994)
    "tt0068646",  # The Good, the Bad and the Ugly (1966)
    "tt0099099",  # Full Metal Jacket (1987)
]

CONFIGS = [
    {"name": "HTTP/3", "disable_http3": False, "disable_http2": False},
    {"name": "HTTP/2 only", "disable_http3": True, "disable_http2": False},
    {"name": "HTTP/1.1 only", "disable_http3": True, "disable_http2": True},
]

ITERATIONS = 7
JITTER_RANGE = (0.15, 0.50)
MAX_WORKERS = min(6, multiprocessing.cpu_count())


# ── Cold worker (isolated process) ────────────────────────────────────────────


def _cold_worker(task):
    """Run a single (imdb_id, config) iteration in complete process isolation.
    Each worker creates its own temporary WAF cookie file for full isolation."""
    imdb_id = task["imdb_id"]
    cfg = task["config"]
    iteration = task["iteration"]
    worker_pid = os.getpid()

    # Worker-local logging (force=True overrides parent config)
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s [PID %(process)d] %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
        force=True,
    )

    # Log library versions for debugging
    try:
        import importlib.metadata

        niquests_ver = importlib.metadata.version("niquests")
    except Exception:
        niquests_ver = "unknown"
    logging.debug(
        "Worker PID %d: niquests=%s, imdbinfo=%s",
        worker_pid,
        niquests_ver,
        getattr(sys.modules.get("imdbinfo"), "__version__", "unknown"),
    )

    # Isolated cookie file in a tmpdir unique to this worker
    tmpdir = tempfile.mkdtemp(prefix="imdbinfo_")
    cookie_path = Path(tmpdir) / "waf_cookies.json"

    # Clear module cache FIRST to avoid inherited state, THEN import and patch
    for mod in list(sys.modules):
        if mod.startswith("imdbinfo"):
            del sys.modules[mod]

    # Import fresh and patch before any imdbinfo usage
    import imdbinfo.waf_cache as waf_cache

    waf_cache._WAF_COOKIE_FILE = cookie_path
    waf_cache._waf_cookies = waf_cache._UNSET

    # Stagger to avoid connection burst
    time.sleep(random.uniform(*JITTER_RANGE))

    from imdbinfo import get_movie, _clear_all_caches

    _clear_all_caches()

    start = time.perf_counter()
    success = False
    movie_title = None
    error_msg = None

    try:
        movie = get_movie(
            imdb_id,
            disable_http3=cfg["disable_http3"],
            disable_http2=cfg["disable_http2"],
        )
        end = time.perf_counter()
        if movie:
            success = True
            movie_title = getattr(movie, "title", None)
        else:
            error_msg = "get_movie returned None"
    except Exception as exc:
        end = time.perf_counter()
        error_msg = f"{type(exc).__name__}: {str(exc)}"

    elapsed = end - start
    result = {
        "imdb_id": imdb_id,
        "config": cfg["name"],
        "iteration": iteration,
        "success": success,
        "time": elapsed,
        "title": movie_title,
        "error": error_msg,
        "pid": worker_pid,
    }

    # Clean up worker-specific temp directory
    try:
        shutil.rmtree(tmpdir, ignore_errors=True)
    except Exception:
        pass

    return result


# ── Warm-mode runner (single-process sequential) ─────────────────────────────


def run_warm_mode(tasks):
    """Execute all tasks in-process, sequentially. Pre-warms WAF once outside timed
    section, then clears LRU cache before each task."""
    from imdbinfo import get_movie

    results = []
    waf_time = None

    # Clear shared WAF cookie file to force fresh solve for pre-warm
    waf_path = Path.cwd() / ".cache" / "imdbinfo" / "waf_cookies.json"
    if waf_path.exists():
        try:
            waf_path.unlink()
            logging.info("Cleared WAF cookie file for warm-mode fresh solve")
        except Exception as exc:
            logging.debug("Could not clear WAF cookie file: %s", exc)

    # Pre-warm: one call with real ID (measured separately, excluded from main timing)
    dummy_task = {"imdb_id": "tt0110912", "config": CONFIGS[0], "iteration": 0}
    start_waf = time.perf_counter()
    waf_success = False
    try:
        get_movie(
            dummy_task["imdb_id"],
            disable_http3=dummy_task["config"]["disable_http3"],
            disable_http2=dummy_task["config"]["disable_http2"],
        )
        waf_success = True
    except Exception as e:
        waf_error = str(e)
    waf_time = time.perf_counter() - start_waf

    if waf_success:
        logging.info("WAF solve (first call) time: %.3f seconds", waf_time)
    else:
        logging.warning(
            "WAF solve failed: %s — continuing without pre-warmed token", waf_error
        )
        waf_time = None

    # Clear LRU cache so real tasks don't get dummy result
    clear_all_caches()

    # Sequential timed loop over all real tasks
    start_loop = time.perf_counter()
    for idx, task in enumerate(tasks, 1):
        clear_all_caches()
        start = time.perf_counter()
        try:
            movie = get_movie(
                task["imdb_id"],
                disable_http3=task["config"]["disable_http3"],
                disable_http2=task["config"]["disable_http2"],
            )
            success = bool(movie)
            title = getattr(movie, "title", None) if movie else None
            error_msg = None
        except Exception as exc:
            success = False
            title = None
            error_msg = f"{type(exc).__name__}: {str(exc)}"
        elapsed = time.perf_counter() - start
        results.append(
            {
                "imdb_id": task["imdb_id"],
                "config": task["config"]["name"],
                "iteration": task["iteration"],
                "success": success,
                "time": elapsed,
                "title": title,
                "error": error_msg,
                "pid": os.getpid(),
            }
        )
        if idx % 20 == 0 or idx == len(tasks):
            print(
                f"\rWarm progress: {idx}/{len(tasks)} completed ({100 * idx / len(tasks):.1f}%)",
                end="",
                flush=True,
            )
    print()
    elapsed_all = time.perf_counter() - start_loop
    return results, elapsed_all, waf_time


# ── Cold-mode runner (multiprocessing) ────────────────────────────────────────


def run_cold_mode(tasks):
    """Execute tasks in a multiprocessing pool with spawn start method. Each worker
    performs its own isolated WAF solve; no pre-warming."""
    start_all = time.perf_counter()
    all_results = []

    try:
        with Pool(processes=MAX_WORKERS, maxtasksperchild=1) as pool:
            # imap_unordered yields results as they complete (public API)
            result_iter = pool.imap_unordered(_cold_worker, tasks, chunksize=1)
            total = len(tasks)
            for idx, result in enumerate(result_iter, 1):
                all_results.append(result)
                if idx % 10 == 0 or idx == total:
                    print(
                        f"\rProgress: {idx}/{total} tasks completed ({100 * idx / total:.1f}%)",
                        end="",
                        flush=True,
                    )
            print()
    except KeyboardInterrupt:
        logging.error("Benchmark interrupted by user")
        raise
    except Exception as exc:
        logging.error("Multiprocessing pool failed: %s", exc)
        raise

    elapsed_all = time.perf_counter() - start_all
    return all_results, elapsed_all


# ── Reporting helpers ─────────────────────────────────────────────────────────


def _print_per_cell_table(results: list[dict], iterations: int) -> None:
    print("\n" + "=" * 120)
    print(f"PER-CELL RESULTS  (each cell aggregates {iterations} iterations)")
    print("=" * 120)
    header = f"{'IMDb ID':<12} {'Title':<35} {'Configuration':<16} {'OK':>5} {'Total':>6} {'Mean(s)':>10} {'Std(s)':>10} {'Med(s)':>10} {'IQR':>10} {'Min':>8} {'Max':>8}"
    print(header)
    print("-" * len(header))

    from collections import defaultdict

    cells = defaultdict(list)
    for r in results:
        cells[(r["imdb_id"], r["config"])].append(r)

    for (imdb_id, config_name), cell_results in sorted(cells.items()):
        successes = [r for r in cell_results if r["success"]]
        success_count = len(successes)
        total_attempts = len(cell_results)
        title_display = (successes[0]["title"] if successes else "N/A")[:34]

        if success_count > 0:
            times = [r["time"] for r in successes]
            mean_val = statistics.mean(times)
            stdev_val = statistics.stdev(times) if len(times) > 1 else 0.0
            median_val = statistics.median(times)
            sorted_t = sorted(times)
            q1_idx = int(0.25 * len(times))
            q3_idx = int(0.75 * len(times))
            # Note: IQR with n=7 uses index-based quartiles (not interpolated).
            # For small samples, treat IQR as indicative, not precise.
            iqr_val = sorted_t[q3_idx] - sorted_t[q1_idx] if len(times) > 1 else 0.0
            min_val = sorted_t[0]
            max_val = sorted_t[-1]
            mean_str = f"{mean_val:.3f}"
            stdev_str = f"{stdev_val:.3f}"
            med_str = f"{median_val:.3f}"
            iqr_str = f"{iqr_val:.3f}"
            min_str = f"{min_val:.3f}"
            max_str = f"{max_val:.3f}"
        else:
            mean_str = stdev_str = med_str = iqr_str = min_str = max_str = "N/A"

        success_pct = f"{success_count}/{total_attempts}"
        print(
            f"{imdb_id:<12} {title_display:<35} {config_name:<16} {success_pct:>5} "
            f"{total_attempts:>6} {mean_str:>10} {stdev_str:>10} {med_str:>10} {iqr_str:>10} {min_str:>8} {max_str:>8}"
        )
    print()


def _print_summary_table(results: list[dict], iterations: int) -> None:
    print("\n" + "=" * 120)
    print("AGGREGATED SUMMARY  (grouped by protocol configuration across all IMDb IDs)")
    print("=" * 120)
    header = f"{'Configuration':<16} {'Cells':>6} {'Total':>8} {'Success':>8} {'Mean(s)':>12} {'Stdev':>10} {'Median':>10} {'IQR':>10} {'95% CI':>22} {'vs Baseline':>13}"
    print(header)
    print("-" * len(header))

    from collections import defaultdict

    cell_success_times: dict[tuple, list[float]] = defaultdict(list)
    for r in results:
        if r["success"]:
            cell_success_times[(r["imdb_id"], r["config"])].append(r["time"])

    cell_rep_by_cfg: dict[str, list[float]] = defaultdict(list)
    for (imdb_id, config_name), times in cell_success_times.items():
        if len(times) >= 3:
            rep = statistics.median(times)
        else:
            rep = statistics.mean(times) if times else 0.0
        cell_rep_by_cfg[config_name].append(rep)

    baseline_mean = None
    if "HTTP/3" in cell_rep_by_cfg and cell_rep_by_cfg["HTTP/3"]:
        baseline_mean = statistics.mean(cell_rep_by_cfg["HTTP/3"])

    cells_total = len(IMDB_IDS)

    for cfg in [c["name"] for c in CONFIGS]:
        reps = cell_rep_by_cfg[cfg]
        success_cells = len(reps)
        total_attempts = cells_total * iterations

        if success_cells == 0:
            print(
                f"{cfg:<16} {cells_total:>6} {total_attempts:>8} {0:>8} {'N/A':>12} {'N/A':>10} {'N/A':>10} {'N/A':>10} {'N/A':>22} {'N/A':>13}"
            )
            continue

        mean_val = statistics.mean(reps)
        stdev_val = statistics.stdev(reps) if success_cells > 1 else 0.0
        median_val = statistics.median(reps)
        sorted_reps = sorted(reps)
        q1_idx = int(0.25 * success_cells)
        q3_idx = int(0.75 * success_cells)
        iqr_val = (
            sorted_reps[q3_idx] - sorted_reps[q1_idx] if success_cells > 1 else 0.0
        )

        t_val = 2.45 if success_cells < 10 else 2.26
        ci_half = t_val * stdev_val / (success_cells**0.5) if success_cells > 1 else 0.0
        ci_str = f"{mean_val - ci_half:.3f} – {mean_val + ci_half:.3f}"

        comparison = ""
        if baseline_mean and cfg != "HTTP/3":
            pct = ((mean_val - baseline_mean) / baseline_mean) * 100
            comparison = f"(+{pct:.1f}%)"

        print(
            f"{cfg:<16} {cells_total:>6} {total_attempts:>8} {success_cells:>8} "
            f"{mean_val:>12.3f} {stdev_val:>10.3f} {median_val:>10.3f} {iqr_val:>10.3f} "
            f"{ci_str:>22} {comparison:>13}"
        )
    print()


def log_environment() -> None:
    try:
        import importlib.metadata

        niquests_ver = importlib.metadata.version("niquests")
    except Exception:
        niquests_ver = "unknown"
    logging.info("Python %s on %s", sys.version.split()[0], platform.platform())
    logging.info("niquests: %s", niquests_ver)
    try:
        import imdbinfo

        logging.info(
            "imdbinfo version: %s", getattr(imdbinfo, "__version__", "unknown")
        )
    except Exception:
        pass


# ── Entry point ───────────────────────────────────────────────────────────────


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Dual-mode benchmark for imdbinfo library: "
        "warm (in-process, protocol overhead) vs cold (multiprocessing, first-call latency)"
    )
    parser.add_argument(
        "--mode",
        choices=["warm", "cold"],
        default="cold",
        help="Benchmark mode: 'warm' measures protocol overhead with in-process sequential calls; "
        "'cold' measures first-call latency with process isolation (default: cold)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducibility (default: none)",
    )
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)
        logging.info("Using random seed: %d", args.seed)

    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.mode == "warm":
        print("Mode: warm (in-process, sequential)")
    else:
        print("Mode: cold (multiprocessing, isolated)")

    print("\n=== Multiprocessing Protocol Benchmark ===")
    print(
        f"Total tasks: {len(IMDB_IDS)} IDs × {len(CONFIGS)} configs × {ITERATIONS} iterations = {len(IMDB_IDS) * len(CONFIGS) * ITERATIONS}"
    )

    # ── Environment metadata ──
    log_environment()

    # Set start method for cold mode (must be before Pool creation)
    if args.mode == "cold":
        multiprocessing.set_start_method("spawn", force=True)

    # ── Build task list ──
    tasks = []
    for imdb_id in IMDB_IDS:
        for cfg in CONFIGS:
            for iteration in range(1, ITERATIONS + 1):
                tasks.append(
                    {
                        "imdb_id": imdb_id,
                        "config": cfg,
                        "iteration": iteration,
                    }
                )
    random.shuffle(tasks)
    logging.info("Task queue shuffled: %d tasks", len(tasks))

    # ── Execute in selected mode ──
    try:
        if args.mode == "warm":
            results, elapsed_all, waf_time = run_warm_mode(tasks)
        else:
            results, elapsed_all = run_cold_mode(tasks)
            waf_time = None
    except KeyboardInterrupt:
        logging.error("Benchmark interrupted by user")
        return 1

    logging.info("All processes completed in %.2fs (wall-clock)", elapsed_all)

    # ── Reporting ──
    _print_per_cell_table(results, ITERATIONS)
    _print_summary_table(results, ITERATIONS)

    # ── Exit metrics ──
    total_runs = len(results)
    successful_runs = sum(1 for r in results if r["success"])
    failure_runs = total_runs - successful_runs
    unique_workers = len(set(r["pid"] for r in results if r.get("pid")))

    print("=" * 120)
    print("EXECUTION METRICS:")
    print(f"  Wall-clock time:   {elapsed_all:.2f}s")
    if args.mode == "warm":
        print("  Workers spawned:   1 (main process)")
    else:
        print(f"  Workers spawned:   {unique_workers} processes")
    print(f"  Total runs:        {total_runs}")
    print(
        f"  Successful runs:   {successful_runs} ({100 * successful_runs / total_runs:.1f}%)"
    )
    print(
        f"  Failed runs:       {failure_runs} ({100 * failure_runs / total_runs:.1f}%)"
    )
    print("=" * 120)

    if waf_time is not None:
        print(f"WAF solve (first call) time: {waf_time:.3f} seconds")

    from collections import defaultdict

    cell_success_map = defaultdict(list)
    for r in results:
        cell_success_map[(r["imdb_id"], r["config"])].append(r["success"])
    cells_with_any_success = sum(
        1 for successes in cell_success_map.values() if any(successes)
    )
    total_cells = len(IMDB_IDS) * len(CONFIGS)
    success_rate_cell = cells_with_any_success / total_cells if total_cells else 0.0
    print(
        f"Cell success rate: {cells_with_any_success}/{total_cells} ({success_rate_cell * 100:.1f}%)"
    )
    print("=" * 120)

    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main())
