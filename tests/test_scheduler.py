from datetime import datetime, timezone

from apscheduler.triggers.interval import IntervalTrigger


def add_enabled_test(app, interval=3600):
    with app.state.database.connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO tests
                (name, query, desired_result, test_type_id, user_id, area_name,
                 enabled, run_time_utc, interval_seconds)
            VALUES ('Scheduled', '[out:json];node(1);out count;', 1, ?, 1,
                    'Area', 1, '2099-01-01T00:00:00Z', ?)
            """,
            (app.state.database.count_type_id(), interval),
        )
        return cursor.lastrowid


def test_schedule_rebuild_update_and_disable(app):
    test_id = add_enabled_test(app)
    scheduler = app.state.scheduler
    scheduler.scheduler.start(paused=True)
    try:
        scheduler.rebuild()
        job = scheduler.scheduler.get_job(f"test-{test_id}")
        assert isinstance(job.trigger, IntervalTrigger)
        assert job.trigger.interval.total_seconds() == 3600
        assert job.misfire_grace_time == 1
        assert job.trigger.start_date == datetime(2099, 1, 1, tzinfo=timezone.utc)

        with app.state.database.connect() as connection:
            connection.execute(
                "UPDATE tests SET interval_seconds = 7200 WHERE id = ?", (test_id,)
            )
            test = connection.execute("SELECT * FROM tests WHERE id = ?", (test_id,)).fetchone()
        scheduler.schedule(test)
        job = scheduler.scheduler.get_job(f"test-{test_id}")
        assert job.trigger.interval.total_seconds() == 7200

        with app.state.database.connect() as connection:
            connection.execute("UPDATE tests SET enabled = 0 WHERE id = ?", (test_id,))
            test = connection.execute("SELECT * FROM tests WHERE id = ?", (test_id,)).fetchone()
        scheduler.schedule(test)
        assert scheduler.scheduler.get_job(f"test-{test_id}") is None
    finally:
        scheduler.stop()
