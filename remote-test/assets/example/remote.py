"""Small CPU comparison demonstrating remote execution and bounded diagnostics."""
import json
import os
from pathlib import Path
import shlex
import signal
import statistics
import subprocess
import sys
import time


def worker(case):
    n = 100000
    samples = []
    for iteration in range(10):
        start = time.perf_counter_ns()
        value = sum(range(n)) if case == "baseline" else n * (n - 1) // 2
        elapsed = time.perf_counter_ns() - start
        assert value == 4999950000
        print(f"iteration={iteration} ns={elapsed} value={value}", flush=True)
        if iteration >= 2:
            samples.append(elapsed)
    print(f"RESULT mean_ns={statistics.mean(samples):.1f} samples=8 check=PASS", flush=True)


def run_case(case, cfg, root):
    command = shlex.join([cfg["python"], str(root / "remote.py"), "--worker", case])
    env_file = cfg.get("envFile", "")
    if env_file:
        if not Path(env_file).is_file():
            raise ValueError(f"Missing envFile: {env_file}")
        command = f"source {shlex.quote(env_file)} && {command}"
    log = root / f"{case}.log"
    with log.open("w") as output:
        proc = subprocess.Popen(["bash", "-c", command], stdout=output,
                                stderr=subprocess.STDOUT, start_new_session=True)
        try:
            rc = proc.wait(timeout=cfg["timeoutSeconds"])
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            return f"FAIL case={case} timeout log={log}", False
    result = []
    errors = []
    # Stream this run's log; do not recursively scan the remote filesystem.
    with log.open(errors="replace") as source:
        for line in source:
            line = line.strip()
            if line.startswith("RESULT "):
                result.append(line)
            if "Error" in line and len(errors) < 2:
                errors.append(line[:500])
    if rc != 0 or len(result) != 1:
        return f"FAIL case={case} rc={rc} log={log}\n" + "\n".join(errors), False
    return f"{case} rc=0 {result[0]} log={log}", True


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(sys.argv[2])
        return 0
    root = Path.cwd()
    lines = [f"run_id={root.name} metric=CPU calculation ns warmup=2 measured=8"]
    rc = 1
    try:
        cfg = json.loads((root / "config.json").read_text(encoding="utf-8-sig"))
        if not isinstance(cfg["timeoutSeconds"], (int, float)) or not 0 < cfg["timeoutSeconds"] <= 3600:
            raise ValueError("timeoutSeconds must be in (0, 3600]")
        for case in ("baseline", "candidate"):
            result, ok = run_case(case, cfg, root)
            lines.extend(result.splitlines())
            if not ok:
                break
        else:
            lines.append("PASS: 2 cases; correctness and process exits checked; no SDK changes")
            rc = 0
    except Exception as error:
        lines.append(f"FAIL driver={type(error).__name__}: {error}")
    finally:
        (root / "summary.log").write_text("\n".join(lines[:20]) + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
