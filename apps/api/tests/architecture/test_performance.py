"""Performance and N+1 query prevention tests."""
import time
from contextlib import contextmanager

from sqlalchemy import event


@contextmanager
def count_queries(engine):
    queries: list[str] = []

    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        queries.append(statement)

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        yield queries
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)


def test_health_endpoint_latency(client):
    client.get("/health")
    durations = []
    for _ in range(5):
        start = time.perf_counter()
        resp = client.get("/health")
        durations.append((time.perf_counter() - start) * 1000)
        assert resp.status_code == 200
    avg_ms = sum(durations) / len(durations)
    assert avg_ms < 50.0, f"Average health latency too high: {avg_ms:.2f}ms"


def test_items_list_n_plus_one_prevention(client, auth_headers, engine):
    for i in range(12):
        resp = client.post(
            "/api/items/",
            headers=auth_headers,
            json={"title": f"Item #{i}", "description": "Benchmark item"},
        )
        assert resp.status_code == 201

    with count_queries(engine) as queries:
        resp = client.get("/api/items/", headers=auth_headers)
        assert resp.status_code == 200
        assert len(resp.json()) == 12

    assert len(queries) <= 6, f"Potential N+1 query issue: {len(queries)} queries executed"
