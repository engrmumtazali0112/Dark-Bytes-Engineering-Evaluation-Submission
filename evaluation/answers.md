# Dark Bytes Engineering Evaluation — Written Answers

**Candidate:** Mumtaz | **Role:** Python/Django Developer | **Time:** 30 mins
(Short-form per assessment rules — see the `chat/` app and `chat/tests/` for the working implementation of these answers.)

## Scenario 1 — Production Fire

**1. Top 3 suspected causes**
- DB CPU at 92% is most likely driven by the new "last seen" and delivery-status features writing to the DB on nearly every user action.
- WebSocket connections triggering frequent presence/status updates without batching, multiplying write load.
- Celery queue backing up because notification/status tasks are blocked waiting on the same saturated DB, not because of Celery itself.

**2. What do you investigate first**
Check active DB queries (`pg_stat_activity` / slow query log) to see which query is consuming CPU — almost certainly the last-seen or delivery-status writes given the deploy timing. See `scripts/debug_performance.py`.

**3. What would you temporarily disable**
Disable "last seen" updates and delivery-status writes first (non-critical, high write-frequency). Keep core chat + WebSocket connections alive.

## Scenario 2 — Hidden Bug

Issues found in the original snippet (see `chat/services.py` and `chat/tests/test_scenario2.py` for the fix + regression tests):

- Asymmetric cache key (`chat_{sender}_{receiver}` ≠ `chat_{receiver}_{sender}`) — explains "latest message missing" from the other participant's side. Fixed in `chat/cache_utils.py` with a sorted, order-independent key.
- No `transaction.atomic()` / `on_commit()` — cache/notification could fire before the DB row is actually committed. Fixed with `transaction.on_commit()`.
- `cache.set()` had no TTL/error handling. Fixed with a `try/except` + explicit timeout.
- `send_notification.delay()` had no retry policy. Fixed with `bind=True, max_retries=3` and exponential backoff in `chat/tasks.py`.

## Scenario 3 — Scaling Decision (10k → 1M users/day)

**Priority: DB optimization.** Caching, async tasks, and WebSockets all ultimately read/write the DB — if it can't scale, optimizing the others just shifts the bottleneck. Indexing, connection pooling, and read replicas unblock the other three areas. See `chat/tests/test_scenario3.py` for the leverage model behind this choice.

## Scenario 4 — Senior Engineer Test

Ranked from biggest production risk to lowest (see `chat/tests/test_scenario4.py`):

1. **Blocking API calls** — directly causes request pile-ups and cascading timeouts.
2. **Missing DB indexes** — degrades every dependent query as data grows; hard to fix mid-fire.
3. **Poor exception handling** — causes silent failures/data loss that go undetected.
4. **Bad query optimization** — compounds with missing indexes, but easier to catch via profiling.
5. **No caching** — adds load but rarely causes outages on its own.
