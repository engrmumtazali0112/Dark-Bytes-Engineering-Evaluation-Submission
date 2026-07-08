#!/usr/bin/env python
"""
Debug script for the Scenario 1 production-fire investigation.
Run: python scripts/debug_performance.py
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'darkbytes.settings')
django.setup()

from django.db import connection
from chat.services import PerformanceMonitor


def analyze_production_fire():
    print("=" * 50)
    print("PRODUCTION FIRE ANALYSIS")
    print("=" * 50)

    print("\n1. TABLE SCAN STATS")
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT schemaname, relname, seq_scan, seq_tup_read, idx_scan, idx_tup_fetch
            FROM pg_stat_user_tables
            WHERE relname IN ('chat_message', 'chat_userstatus')
        """)
        for row in cursor.fetchall():
            print(f"Table: {row[1]}  seq_scan={row[2]}  idx_scan={row[4]}")

    print("\n2. EXISTING INDEXES ON chat_message")
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT indexname FROM pg_indexes WHERE tablename = 'chat_message'
        """)
        for row in cursor.fetchall():
            print(f"  - {row[0]}")

    print("\n3. SLOW QUERIES (requires pg_stat_statements)")
    for query in PerformanceMonitor.check_db_performance()[:5]:
        print(f"  {query[0][:100]}...  avg={query[2]:.2f}ms  calls={query[1]}")

    print("\n4. CACHE METRICS")
    print(PerformanceMonitor.check_cache_metrics())

    print("\n5. REDIS STATUS")
    print(PerformanceMonitor.monitor_redis())

    print("\n6. RECOMMENDATIONS")
    print("- Confirm composite index (sender, receiver, created_at) is actually used")
    print("- Disable 'last seen' + delivery-status writes temporarily")
    print("- Move presence/last-seen tracking to Redis with a short TTL instead of Postgres")
    print("- Add read replica for chat history reads once DB CPU stabilizes")


if __name__ == "__main__":
    analyze_production_fire()
