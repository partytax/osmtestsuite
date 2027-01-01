import sqlite3

from osmtest.auth import hash_password


def test_public_reads_and_login(client):
    client.get("/", status=200)
    client.get("/servers", status=200)
    client.get("/tests/new", status=302)
    client.post("/tests", status=403)


def test_site_chrome_and_native_action_buttons(logged_in):
    home = logged_in.get("/")
    assert "<title>Tests · OSM Test Suite</title>" in home.text
    assert '<a class="brand" href="/">OSM Test Suite</a>' in home.text
    assert "<h1>Tests</h1>" in home.text
    assert '<form method="get" action="/tests/new">' in home.text
    assert '<button type="submit">Create a test</button>' in home.text
    assert "Small tests for a very large map" not in home.text
    assert "converted to your time zone" not in home.text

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

    client.post("/servers", status=403)
    logout = client.get("/").forms[0]
    assert "Logged out" in logout.submit().follow().text


def test_create_edit_and_public_detail(logged_in):
    page = logged_in.get("/tests/new")
    form = page.forms[1]
    form["name"] = "One node"
    form["area_name"] = "Whole map"
    form["query"] = "[out:json];\nnode(1);\nout count;"
    form["desired_result"] = "1"
    location = form.submit().location
    detail = logged_in.get(location).follow() if location.endswith("/") else logged_in.get(location)
    assert "One node" in detail.text
    assert "node(1);" in detail.text

    edit = logged_in.get("/tests/1/edit")
    form = edit.forms[1]
    form["name"] = "A renamed count"
    assert "schedule updated" in form.submit().follow().text

    anonymous = logged_in.get("/")
    assert "A renamed count" in anonymous.text
    assert "% include('status.tpl'" not in anonymous.text
    assert "Not run" in anonymous.text

    with logged_in.app.state.database.connect() as connection:
        connection.execute(
            "INSERT INTO runs (completed_at, test_id, result) VALUES (?, 1, 'Pass')",
            ("2026-01-01T00:00:00Z",),
        )
    detail = logged_in.get("/tests/1")
    assert "% include('status.tpl'" not in detail.text
    assert "Pass" in detail.text

    fresh_client = logged_in.__class__(logged_in.app)
    fresh_client.get("/tests/1", status=200)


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
    logged_in.get("/").forms[0].submit()
    page = logged_in.get("/login")
    form = page.forms[0]
    form["username"] = "other"
    form["password"] = "other-password"
    form.submit()

    logged_in.get("/tests/1", status=200)
    logged_in.get("/tests/1/edit", status=403)
    csrf = logged_in.get("/servers/new").forms[1]["_csrf"].value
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


def test_database_foreign_keys_and_indexes(app):
    with app.state.database.connect() as connection:
        foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]
        assert foreign_keys == 1
        indexes = connection.execute("PRAGMA index_list(runs)").fetchall()
        assert any(row["name"] == "runs_test_completed" for row in indexes)
        with sqlite3.connect(app.state.database.path) as raw:
            raw.execute("PRAGMA foreign_keys = ON")
            assert raw.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
