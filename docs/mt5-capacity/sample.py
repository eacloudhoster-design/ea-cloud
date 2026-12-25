"""Read-only Linux cgroup v2 sampler. Arguments are explicit unit names.
Output identifies units by argument position. Keep the mapping private.
"""
import argparse
import json
from pathlib import Path
import subprocess
import time


def read(unit):
    group = subprocess.check_output(
        ['systemctl', 'show', '--property=ControlGroup', '--value', '--', unit],
        text=True).strip()
    if not group or group == '/':
        return None
    root = Path('/sys/fs/cgroup') / group.lstrip('/')
    try:
        cpu = dict(line.split() for line in (root / 'cpu.stat').read_text().splitlines())
        return (root.stat().st_ino, int(cpu['usage_usec']), time.monotonic(),
                int((root / 'memory.current').read_text()),
                int((root / 'memory.swap.current').read_text()))
    except FileNotFoundError:
        return None


def summarize(prev, now):
    if not now:
        return dict(status='unavailable')
    core = None
    if prev and prev[0] == now[0] and prev[1] <= now[1] and now[2] > prev[2]:
        core = round((now[1] - prev[1]) / (now[2] - prev[2]) / 1e6, 4)
    return dict(cores=core, memory_bytes=now[3], swap_bytes=now[4])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('units', nargs='+')
    parser.add_argument('--samples', type=int, default=61)
    parser.add_argument('--interval', type=int, default=10)
    args = parser.parse_args()
    if args.interval < 1 or args.samples < 2 or len(set(args.units)) != len(args.units):
        parser.error('Use unique units, at least two samples and a positive interval')
    prev = [None] * len(args.units)
    for i in range(args.samples):
        if i:
            time.sleep(args.interval)
        now = [read(unit) for unit in args.units]
        print(json.dumps(dict(epoch=time.time(), units=list(map(summarize, prev, now)))), flush=True)
        prev = now
