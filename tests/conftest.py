import pytest
from webtest import TestApp

from osmtest.app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app(
        {
            "database_path": str(tmp_path / "test.db"),
            "session_secret": "test-session-secret-that-is-long-and-random",
            "admin_username": "admin",
            "admin_password": "correct horse battery staple",
            "scheduler_enabled": False,
            "cookie_secure": False,
        }
    )


@pytest.fixture
def client(app):
    return TestApp(app)


@pytest.fixture
def logged_in(client):
    page = client.get("/login")
    form = page.forms[0]
    form["username"] = "admin"
    form["password"] = "correct horse battery staple"
    form.submit()
    return client


def submit_form(page, index, **changes):
    form = page.forms[index]
    for name, value in changes.items():
        form[name] = value
    return form.submit()


def create_test(client, name="A small count"):
    page = client.get("/tests/new")
    form = page.forms[1]
    form["name"] = name
    form["area_name"] = "Test area"
    form["query"] = "[out:json];\nnode(1);\nout count;"
    form["desired_result"] = "1"
    form["interval_seconds"] = "86400"
    response = form.submit()
    assert response.status_int == 302
    return response.location.split("?", 1)[0].rsplit("/", 1)[-1]
