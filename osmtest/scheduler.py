from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger


class TestScheduler:
    def __init__(self, database, runner):
        self.database = database
        self.runner = runner
        self.scheduler = BackgroundScheduler(timezone=timezone.utc)

    def start(self):
        if not self.scheduler.running:
            self.scheduler.start()
            self.rebuild()

    def stop(self):
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    @staticmethod
    def job_id(test_id):
        return f"test-{test_id}"

    def remove(self, test_id):
        job_id = self.job_id(test_id)
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)

    def schedule(self, test):
        self.remove(test["id"])
        if not test["enabled"]:
            return
        start = datetime.fromisoformat(test["run_time_utc"].replace("Z", "+00:00"))
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        trigger = IntervalTrigger(
            seconds=test["interval_seconds"],
            start_date=start,
            timezone=timezone.utc,
        )
        self.scheduler.add_job(
            self.runner.run_test,
            args=[test["id"]],
            trigger=trigger,
            id=self.job_id(test["id"]),
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            # Ignore missed runs; one second permits ordinary scheduler jitter.
            misfire_grace_time=1,
        )

    def rebuild(self):
        for job in self.scheduler.get_jobs():
            job.remove()
        with self.database.connect() as connection:
            tests = connection.execute("SELECT * FROM tests").fetchall()
        for test in tests:
            self.schedule(test)
