import sqlite3

from osmtest.auth import hash_password
from osmtest.db import Database


def test_public_reads_and_login(client):
    root = client.get("/", status=302)
    assert root.location.endswith("/users")
    directory = client.get("/users")
    assert '<a href="/users">Users</a>' in directory.text
    assert '<a href="/users/admin">admin</a>' in directory.text
    assert directory.html.find("th", string="Tests") is not None
    assert "Pass" not in directory.text
    assert "Fail" not in directory.text
    client.get("/users/admin", status=200)
    client.get("/users/missing-user", status=404)
    client.get("/admin", status=404)
    client.get("/servers", status=302)
    client.get("/invites", status=302)
    client.get("/signup", status=200)
    client.get("/tests/new", status=302)
    client.post("/tests", status=403)


def test_site_chrome_and_native_action_buttons(logged_in):
    root = logged_in.get("/", status=302)
    assert root.location.endswith("/users/admin")
    home = logged_in.get("/users/admin")
    assert home.html.title.string == "admin's Tests · OSM Test Suite"
    assert '<a class="brand" href="/">OSM Test Suite</a>' in home.text
    assert '<link rel="stylesheet" href="/static/style.css?v=7">' in home.text
    assert '<a href="/users/admin">My tests</a>' in home.text
    assert '<a href="/users">Users</a>' in home.text
    assert "<h1>admin's Tests</h1>" in home.text
    assert '<form method="get" action="/tests/new">' in home.text
    assert '<button type="submit">Create a test</button>' in home.text
    assert "Small tests for a very large map" not in home.text
    assert "converted to your time zone" not in home.text

    assert '<a href="/invites">Invites</a>' in home.text
    assert '<a href="/servers">Overpass servers</a>' in home.text

    servers = logged_in.get("/servers")
    assert '<form method="get" action="/servers/new">' in servers.text
    assert '<button type="submit">Add a server</button>' in servers.text

    new_test = logged_in.get("/tests/new")
    assert '<button type="submit" form="cancel-form">Cancel</button>' in new_test.text


def test_login_logout_and_csrf(client):
    page = client.get("/login")
    form = page.forms[0]
    form["username"] = "admin"
    form["password"] = "wrong"
    assert "Invalid username or password" in form.submit().text

    page = client.get("/login")
    form = page.forms[0]
    form["username"] = "admin"
    form["password"] = "correct horse battery staple"
    response = form.submit().follow()
    assert "Signed in as admin" in response.text
    assert "admin's Tests" in response.text

    client.post("/servers", status=403)
    logout = client.get("/users/admin").forms[0]
    assert "Logged out" in logout.submit().follow().text


def test_invite_signup_and_admin_only_pages(app, client, logged_in):
    client = client.__class__(app)
    invites = logged_in.get("/invites")
    created = invites.forms[1].submit()
    code_input = created.html.find(id="new-invite-code")
    assert code_input is not None
    code = code_input["value"]
    assert "Available" in created.text
    assert code not in logged_in.get("/invites").text

    with app.state.database.connect() as connection:
        invite = connection.execute("SELECT * FROM invites").fetchone()
        assert invite["code_hash"] != code
        assert invite["redeemed_at"] is None

    page = client.get("/signup")
    form = page.forms[0]
    form["username"] = "friend"
    form["password"] = "friend-password"
    form["invite_code"] = "not-a-real-invite"
    rejected = form.submit(status=400)
    assert "Invite code is invalid or has already been used" in rejected.text

    form = rejected.forms[0]
    form["password"] = "friend-password"
    form["invite_code"] = code
    home = form.submit().follow()
    assert "Signed in as friend" in home.text
    assert "friend's Tests" in home.text
    assert 'href="/invites"' not in home.text
    assert 'href="/servers"' not in home.text
    client.get("/servers", status=403)
    client.get("/servers/new", status=403)
    client.get("/invites", status=403)
    csrf = home.forms[0]["_csrf"].value
    client.post(
        "/servers",
        {"_csrf": csrf, "name": "Nope", "url": "https://example.com"},
        status=403,
    )

    admin_invites = logged_in.get("/invites")
    assert "Used" in admin_invites.text
    assert "friend" in admin_invites.text

    home.forms[0].submit()
    page = client.get("/signup")
    form = page.forms[0]
    form["username"] = "other-friend"
    form["password"] = "other-friend-password"
    form["invite_code"] = code
    assert "already been used" in form.submit(status=400).text


def test_signup_validation_and_duplicate_username_rollback(client, logged_in):
    client = client.__class__(client.app)
    page = client.get("/signup")
    form = page.forms[0]
    form["username"] = "Bad Name"
    form["password"] = "short"
    form["invite_code"] = ""
    rejected = form.submit(status=400)
    assert "lowercase letters" in rejected.text
    assert "at least 12 characters" in rejected.text
    assert "Invite code is required" in rejected.text

    first = logged_in.get("/invites").forms[1].submit()
    code = first.html.find(id="new-invite-code")["value"]
    form = rejected.forms[0]
    form["username"] = "admin"
    form["password"] = "a-new-admin-password"
    form["invite_code"] = code
    duplicate = form.submit(status=400)
    assert "username is already taken" in duplicate.text

    # A failed signup must not consume the invite.
    form = duplicate.forms[0]
    form["username"] = "new-user"
    form["password"] = "a-new-user-password"
    assert "Signed in as new-user" in form.submit().follow().text


def test_create_edit_and_public_detail(logged_in):
    page = logged_in.get("/tests/new")
    form = page.forms[1]
    form["name"] = "One node"
    form["area_name"] = "Whole map"
    form["query"] = "[out:json];\nnode(1);\nout count;"
    form["desired_result"] = "1"
    location = form.submit().location
    detail = logged_in.get(location).follow() if location.endswith("/") else logged_in.get(location)
    assert "<h1>One node</h1>" in detail.text
    assert "(disabled)" not in detail.text
    assert "node(1);" in detail.text
    assert "<h2>Configuration</h2>" in detail.text
    assert "<h2>Schedule</h2>" not in detail.text
    for label in ("Location", "Type", "Cadence", "Anchor time", "Desired result", "Owner"):
        assert f'<th scope="row">{label}</th>' in detail.text
    assert '<th scope="row">Owner</th><td><a href="/users/admin">admin</a></td>' in detail.text
    assert 'aria-label="Breadcrumb"' not in detail.text
    assert "Whole map · Count · owned by" not in detail.text

    edit = logged_in.get("/tests/1/edit")
    form = edit.forms[1]
    form["name"] = "A renamed count"
    assert "schedule updated" in form.submit().follow().text

    anonymous = logged_in.get("/users/admin")
    assert "A renamed count" in anonymous.text
    assert '<td class="result-cell never">' in anonymous.text
    assert "Not run" in anonymous.text

    with logged_in.app.state.database.connect() as connection:
        connection.execute(
            """
            INSERT INTO runs (completed_at, test_id, desired_result, actual_result, result)
            VALUES (?, 1, 1, 0, 'Fail')
            """,
            ("2026-01-01T00:00:00Z",),
        )
    detail = logged_in.get("/tests/1")
    assert '<td class="result-cell fail">' in detail.text
    assert "Fail" in detail.text
    assert "✓" not in detail.text
    runs_table = detail.html.find("h2", string="Runs").find_next("table")
    assert runs_table.find("th", string="Desired") is not None
    assert runs_table.find("th", string="Actual") is not None
    run_cells = runs_table.select_one("tbody tr").find_all("td")
    assert [cell.get_text(strip=True) for cell in run_cells[1:4]] == [
        "1",
        "0",
        "Fail",
    ]

    anonymous = logged_in.get("/users/admin")
    assert '<td class="result-cell fail">' in anonymous.text
    assert anonymous.html.find("th", string="Latest desired") is not None
    assert anonymous.html.find("th", string="Latest actual") is not None
    latest_cells = anonymous.html.select_one("table.tests tbody tr").find_all("td")
    assert [cell.get_text(strip=True) for cell in latest_cells[3:6]] == [
        "1",
        "0",
        "Fail",
    ]

    fresh_client = logged_in.__class__(logged_in.app)
    fresh_client.get("/tests/1", status=200)
    public_list = fresh_client.get("/users/admin", status=200)
    assert "A renamed count" in public_list.text
    assert "Create a test" not in public_list.text

    with logged_in.app.state.database.connect() as connection:
        connection.execute(
            """
            INSERT INTO tests (
                name, query, desired_result, test_type_id, user_id, area_name,
                enabled, run_time_utc, interval_seconds
            )
            SELECT 'Disabled count', query, desired_result, test_type_id, user_id,
                   area_name, 0, run_time_utc, interval_seconds
            FROM tests WHERE id = 1
            """
        )
    test_list = logged_in.get("/users/admin")
    tables = test_list.html.find_all("table")
    assert len(tables) == 2
    assert "A renamed count" in tables[0].text
    assert "Disabled count" not in tables[0].text
    assert "disabled-tests" in tables[1]["class"]
    assert "Disabled count" in tables[1].text
    assert "A renamed count" not in tables[1].text
    assert test_list.html.find("th", string="State") is None
    disabled_detail = logged_in.get("/tests/2")
    assert "<h1>Disabled count (disabled)</h1>" in disabled_detail.text

    directory = fresh_client.get("/users")
    directory_cells = directory.html.select_one("tbody tr").find_all("td")
    assert [cell.get_text(strip=True) for cell in directory_cells] == ["admin", "2"]
    assert directory_cells[0].find("a")["href"] == "/users/admin"
    assert "Pass" not in directory.text
    assert "Fail" not in directory.text


def test_test_validation(logged_in):
    page = logged_in.get("/tests/new")
    form = page.forms[1]
    form["name"] = "Invalid"
    form["area_name"] = "Somewhere"
    form["query"] = "node(1);out;"
    form["desired_result"] = "-1"
    form["interval_seconds"] = "0"
    response = form.submit(status=400)
    assert "must start with" in response.text
    assert "nonnegative integer" in response.text
    assert "positive integer" in response.text


def test_only_owner_can_change_or_run_test(app, logged_in):
    page = logged_in.get("/tests/new")
    form = page.forms[1]
    form["name"] = "Owned test"
    form["area_name"] = "Area"
    form["query"] = "[out:json];node(1);out count;"
    form["desired_result"] = "1"
    form.submit()

    with app.state.database.connect() as connection:
        connection.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            ("other", hash_password("other-password")),
        )
    logged_in.get("/users/admin").forms[0].submit()
    page = logged_in.get("/login")
    form = page.forms[0]
    form["username"] = "other"
    form["password"] = "other-password"
    form.submit()

    other_page = logged_in.get("/users/other", status=200)
    assert "Owned test" not in other_page.text
    assert "Create a test" in other_page.text
    admin_page = logged_in.get("/users/admin", status=200)
    assert "Owned test" in admin_page.text
    assert "Create a test" not in admin_page.text

    logged_in.get("/tests/1", status=200)
    logged_in.get("/tests/1/edit", status=403)
    csrf = other_page.forms[0]["_csrf"].value
    logged_in.get("/servers/new", status=403)
    logged_in.post("/tests/1/run", {"_csrf": csrf}, status=403)
    logged_in.post("/tests/1/delete", {"_csrf": csrf}, status=403)


def test_endpoint_management_and_validation(logged_in):
    page = logged_in.get("/servers/new")
    form = page.forms[1]
    form["name"] = "Bad"
    form["url"] = "file:///tmp/nope"
    assert "absolute http" in form.submit(status=400).text

    form["name"] = "Main Overpass"
    form["url"] = "https://overpass-api.de/api/interpreter"
    assert "server added" in form.submit().follow().text
    assert "Main Overpass" in logged_in.get("/servers").text

    page = logged_in.get("/servers/1/edit")
    form = page.forms[1]
    form["name"] = "Renamed Overpass"
    assert "server saved" in form.submit().follow().text

    page = logged_in.get("/servers")
    delete = next(
        form
        for form in page.forms.values()
        if form.action.endswith("/servers/1/delete")
    )
    assert "Server deleted" in delete.submit().follow().text


def test_legacy_database_gains_admin_role_and_invites(tmp_path):
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as connection:
        connection.execute(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            ("admin", hash_password("old-password")),
        )
        connection.execute(
            """
            CREATE TABLE runs (
                id INTEGER PRIMARY KEY,
                completed_at TEXT NOT NULL,
                test_id INTEGER NOT NULL,
                result TEXT NOT NULL,
                error_text TEXT,
                endpoint_id INTEGER
            )
            """
        )
        connection.execute(
            "INSERT INTO runs (completed_at, test_id, result) VALUES (?, 1, 'Pass')",
            ("2026-01-01T00:00:00Z",),
        )

    database = Database(path, "admin", "new-password")
    database.initialize()
    with database.connect() as connection:
        admin = connection.execute(
            "SELECT username, is_admin FROM users"
        ).fetchone()
        assert dict(admin) == {"username": "admin", "is_admin": 1}
        connection.execute("SELECT * FROM invites").fetchall()
        legacy_run = connection.execute("SELECT * FROM runs").fetchone()
        assert legacy_run["desired_result"] is None
        assert legacy_run["actual_result"] is None


def test_database_foreign_keys_and_indexes(app):
    with app.state.database.connect() as connection:
        foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]
        assert foreign_keys == 1
        indexes = connection.execute("PRAGMA index_list(runs)").fetchall()
        assert any(row["name"] == "runs_test_completed" for row in indexes)
        with sqlite3.connect(app.state.database.path) as raw:
            raw.execute("PRAGMA foreign_keys = ON")
            assert raw.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
