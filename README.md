# OSM Test Suite

A small web application for checking OpenStreetMap data with Overpass queries. Each **Count** test compares the `total` returned by Overpass with a desired integer. Each user's public test list lives at `/users/<username>`; anyone can read it, but only the owner can change their tests. `/users` is a public directory showing only usernames and test counts. `/` sends logged-in users to their own list and anonymous visitors to the directory.

Signup requires a single-use invite code. The configured administrator can create codes at `/invites`; the plaintext code is shown once and only its hash is stored. `/invites` and `/servers`, including Overpass endpoint management, are admin-only.

## Run locally

Python 3.11 or newer is required.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
export ADMIN_USERNAME=admin
export ADMIN_PASSWORD='choose-a-real-password'
export SESSION_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
python3 -m osmtest
```

Open <http://127.0.0.1:8000>. The SQLite database is created at `data/osmtest.db`. Add an Overpass interpreter on the **Overpass servers** page before running tests. With no servers, runs are recorded as Errors.

For a first local experiment, this query makes a small request for one OSM object:

```overpass
[out:json];
node(1);
out count;
```

The default interval is 86400 seconds. The run-time field is UTC; run timestamps in run tables are converted to the browser's time zone by JavaScript.

### Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `ADMIN_USERNAME` | `admin` | Initial user, seeded only when absent |
| `ADMIN_PASSWORD` | insecure development value | Initial user's password |
| `SESSION_SECRET` | insecure development value | Secret used to sign session cookies |
| `DATABASE_PATH` | `data/osmtest.db` | SQLite file |
| `SCHEDULER_ENABLED` | `1` | Set to `0` for isolated web tests |
| `COOKIE_SECURE` | `0`, or `1` when `APP_ENV=production` | Require HTTPS for the session cookie |
| `APP_ENV` | unset | Set to `production` at deploy time |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Development listener |

Always set a unique admin password and session secret outside local development. Passwords are stored as salted stdlib-scrypt hashes. Sessions are signed cookies; CSRF tokens are checked on every mutating request.

## Tests

```sh
pytest
```

The normal suite does not make network requests. To make **one** low-impact request to the real `overpass-api.de` service, run:

```sh
RUN_OVERPASS_INTEGRATION=1 pytest -m live
```

Please do not use the live test in a tight loop. Overpass is shared infrastructure.

## Production

```sh
gunicorn --workers 1 --threads 8 --worker-class gthread \
  --bind 0.0.0.0:8000 osmtest.app:application
```

Use exactly one application worker: SQLite, the in-process per-test locks, and APScheduler are deliberately tied to that worker. Gunicorn serves plain HTTP behind Traefik. Mount a persistent volume at `/data` and set `DATABASE_PATH=/data/osmtest.db`.

The scheduler is rebuilt from SQLite when the process starts. It uses an `IntervalTrigger` anchored at each test's stored UTC run time. Missed runs more than one second late are not replayed. Scheduled and manual runs use the same non-blocking per-test lock; a second request is skipped without adding a run. Disabling prevents new runs but cannot interrupt an active one. Deletion is refused while a test is running.

The runner makes one POST with the form field `data`, using a 10-second connection timeout and 60-second read timeout. It has no retries or failover. Every run stores the desired count and, when one can be parsed, the actual count. Test lists show the latest values and the detail page shows them for every run. All non-count outcomes, including HTTP errors and invalid JSON, become Error runs with the complete available response body and error detail; their actual count is unavailable.

## Deployment

- `Dockerfile` builds the non-root production image.
- `charts/osmtest` installs one replica, a `Recreate` strategy, an RWO PVC, and an application HTTPRoute.
- `charts/platform` installs the shared Gateway and Let's Encrypt ClusterIssuer; Traefik itself comes from its official Helm chart.
- `infra` contains the Civo Terraform configuration and firewall/DNS notes.
- `.github/workflows` contains CI and secret-driven deployment.

See [infra/README.md](infra/README.md) for the cluster and deployment sequence. Terraform state is local for now and must not be committed. The application has no automatic SQLite backup yet; back up the PVC before relying on it for important data.
