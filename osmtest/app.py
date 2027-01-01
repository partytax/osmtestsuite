import atexit
import functools
import os
import re
import secrets
import sqlite3
import threading
import warnings
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit

from bottle import (
    Bottle,
    abort,
    redirect,
    request,
    response,
    static_file,
    template,
)

from .auth import (
    decode_session,
    encode_session,
    hash_invite_code,
    hash_password,
    verify_password,
)
from .db import Database
from .runner import Runner
from .scheduler import TestScheduler


PACKAGE_DIR = Path(__file__).resolve().parent
SESSION_COOKIE = "osmtest_session"
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )


def _environment_config():
    secret = os.environ.get(
        "SESSION_SECRET", "development-only-session-secret-change-me"
    )
    admin_password = os.environ.get("ADMIN_PASSWORD", "admin")
    production = os.environ.get("APP_ENV") == "production"
    return {
        "database_path": os.environ.get("DATABASE_PATH", "data/osmtest.db"),
        "session_secret": secret,
        "admin_username": os.environ.get("ADMIN_USERNAME", "admin"),
        "admin_password": admin_password,
        "scheduler_enabled": os.environ.get("SCHEDULER_ENABLED", "1") == "1",
        "cookie_secure": os.environ.get(
            "COOKIE_SECURE", "1" if production else "0"
        )
        == "1",
    }


def _user_path(username):
    return "/users/" + quote(username, safe="")


def create_app(overrides=None):
    config = _environment_config()
    if overrides:
        config.update(overrides)
    if not overrides or "session_secret" not in overrides:
        if "SESSION_SECRET" not in os.environ:
            warnings.warn(
                "SESSION_SECRET is not set; using an insecure development secret",
                stacklevel=2,
            )
    if not overrides or "admin_password" not in overrides:
        if "ADMIN_PASSWORD" not in os.environ:
            warnings.warn(
                "ADMIN_PASSWORD is not set; using the insecure development password",
                stacklevel=2,
            )
    if config["cookie_secure"] and (
        config["session_secret"] == "development-only-session-secret-change-me"
        or config["admin_password"] == "admin"
    ):
        raise RuntimeError("Set SESSION_SECRET and ADMIN_PASSWORD for production")

    database = Database(
        config["database_path"], config["admin_username"], config["admin_password"]
    )
    database.initialize()
    runner = Runner(database)
    scheduler = TestScheduler(database, runner)
    app = Bottle()
    app.state = type("State", (), {})()
    app.state.config = config
    app.state.database = database
    app.state.runner = runner
    app.state.scheduler = scheduler

    def get_session():
        if "osmtest.session" in request.environ:
            return request.environ["osmtest.session"]
        session = decode_session(
            request.cookies.get(SESSION_COOKIE), config["session_secret"]
        )
        if not isinstance(session.get("csrf"), str):
            session["csrf"] = secrets.token_urlsafe(32)
        request.environ["osmtest.session"] = session
        return session

    def current_user():
        session = get_session()
        user_id = session.get("user_id")
        username = session.get("username")
        if not isinstance(user_id, int) or not isinstance(username, str):
            return None
        if not isinstance(session.get("is_admin"), bool):
            # Sessions issued before admin roles were added learn their role once.
            with database.connect() as connection:
                user = connection.execute(
                    "SELECT is_admin FROM users WHERE id = ? AND username = ?",
                    (user_id, username),
                ).fetchone()
            if user is None:
                return None
            session["is_admin"] = bool(user["is_admin"])
        return {
            "id": user_id,
            "username": username,
            "is_admin": session["is_admin"],
        }

    def login_required(view):
        @functools.wraps(view)
        def wrapped(*args, **kwargs):
            if current_user() is None:
                session_redirect("/login?next=" + quote(request.fullpath))
            return view(*args, **kwargs)

        return wrapped

    def admin_required(view):
        @functools.wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if user is None:
                session_redirect("/login?next=" + quote(request.fullpath))
            if not user["is_admin"]:
                abort(403, "Admin access required")
            return view(*args, **kwargs)

        return wrapped

    def render(name, **context):
        viewer = current_user()
        return template(
            name,
            template_lookup=[str(PACKAGE_DIR / "templates")],
            user=viewer,
            my_tests_path=_user_path(viewer["username"]) if viewer else "",
            csrf=get_session()["csrf"],
            notice=request.query.get("notice"),
            **context,
        )

    def persist_session():
        if "osmtest.session" not in request.environ:
            return
        response.set_cookie(
            SESSION_COOKIE,
            encode_session(get_session(), config["session_secret"]),
            path="/",
            httponly=True,
            secure=config["cookie_secure"],
            samesite="Lax",
            max_age=7 * 24 * 60 * 60,
        )

    def session_redirect(location):
        persist_session()
        redirect(location)

    def notice_redirect(path, message):
        session_redirect(path + ("&" if "?" in path else "?") + "notice=" + quote(message))

    def find_test(test_id):
        with database.connect() as connection:
            test = connection.execute(
                """
                SELECT tests.*, users.username AS owner_name,
                       test_types.name AS test_type_name
                FROM tests
                JOIN users ON users.id = tests.user_id
                JOIN test_types ON test_types.id = tests.test_type_id
                WHERE tests.id = ?
                """,
                (test_id,),
            ).fetchone()
        if test is None:
            abort(404, "Test not found")
        return test

    def owned_test(test_id):
        test = find_test(test_id)
        if test["user_id"] != current_user()["id"]:
            abort(403, "Only this test's owner may change it")
        return test

    def test_form_values(test=None):
        if test is None:
            run_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
            return {
                "name": "",
                "area_name": "",
                "query": "[out:json];\n\nout count;",
                "desired_result": "0",
                "interval_seconds": "86400",
                "run_time_input": run_time,
                "enabled": 1,
            }
        values = dict(test)
        values["run_time_input"] = datetime.fromisoformat(
            test["run_time_utc"].replace("Z", "+00:00")
        ).strftime("%Y-%m-%dT%H:%M")
        return values

    def posted_test_values():
        return {
            "name": request.forms.get("name", "").strip(),
            "area_name": request.forms.get("area_name", "").strip(),
            "query": request.forms.get("query", "").strip(),
            "desired_result": request.forms.get("desired_result", "").strip(),
            "interval_seconds": request.forms.get("interval_seconds", "").strip(),
            "run_time_input": request.forms.get("run_time_utc", "").strip(),
            "enabled": 1 if request.forms.get("enabled") else 0,
        }

    def validate_test(values):
        errors = []
        if not values["name"]:
            errors.append("Name is required.")
        if not values["area_name"]:
            errors.append("Area name is required.")
        if len(values["name"]) > 200 or len(values["area_name"]) > 200:
            errors.append("Name and area name must be at most 200 characters.")
        query = values["query"]
        if not query.startswith("[out:json];") or not query.endswith("out count;"):
            errors.append("Count queries must start with [out:json]; and end with out count;.")
        try:
            desired = int(values["desired_result"])
            if desired < 0:
                raise ValueError
        except (ValueError, TypeError):
            errors.append("Desired result must be a nonnegative integer.")
            desired = None
        try:
            interval = int(values["interval_seconds"])
            if interval <= 0:
                raise ValueError
        except (ValueError, TypeError):
            errors.append("Interval must be a positive integer number of seconds.")
            interval = None
        try:
            run_time = datetime.strptime(values["run_time_input"], "%Y-%m-%dT%H:%M")
            run_time_utc = run_time.replace(tzinfo=timezone.utc).isoformat(
                timespec="seconds"
            ).replace("+00:00", "Z")
        except (ValueError, TypeError):
            errors.append("UTC run time is required.")
            run_time_utc = None
        return errors, desired, interval, run_time_utc

    def find_endpoint(endpoint_id):
        with database.connect() as connection:
            endpoint = connection.execute(
                "SELECT * FROM overpass_endpoints WHERE id = ?", (endpoint_id,)
            ).fetchone()
        if endpoint is None:
            abort(404, "Overpass endpoint not found")
        return endpoint

    def posted_endpoint_values():
        return {
            "name": request.forms.get("name", "").strip(),
            "url": request.forms.get("url", "").strip(),
        }

    def validate_endpoint(values):
        errors = []
        if not values["name"]:
            errors.append("Name is required.")
        if len(values["name"]) > 200 or len(values["url"]) > 2048:
            errors.append("Names must be at most 200 characters and URLs at most 2048.")
        parsed = urlsplit(values["url"])
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            errors.append("URL must be an absolute http:// or https:// URL.")
        return errors

    @app.hook("before_request")
    def protect_from_csrf():
        if request.method in UNSAFE_METHODS:
            supplied = request.forms.get("_csrf", "")
            expected = get_session()["csrf"]
            if not isinstance(supplied, str) or not secrets.compare_digest(
                supplied, expected
            ):
                abort(403, "CSRF validation failed")

    @app.hook("after_request")
    def save_session():
        persist_session()

    @app.get("/static/<filename:path>")
    def static(filename):
        return static_file(filename, root=str(PACKAGE_DIR / "static"))

    @app.get("/healthz")
    def health():
        with database.connect() as connection:
            connection.execute("SELECT 1").fetchone()
        return {"status": "ok"}

    @app.get("/")
    def index():
        viewer = current_user()
        if viewer:
            session_redirect(_user_path(viewer["username"]))
        session_redirect("/users")

    @app.get("/login")
    def login_form():
        if current_user():
            session_redirect("/")
        next_path = request.query.get("next", "/")
        return render(
            "login.tpl", title="Log in", error=None, next_path=next_path, username=""
        )

    @app.post("/login")
    def login():
        username = request.forms.get("username", "").strip()
        password = request.forms.get("password", "")
        next_path = request.forms.get("next", "/")
        with database.connect() as connection:
            user = connection.execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
        if user is None or not verify_password(password, user["password_hash"]):
            return render(
                "login.tpl",
                title="Log in",
                error="Invalid username or password.",
                next_path=next_path,
                username=username,
            )
        session = get_session()
        session.clear()
        session["csrf"] = secrets.token_urlsafe(32)
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["is_admin"] = bool(user["is_admin"])
        if not next_path.startswith("/") or next_path.startswith("//"):
            next_path = "/"
        if next_path == "/":
            next_path = _user_path(user["username"])
        session_redirect(next_path)

    @app.get("/signup")
    def signup_form():
        if current_user():
            session_redirect("/")
        return render(
            "signup.tpl",
            title="Sign up",
            errors=[],
            username="",
            invite_code="",
        )

    @app.post("/signup")
    def signup():
        username = request.forms.get("username", "").strip()
        password = request.forms.get("password", "")
        invite_code = request.forms.get("invite_code", "").strip()
        errors = []
        if len(username) > 100 or re.fullmatch(r"[a-z0-9_-]+", username) is None:
            errors.append(
                "Username must use only lowercase letters, digits, hyphens, and "
                "underscores, and be at most 100 characters."
            )
        if len(password) < 12:
            errors.append("Password must be at least 12 characters.")
        elif len(password) > 1024:
            errors.append("Password must be at most 1024 characters.")
        if not invite_code:
            errors.append("Invite code is required.")

        user_id = None
        if not errors:
            try:
                with database.connect() as connection:
                    invite = connection.execute(
                        "SELECT id FROM invites WHERE code_hash = ?",
                        (hash_invite_code(invite_code),),
                    ).fetchone()
                    if invite is None:
                        errors.append("Invite code is invalid or has already been used.")
                    else:
                        claimed = connection.execute(
                            """
                            UPDATE invites SET redeemed_at = ?
                            WHERE id = ? AND redeemed_at IS NULL
                            """,
                            (_utc_now(), invite["id"]),
                        )
                        if claimed.rowcount != 1:
                            errors.append(
                                "Invite code is invalid or has already been used."
                            )
                        else:
                            cursor = connection.execute(
                                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                                (username, hash_password(password)),
                            )
                            user_id = cursor.lastrowid
                            connection.execute(
                                "UPDATE invites SET redeemed_by = ? WHERE id = ?",
                                (user_id, invite["id"]),
                            )
            except sqlite3.IntegrityError:
                # The invite claim rolls back with the failed user insert.
                errors.append("That username is already taken.")
                user_id = None
        if errors:
            response.status = 400
            return render(
                "signup.tpl",
                title="Sign up",
                errors=errors,
                username=username,
                invite_code=invite_code,
            )

        session = get_session()
        session.clear()
        session["csrf"] = secrets.token_urlsafe(32)
        session["user_id"] = user_id
        session["username"] = username
        session["is_admin"] = False
        session_redirect(_user_path(username))

    def render_invites(new_code=None):
        with database.connect() as connection:
            invites = connection.execute(
                """
                SELECT invites.*, users.username AS redeemed_by_username
                FROM invites
                LEFT JOIN users ON users.id = invites.redeemed_by
                ORDER BY invites.id DESC
                """
            ).fetchall()
        return render(
            "invites.tpl",
            title="Invites",
            invites=invites,
            new_code=new_code,
        )

    @app.get("/invites")
    @admin_required
    def invites():
        return render_invites()

    @app.post("/invites")
    @admin_required
    def create_invite():
        code = secrets.token_urlsafe(24)
        with database.connect() as connection:
            connection.execute(
                """
                INSERT INTO invites (code_hash, created_at, created_by)
                VALUES (?, ?, ?)
                """,
                (hash_invite_code(code), _utc_now(), current_user()["id"]),
            )
        # The plaintext code is shown once; only its hash is stored.
        return render_invites(new_code=code)

    @app.post("/logout")
    def logout():
        session = get_session()
        session.clear()
        session["csrf"] = secrets.token_urlsafe(32)
        notice_redirect("/login", "Logged out.")

    @app.get("/tests/new")
    @login_required
    def new_test():
        return render(
            "test_form.tpl",
            title="New test",
            action="/tests",
            cancel_path=_user_path(current_user()["username"]),
            test=test_form_values(),
            errors=[],
            heading="New test",
        )

    @app.post("/tests")
    @login_required
    def create_test():
        values = posted_test_values()
        errors, desired, interval, run_time_utc = validate_test(values)
        if errors:
            response.status = 400
            return render(
                "test_form.tpl",
                title="New test",
                action="/tests",
                cancel_path=_user_path(current_user()["username"]),
                test=values,
                errors=errors,
                heading="New test",
            )
        with database.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO tests
                    (name, query, desired_result, test_type_id, user_id, area_name,
                     enabled, run_time_utc, interval_seconds)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    values["name"],
                    values["query"],
                    desired,
                    database.count_type_id(),
                    current_user()["id"],
                    values["area_name"],
                    values["enabled"],
                    run_time_utc,
                    interval,
                ),
            )
            test_id = cursor.lastrowid
        if scheduler.scheduler.running:
            scheduler.schedule(find_test(test_id))
        notice_redirect(f"/tests/{test_id}", "Test created.")

    @app.get("/tests/<test_id:int>")
    def test_detail(test_id):
        test = find_test(test_id)
        with database.connect() as connection:
            runs = connection.execute(
                """
                SELECT runs.*, overpass_endpoints.name AS endpoint_name,
                       overpass_endpoints.url AS endpoint_url
                FROM runs
                LEFT JOIN overpass_endpoints
                    ON overpass_endpoints.id = runs.endpoint_id
                WHERE runs.test_id = ?
                ORDER BY runs.completed_at DESC, runs.id DESC
                """,
                (test_id,),
            ).fetchall()
        return render(
            "detail.tpl",
            title=test["name"],
            test=test,
            runs=runs,
            owner_path=_user_path(test["owner_name"]),
            is_owner=bool(current_user() and current_user()["id"] == test["user_id"]),
        )

    @app.get("/tests/<test_id:int>/edit")
    @login_required
    def edit_test(test_id):
        test = owned_test(test_id)
        return render(
            "test_form.tpl",
            title=f"Edit {test['name']}",
            action=f"/tests/{test_id}",
            cancel_path=f"/tests/{test_id}",
            test=test_form_values(test),
            errors=[],
            heading=f"Edit {test['name']}",
        )

    @app.post("/tests/<test_id:int>")
    @login_required
    def update_test(test_id):
        owned_test(test_id)
        values = posted_test_values()
        errors, desired, interval, run_time_utc = validate_test(values)
        if errors:
            response.status = 400
            values["id"] = test_id
            return render(
                "test_form.tpl",
                title="Edit test",
                action=f"/tests/{test_id}",
                cancel_path=f"/tests/{test_id}",
                test=values,
                errors=errors,
                heading="Edit test",
            )
        with database.connect() as connection:
            connection.execute(
                """
                UPDATE tests SET name = ?, query = ?, desired_result = ?,
                    area_name = ?, enabled = ?, run_time_utc = ?,
                    interval_seconds = ?
                WHERE id = ?
                """,
                (
                    values["name"],
                    values["query"],
                    desired,
                    values["area_name"],
                    values["enabled"],
                    run_time_utc,
                    interval,
                    test_id,
                ),
            )
        if scheduler.scheduler.running:
            scheduler.schedule(find_test(test_id))
        notice_redirect(f"/tests/{test_id}", "Test saved; schedule updated.")

    @app.post("/tests/<test_id:int>/toggle")
    @login_required
    def toggle_test(test_id):
        test = owned_test(test_id)
        enabled = 0 if test["enabled"] else 1
        with database.connect() as connection:
            connection.execute(
                "UPDATE tests SET enabled = ? WHERE id = ?", (enabled, test_id)
            )
        if scheduler.scheduler.running:
            scheduler.schedule(find_test(test_id))
        notice_redirect(
            f"/tests/{test_id}", "Test enabled." if enabled else "Test disabled."
        )

    @app.post("/tests/<test_id:int>/run")
    @login_required
    def run_now(test_id):
        owned_test(test_id)
        outcome = runner.run_test(test_id)
        if outcome.state == "skipped":
            message = "Run skipped: this test is already running."
        elif outcome.state == "disabled":
            message = "Run not started: this test is disabled."
        elif outcome.state == "completed":
            message = f"Run completed: {outcome.result}."
        else:
            message = "Run not started."
        notice_redirect(f"/tests/{test_id}", message)

    @app.post("/tests/<test_id:int>/delete")
    @login_required
    def delete_test(test_id):
        owned_test(test_id)
        if not runner.delete_test(test_id):
            notice_redirect(
                f"/tests/{test_id}", "Delete refused: this test is currently running."
            )
        if scheduler.scheduler.running:
            scheduler.remove(test_id)
        notice_redirect(
            _user_path(current_user()["username"]),
            "Test and its run history deleted.",
        )

    @app.get("/servers")
    @admin_required
    def servers():
        with database.connect() as connection:
            endpoints = connection.execute(
                "SELECT * FROM overpass_endpoints ORDER BY name COLLATE NOCASE"
            ).fetchall()
        return render("servers.tpl", title="Overpass servers", endpoints=endpoints)

    @app.get("/servers/new")
    @admin_required
    def new_server():
        return render(
            "server_form.tpl",
            title="New Overpass server",
            action="/servers",
            endpoint={"name": "", "url": "https://"},
            errors=[],
            heading="New Overpass server",
        )

    @app.post("/servers")
    @admin_required
    def create_server():
        values = posted_endpoint_values()
        errors = validate_endpoint(values)
        if errors:
            response.status = 400
            return render(
                "server_form.tpl",
                title="New Overpass server",
                action="/servers",
                endpoint=values,
                errors=errors,
                heading="New Overpass server",
            )
        try:
            with database.connect() as connection:
                connection.execute(
                    "INSERT INTO overpass_endpoints (name, url) VALUES (?, ?)",
                    (values["name"], values["url"]),
                )
        except Exception as error:
            if "UNIQUE constraint failed" not in str(error):
                raise
            response.status = 400
            return render(
                "server_form.tpl",
                title="New Overpass server",
                action="/servers",
                endpoint=values,
                errors=["An endpoint with that name or URL already exists."],
                heading="New Overpass server",
            )
        notice_redirect("/servers", "Overpass server added.")

    @app.get("/servers/<endpoint_id:int>/edit")
    @admin_required
    def edit_server(endpoint_id):
        endpoint = find_endpoint(endpoint_id)
        return render(
            "server_form.tpl",
            title=f"Edit {endpoint['name']}",
            action=f"/servers/{endpoint_id}",
            endpoint=endpoint,
            errors=[],
            heading=f"Edit {endpoint['name']}",
        )

    @app.post("/servers/<endpoint_id:int>")
    @admin_required
    def update_server(endpoint_id):
        find_endpoint(endpoint_id)
        values = posted_endpoint_values()
        errors = validate_endpoint(values)
        if errors:
            response.status = 400
            return render(
                "server_form.tpl",
                title="Edit Overpass server",
                action=f"/servers/{endpoint_id}",
                endpoint=values,
                errors=errors,
                heading="Edit Overpass server",
            )
        try:
            with database.connect() as connection:
                connection.execute(
                    "UPDATE overpass_endpoints SET name = ?, url = ? WHERE id = ?",
                    (values["name"], values["url"], endpoint_id),
                )
        except Exception as error:
            if "UNIQUE constraint failed" not in str(error):
                raise
            response.status = 400
            return render(
                "server_form.tpl",
                title="Edit Overpass server",
                action=f"/servers/{endpoint_id}",
                endpoint=values,
                errors=["An endpoint with that name or URL already exists."],
                heading="Edit Overpass server",
            )
        notice_redirect("/servers", "Overpass server saved.")

    @app.post("/servers/<endpoint_id:int>/delete")
    @admin_required
    def delete_server(endpoint_id):
        find_endpoint(endpoint_id)
        with database.connect() as connection:
            connection.execute(
                "DELETE FROM overpass_endpoints WHERE id = ?", (endpoint_id,)
            )
        notice_redirect(
            "/servers", "Server deleted. Existing runs now show a deleted endpoint."
        )

    @app.get("/users")
    def users():
        with database.connect() as connection:
            rows = connection.execute(
                """
                SELECT users.username, COUNT(tests.id) AS test_count
                FROM users
                LEFT JOIN tests ON tests.user_id = users.id
                GROUP BY users.id, users.username
                ORDER BY users.username COLLATE NOCASE, users.id
                """
            ).fetchall()
        directory = [
            {
                "username": row["username"],
                "test_count": row["test_count"],
                "profile_path": _user_path(row["username"]),
            }
            for row in rows
        ]
        return render("users.tpl", title="Users", directory=directory)

    @app.get("/users/<username>")
    def user_tests(username):
        with database.connect() as connection:
            profile_user = connection.execute(
                "SELECT id, username FROM users WHERE username = ?", (username,)
            ).fetchone()
            if profile_user is None:
                abort(404, "User not found")
            tests = connection.execute(
                """
                SELECT tests.*, test_types.name AS test_type_name,
                       runs.completed_at,
                       runs.desired_result AS latest_desired_result,
                       runs.actual_result AS latest_actual_result,
                       runs.result, runs.error_text,
                       overpass_endpoints.name AS endpoint_name
                FROM tests
                JOIN test_types ON test_types.id = tests.test_type_id
                LEFT JOIN runs ON runs.id = (
                    SELECT latest.id FROM runs AS latest
                    WHERE latest.test_id = tests.id
                    ORDER BY latest.completed_at DESC, latest.id DESC LIMIT 1
                )
                LEFT JOIN overpass_endpoints
                    ON overpass_endpoints.id = runs.endpoint_id
                WHERE tests.user_id = ?
                ORDER BY tests.name COLLATE NOCASE, tests.id
                """,
                (profile_user["id"],),
            ).fetchall()
        viewer = current_user()
        return render(
            "index.tpl",
            title=f"{profile_user['username']}'s Tests",
            tests=tests,
            enabled_tests=[test for test in tests if test["enabled"]],
            disabled_tests=[test for test in tests if not test["enabled"]],
            profile_user=profile_user,
            is_owner=bool(viewer and viewer["id"] == profile_user["id"]),
        )

    if config["scheduler_enabled"]:
        scheduler.start()
        atexit.register(scheduler.stop)
    return app


class LazyApplication:
    """Avoid opening a database when tests import create_app."""

    def __init__(self):
        self.app = None
        self._lock = threading.Lock()

    def __call__(self, environ, start_response):
        if self.app is None:
            with self._lock:
                if self.app is None:
                    self.app = create_app()
        return self.app(environ, start_response)


application = LazyApplication()
