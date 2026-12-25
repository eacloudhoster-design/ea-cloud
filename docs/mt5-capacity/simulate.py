"""Offline queue model. No broker, SDK, network or application imports."""
import csv
import heapq
import json
import math
import random
import resource
import subprocess
import sys
import time

TIERS = (10, 25, 50, 100, 250, 500, 1000)


def run(n, lanes):
    start = time.process_time()
    rng = random.Random(42)
    # One master. Followers on two servers intentionally reuse login numbers.
    accounts = [(i % 2, i // 2) for i in range(n - 1)]
    ready = dict.fromkeys(accounts, 0)
    slots = [0] * lanes
    seen, executed = set(), set()
    latency = []
    rejected = lost = duplicates = delayed = 0
    # Ten spaced events followed by a burst of ten, each delivered twice.
    queues = {a: [] for a in accounts}
    for seq in range(20):
        at = seq * 5000 if seq < 10 else 50000 + (seq - 10) * 100
        for a in accounts:
            key = (a, seq)
            for delivery in range(2):
                if key in seen:
                    duplicates += 1
                    continue
                seen.add(key)
                heapq.heappush(queues[a], (seq, at))
    pending = [(0, a) for a in accounts]
    heapq.heapify(pending)
    while pending:
        when, a = heapq.heappop(pending)
        begin = max(when, slots[0])
        if a == accounts[0] and 50000 <= begin < 53000:
            delayed += 1
            heapq.heappush(pending, (53000, a))
            continue
        seq, at = heapq.heappop(queues[a])
        assert begin >= max(at, ready[a])
        end = begin + rng.randint(50, 150)
        if rng.random() < .01:
            rejected += 1
        else:
            assert (a, seq) not in executed
            executed.add((a, seq))
            if rng.random() < .02:
                lost += 1
                end += 500  # read-back after lost ACK, no second submission
            latency.append(end - at)
        heapq.heapreplace(slots, end)
        ready[a] = end
        if queues[a]:
            heapq.heappush(pending, (max(end, queues[a][0][1]), a))
    total = 20 * (n - 1)
    assert len(executed) + rejected == duplicates == len(seen) == total
    latency.sort()
    pct = [latency[math.ceil(len(latency) * p / 100) - 1] for p in (50, 95, 99)]
    return dict(accounts=n, lanes=lanes, intents=total, rejected=rejected,
                ack_reconciled=lost, duplicates_dropped=duplicates, reconnect_waits=delayed,
                p50_ms=pct[0], p95_ms=pct[1], p99_ms=pct[2],
                modeled_payload_KiB=2 * (total + lost),
                python_cpu_ms=round(1000 * (time.process_time() - start), 2),
                python_peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                rand_at_six=200 * math.ceil(n / 6), rand_at_three=200 * math.ceil(n / 3))


if __name__ == '__main__':
    if len(sys.argv) == 3:
        print(json.dumps(run(int(sys.argv[1]), int(sys.argv[2]))))
    else:
        writer = None
        for tier in TIERS:
            for width in (4, 32):
                row = json.loads(subprocess.check_output(
                    [sys.executable, __file__, str(tier), str(width)]))
                if writer is None:
                    writer = csv.DictWriter(sys.stdout, row, lineterminator='\n')
                    writer.writeheader()
                writer.writerow(row)
