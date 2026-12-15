#!/usr/bin/env python3
"""System health monitor for Linux.

Checks CPU, memory, disk and the number of running processes. When a value is
above its threshold, an ALERT line goes to the console and to a log file.

  python3 system_health.py                    # one check
  python3 system_health.py --interval 30      # repeat every 30 seconds
  python3 system_health.py --cpu 70 --disk 90 # custom thresholds

Exit code (single check): 0 = healthy, 1 = at least one alert.
"""
import argparse
import logging
import os
import shutil
import sys
import time


def parse_cpu(stat_text):
    """Return (idle, total) ticks from the first line of /proc/stat."""
    # user nice system idle iowait irq softirq steal (guest is already in user)
    values = [int(v) for v in stat_text.splitlines()[0].split()[1:9]]
    return values[3] + values[4], sum(values)


def cpu_percent(sample_seconds=1.0):
    """CPU counters only ever increase, so usage needs two samples."""
    with open("/proc/stat") as f:
        idle1, total1 = parse_cpu(f.read())
    time.sleep(sample_seconds)
    with open("/proc/stat") as f:
        idle2, total2 = parse_cpu(f.read())
    total = total2 - total1
    return 100.0 * (total - (idle2 - idle1)) / total if total else 0.0


def parse_memory(meminfo_text):
    """Return used memory %. MemAvailable counts reclaimable cache as free."""
    info = {}
    for line in meminfo_text.splitlines():
        key, value = line.split(":")
        info[key] = int(value.split()[0])
    return 100.0 * (info["MemTotal"] - info["MemAvailable"]) / info["MemTotal"]


def memory_percent():
    with open("/proc/meminfo") as f:
        return parse_memory(f.read())


def disk_percent(path):
    usage = shutil.disk_usage(path)
    return 100.0 * usage.used / (usage.used + usage.free)


def process_count():
    """Every running process has a numbered folder in /proc."""
    return sum(name.isdigit() for name in os.listdir("/proc"))


def find_alerts(metrics, limits):
    return [name for name, value in metrics.items() if value > limits[name]]


def check(args):
    metrics = {
        "CPU %": cpu_percent(),
        "Memory %": memory_percent(),
        "Disk %": disk_percent(args.path),
        "Processes": process_count(),
    }
    limits = {
        "CPU %": args.cpu,
        "Memory %": args.memory,
        "Disk %": args.disk,
        "Processes": args.processes,
    }
    alerts = find_alerts(metrics, limits)
    for name, value in metrics.items():
        if name in alerts:
            logging.warning("ALERT %s = %.1f (limit %s)", name, value, limits[name])
        else:
            logging.info("OK    %s = %.1f (limit %s)", name, value, limits[name])
    return alerts


def main():
    p = argparse.ArgumentParser(description="Linux system health monitor")
    p.add_argument("--cpu", type=float, default=80, help="CPU %% limit")
    p.add_argument("--memory", type=float, default=80, help="memory %% limit")
    p.add_argument("--disk", type=float, default=80, help="disk %% limit")
    p.add_argument("--processes", type=int, default=500, help="process count limit")
    p.add_argument("--path", default="/", help="disk path to check")
    p.add_argument("--interval", type=float, default=0, help="repeat every N seconds")
    p.add_argument("--log", default="system_health.log", help="log file")
    args = p.parse_args()

    if not os.path.exists("/proc/stat"):
        sys.exit("This script needs Linux (/proc was not found).")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(args.log)],
    )
    try:
        while True:
            alerts = check(args)
            if args.interval <= 0:
                return 1 if alerts else 0
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
