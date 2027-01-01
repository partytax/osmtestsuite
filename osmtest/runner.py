import json
import random
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timezone

import requests


UTC_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


@dataclass
class RunOutcome:
    state: str
    result: str | None = None
    error: str | None = None


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )


def parse_count(payload):
    """Return Overpass's total count, or raise ValueError for any other result."""
    if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
        raise ValueError("The JSON response does not contain an elements array.")
    if not payload["elements"] or not isinstance(payload["elements"][0], dict):
        raise ValueError("The JSON response does not contain a count element.")
    tags = payload["elements"][0].get("tags")
    if not isinstance(tags, dict) or "total" not in tags:
        raise ValueError("The count element does not contain a total tag.")
    total = tags["total"]
    if isinstance(total, bool) or not isinstance(total, (int, str)):
        raise ValueError("The total tag is not an integer.")
    if isinstance(total, str) and not re.fullmatch(r"[+-]?\d+", total):
        raise ValueError("The total tag is not an integer.")
    return int(total)


class Runner:
    def __init__(self, database):
        self.database = database
        self._locks = {}
        self._locks_guard = threading.Lock()

    def _lock_for(self, test_id):
        with self._locks_guard:
            return self._locks.setdefault(test_id, threading.Lock())

    def is_running(self, test_id):
        lock = self._lock_for(test_id)
        if lock.acquire(blocking=False):
            lock.release()
            return False
        return True

    def run_test(self, test_id):
        lock = self._lock_for(test_id)
        if not lock.acquire(blocking=False):
            return RunOutcome("skipped")
        try:
            with self.database.connect() as connection:
                test = connection.execute(
                    "SELECT * FROM tests WHERE id = ?", (test_id,)
                ).fetchone()
                if test is None:
                    return RunOutcome("missing")
                if not test["enabled"]:
                    return RunOutcome("disabled")
                endpoints = connection.execute(
                    "SELECT id, name, url FROM overpass_endpoints"
                ).fetchall()

            if endpoints:
                endpoint = random.choice(endpoints)
                result, actual, error = self._execute(test, endpoint)
                endpoint_id = endpoint["id"]
            else:
                result = "Error"
                actual = None
                error = "No Overpass endpoints are configured."
                endpoint_id = None

            with self.database.connect() as connection:
                # A test delete uses this lock, but its endpoint can be deleted
                # independently while the HTTP request is in flight.
                connection.execute(
                    """
                    INSERT INTO runs
                        (completed_at, test_id, desired_result, actual_result,
                         result, error_text, endpoint_id)
                    VALUES (?, ?, ?, ?, ?, ?,
                        (SELECT id FROM overpass_endpoints WHERE id = ?))
                    """,
                    (
                        utc_now(),
                        test_id,
                        test["desired_result"],
                        actual,
                        result,
                        error,
                        endpoint_id,
                    ),
                )
            return RunOutcome("completed", result, error)
        finally:
            lock.release()

    def delete_test(self, test_id):
        """Delete only while idle. Return False when an active run owns the lock."""
        lock = self._lock_for(test_id)
        if not lock.acquire(blocking=False):
            return False
        try:
            with self.database.connect() as connection:
                connection.execute("DELETE FROM tests WHERE id = ?", (test_id,))
            return True
        finally:
            lock.release()

    @staticmethod
    def _execute(test, endpoint):
        response = None
        try:
            response = requests.post(
                endpoint["url"],
                data={"data": test["query"]},
                timeout=(10, 60),
                headers={"User-Agent": "osmtest/0.1 (OpenStreetMap test runner)"},
            )
            body = response.text
            if not response.ok:
                return (
                    "Error",
                    None,
                    f"HTTP {response.status_code} {response.reason}\n{body}",
                )
            try:
                payload = response.json()
            except (requests.exceptions.JSONDecodeError, json.JSONDecodeError) as error:
                return "Error", None, f"Invalid JSON response: {error}\n{body}"
            try:
                actual = parse_count(payload)
            except ValueError as error:
                return "Error", None, f"Invalid count response: {error}\n{body}"
            if actual == test["desired_result"]:
                return "Pass", actual, None
            return "Fail", actual, None
        except requests.RequestException as error:
            detail = f"{type(error).__name__}: {error}"
            if response is not None:
                detail += f"\n{response.text}"
            return "Error", None, detail
        except Exception as error:
            # A malformed server response must become an Error run, not kill a job.
            detail = f"{type(error).__name__}: {error}"
            if response is not None:
                detail += f"\n{response.text}"
            return "Error", None, detail
