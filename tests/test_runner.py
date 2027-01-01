import os

import pytest

from osmtest.runner import parse_count


def add_test(app, enabled=1, desired=1):
    with app.state.database.connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO tests
                (name, query, desired_result, test_type_id, user_id, area_name,
                 enabled, run_time_utc, interval_seconds)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Small query",
                "[out:json];node(1);out count;",
                desired,
                app.state.database.count_type_id(),
                1,
                "Whole map",
                enabled,
                "2099-01-01T00:00:00Z",
                86400,
            ),
        )
        return cursor.lastrowid


def test_parse_count():
    assert parse_count({"elements": [{"tags": {"total": "12"}}]}) == 12
    assert parse_count({"elements": [{"tags": {"total": 0}}]}) == 0
    for invalid in (
        None,
        {},
        {"elements": []},
        {"elements": [{}]},
        {"elements": [{"tags": {"total": "1.5"}}]},
        {"elements": [{"tags": {"total": True}}]},
        {"elements": [{"tags": {"total": []}}]},
    ):
        with pytest.raises(ValueError):
            parse_count(invalid)


def test_empty_endpoint_list_creates_error_run(app):
    test_id = add_test(app)
    outcome = app.state.runner.run_test(test_id)
    assert outcome.state == "completed"
    assert outcome.result == "Error"
    with app.state.database.connect() as connection:
        run = connection.execute("SELECT * FROM runs").fetchone()
        assert "No Overpass endpoints" in run["error_text"]
        assert run["desired_result"] == 1
        assert run["actual_result"] is None
        assert run["endpoint_id"] is None


def test_failed_run_records_desired_and_actual_counts(app, monkeypatch):
    with app.state.database.connect() as connection:
        connection.execute(
            "INSERT INTO overpass_endpoints (name, url) VALUES (?, ?)",
            ("main", "https://example.test/interpreter"),
        )
    test_id = add_test(app, desired=1)

    class Response:
        ok = True
        text = '{"elements":[{"tags":{"total":"0"}}]}'

        @staticmethod
        def json():
            return {"elements": [{"tags": {"total": "0"}}]}

    monkeypatch.setattr(
        "osmtest.runner.requests.post", lambda *args, **kwargs: Response()
    )
    outcome = app.state.runner.run_test(test_id)

    assert outcome.state == "completed"
    assert outcome.result == "Fail"
    with app.state.database.connect() as connection:
        run = connection.execute("SELECT * FROM runs").fetchone()
        assert run["desired_result"] == 1
        assert run["actual_result"] == 0


def test_disabled_test_does_not_create_run(app):
    test_id = add_test(app, enabled=0)
    outcome = app.state.runner.run_test(test_id)
    assert outcome.state == "disabled"
    with app.state.database.connect() as connection:
        assert connection.execute("SELECT count(*) FROM runs").fetchone()[0] == 0


def test_locked_run_is_skipped_and_delete_is_refused(app):
    test_id = add_test(app)
    lock = app.state.runner._lock_for(test_id)
    lock.acquire()
    try:
        assert app.state.runner.run_test(test_id).state == "skipped"
        assert not app.state.runner.delete_test(test_id)
    finally:
        lock.release()
    assert app.state.runner.delete_test(test_id)


def test_cascade_and_endpoint_set_null(app):
    with app.state.database.connect() as connection:
        connection.execute(
            "INSERT INTO overpass_endpoints (name, url) VALUES ('main', 'https://example.test/interpreter')"
        )
        endpoint_id = connection.execute(
            "SELECT id FROM overpass_endpoints"
        ).fetchone()[0]
    test_id = add_test(app)
    with app.state.database.connect() as connection:
        connection.execute(
            "INSERT INTO runs (completed_at, test_id, result, endpoint_id) VALUES (?, ?, 'Pass', ?)",
            ("2026-01-01T00:00:00Z", test_id, endpoint_id),
        )
        connection.execute("DELETE FROM overpass_endpoints WHERE id = ?", (endpoint_id,))
        assert connection.execute("SELECT endpoint_id FROM runs").fetchone()[0] is None
        connection.execute("DELETE FROM tests WHERE id = ?", (test_id,))
        assert connection.execute("SELECT count(*) FROM runs").fetchone()[0] == 0


def test_endpoint_deleted_during_request_preserves_run(app, monkeypatch):
    with app.state.database.connect() as connection:
        connection.execute(
            "INSERT INTO overpass_endpoints (name, url) VALUES (?, ?)",
            ("main", "https://example.test/interpreter"),
        )
    test_id = add_test(app)

    def execute_and_delete_endpoint(test, endpoint):
        with app.state.database.connect() as connection:
            connection.execute(
                "DELETE FROM overpass_endpoints WHERE id = ?", (endpoint["id"],)
            )
        return "Pass", 1, None

    monkeypatch.setattr(app.state.runner, "_execute", execute_and_delete_endpoint)
    outcome = app.state.runner.run_test(test_id)

    assert outcome.state == "completed"
    assert outcome.result == "Pass"
    with app.state.database.connect() as connection:
        run = connection.execute("SELECT * FROM runs").fetchone()
        assert run["result"] == "Pass"
        assert run["desired_result"] == 1
        assert run["actual_result"] == 1
        assert run["endpoint_id"] is None


@pytest.mark.live
@pytest.mark.skipif(
    os.environ.get("RUN_OVERPASS_INTEGRATION") != "1",
    reason="set RUN_OVERPASS_INTEGRATION=1 to make one low-impact real Overpass request",
)
def test_real_overpass_count(app):
    with app.state.database.connect() as connection:
        connection.execute(
            "INSERT INTO overpass_endpoints (name, url) VALUES (?, ?)",
            ("overpass-api.de", "https://overpass-api.de/api/interpreter"),
        )
    test_id = add_test(app, desired=1)
    outcome = app.state.runner.run_test(test_id)
    assert outcome.state == "completed"
    assert outcome.result == "Pass", outcome.error
