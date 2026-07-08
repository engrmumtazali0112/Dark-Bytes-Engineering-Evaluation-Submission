#!/usr/bin/env python
"""
Lightweight polling monitor for local dev — prints DB/cache/Redis health
every N seconds so you can watch it react during scripts/load_test.py runs.
Run: python scripts/monitoring.py
"""
import os
import time
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'darkbytes.settings')
django.setup()

from chat.services import PerformanceMonitor

POLL_SECONDS = 5


def main():
    print("Monitoring... Ctrl+C to stop")
    try:
        while True:
            cache_metrics = PerformanceMonitor.check_cache_metrics()
            redis_info = PerformanceMonitor.monitor_redis()
            print(f"[cache] {cache_metrics}  [redis] {redis_info}")
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
