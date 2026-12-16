import argparse
import math
import time
import urllib.parse
import urllib.request


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = math.ceil((p / 100.0) * len(ordered)) - 1
    idx = max(0, min(idx, len(ordered) - 1))
    return ordered[idx]


def run_bench(url: str, n: int, token: str | None = None) -> None:
    latencies_ms: list[float] = []
    sql_counts: list[int] = []
    statuses: dict[int, int] = {}

    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    for _ in range(n):
        req = urllib.request.Request(url, headers=headers, method="GET")
        t0 = time.perf_counter()
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp.read()
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            latencies_ms.append(elapsed_ms)

            code = resp.status
            statuses[code] = statuses.get(code, 0) + 1

            sql_hdr = resp.headers.get("X-SQL-Count")
            if sql_hdr is not None:
                try:
                    sql_counts.append(int(sql_hdr))
                except ValueError:
                    pass

    p50 = percentile(latencies_ms, 50)
    p95 = percentile(latencies_ms, 95)
    avg = sum(latencies_ms) / len(latencies_ms) if latencies_ms else 0.0

    print(f"URL: {url}")
    print(f"Requests: {n} | Statuses: {statuses}")
    print(f"Client latency ms -> avg={avg:.1f}, p50={p50:.1f}, p95={p95:.1f}")
    if sql_counts:
        print(
            f"X-SQL-Count -> min={min(sql_counts)}, max={max(sql_counts)}, "
            f"p95={percentile([float(x) for x in sql_counts], 95):.0f}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="HTTP benchmark with p50/p95 latency")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--path", required=True, help="Path + query, e.g. /api/v1/plantings?limit=20")
    parser.add_argument("--n", type=int, default=200)
    parser.add_argument("--token", default=None)
    args = parser.parse_args()

    full_url = urllib.parse.urljoin(args.base_url.rstrip("/") + "/", args.path.lstrip("/"))
    run_bench(full_url, args.n, args.token)


if __name__ == "__main__":
    main()