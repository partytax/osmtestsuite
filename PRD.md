# OpenStreetMap test suite runner

## Summary
* Web application
* Allows user to create tests
* A test consists of an overpass query along with a desired result
* Each test is run daily by default, but interval can be configured
* Each user has a public test-list page at `/users/username`; there is no global test-list page. `/` sends logged-in users to their own list and anonymous users to `/users`
* `/users` is a public directory containing only username links and test counts, including users with zero tests; it shows no run outcomes. The Users navigation link is visible to anonymous and logged-in users
* Old root-level `/username` profile routes are not retained or redirected
* Each list shows friendly name, queried area (user-entered label), latest desired and actual counts, most recent result, and latest run time
* Clicking on a test goes to `/tests/id`: name at top, a breadcrumb back to the owner's test list, query collapsed (click to expand), then a table of runs and results; each error run includes the full error text
* Tests can be edited only by their owner
* Hardcoded admin username/password at deploy time

## Design principles
* Worse is better
* Visual style like test-ipv6.com
* Real HTML buttons, tables, etc. instead of faking them with CSS

## App technology
* Python Bottle web framework
* Minimal javascript
* SQLite
* Gunicorn (single worker, gthread; serves plain HTTP behind the Traefik edge)
* APScheduler for jobs

# Deployment technology
* Civo managed K3s (created without marketplace Traefik or cert-manager; cert-manager is installed by the deployment pipeline)
* Helm chart
* Github CI
* Deployment credentials and sensitive configuration are stored in GitHub Actions secrets
* Infrastructure (cluster, VPC, firewall, DNS) deployed with Terraform (civo/civo provider); Helm deploys the app on top. Terraform state file stored locally for now
* Traefik v3 via official Helm chart (self-managed, not marketplace), Gateway API provider enabled
* Gateway API standard-channel CRDs installed cluster-wide by the deployment workflow with an idempotent apply
* One shared Gateway terminates TLS for all apps; one HTTPRoute per app
* Traefik exposed via Service type LoadBalancer → Civo cloud controller manager provisions and owns the external load balancer; Terraform does not manage a load balancer
* cert-manager + Let's Encrypt: ClusterIssuer once per cluster; certificate issued via annotation on the Gateway
* Own domain (value stored in Github CI secrets); DNS A record points at the Civo load balancer public IP
* SQLite constraints: single replica, PVC for the database file, Recreate update strategy (ReadWriteOnce volume)
* Security: Civo's default firewall rules are permissive and apply to managed K3s, not just VPS — the auto-created cluster firewall opens the Kubernetes API (6443) to 0.0.0.0/0. Tighten before production: restrict 6443 to an admin/bastion IP (kubectl via SSH tunnel), restrict SSH, and allow only the ingress path (Civo LB → NodePorts → Traefik) plus required inter-node traffic

## Auth
* The user directory, public test lists, and test details are readable without login; all writes (create, edit, enable/disable, delete, run) require login
* Only a test's owner can edit or delete it; only a test's owner can enable/disable or run it
* Creating a test makes the logged-in user its owner
* Signup requires a valid, unused invite code; redeeming a code and creating its user happen in one transaction, and codes are single-use
* Admins create invite codes at `/invites`; plaintext codes are shown once and only their SHA-256 hashes are stored
* `/invites` and every `/servers` route are admin-only, and their navigation links are shown only to admins
* Signup usernames must be valid single URL path segments: use lowercase letters, digits, hyphens, and underscores, with no spaces or slashes; profile URLs are namespaced under `/users` so application routes do not conflict with usernames
* Overpass endpoints are shared globally and are not owned by individual users
* Single admin seeded at deploy time from environment variables (Helm secret); existing databases gain an admin flag without losing users
* Password stored as a salted hash (stdlib scrypt — simplest secure option); signup passwords must contain at least 12 characters
* Sessions via signed cookie
* Follow Bottle's recommended best practice for CSRF protection on every mutating request

## Database
* Tables:
    * Users
        * Username
        * Password (salted hash)
        * Admin flag
    * Invites
        * SHA-256 code hash
        * Creation timestamp and creating admin
        * Redemption timestamp and redeeming user, when used
    * Tests
        * Name
        * Query
        * Desired result (nonnegative integer)
        * Test type
        * User who owns test
        * User-supplied area name (label only)
        * Enabled
        * UTC run time
        * Interval seconds between runs (positive integer)
    * TestTypes
        * Name
    * Runs
        * Completion timestamp in UTC
        * Test
        * Desired count at the time of the run
        * Actual count, or null when no count could be parsed
        * Result: Pass, Fail, or Error
        * Full error text, when the result is Error
        * Overpass endpoint, or null if the endpoint was later deleted
    * Overpass endpoints
        * Name
        * URL
* Relationships
    * One User to many Tests
    * One Test to many Runs
    * One TestType to many Tests
    * One Overpass endpoint to many Runs
* Use integer primary keys and SQLite foreign-key enforcement
* Deleting a test cascades to its runs; deleting an endpoint sets its runs' endpoint reference to null
* Index runs by test and descending completion timestamp; retain all run history for now
* Seed the single initial TestType, Count
* Store queries in database
* Enable SQLite WAL mode + busy_timeout to handle concurrent writes

## Tests
* Each test's query targets a particular OSM boundary; the area name is a user-entered label (not enforced)
* Overpass servers are managed by admins on an admin-only servers page; the endpoints are shared by all users
* Queries are run against a random server from the shared Overpass endpoints list
* Queries must be in plain overpass syntax (not overpass turbo)
* Count queries must start with `[out:json];` and end with `out count;`, selecting only the object types to be counted
* The runner makes one HTTP POST with the query as the form-encoded `data` parameter to one randomly selected endpoint; no retries or failover
* Use a 10-second connection timeout and a 60-second read timeout
* Parse the integer `total` tag from the returned JSON count element; the test passes when it equals the desired number and fails when it differs
* An empty endpoint list produces an Error run
* For Error runs, store the full response body when available, along with the HTTP status or exception detail
* Three possible end results to display to end user:
    * Pass (green check on different green background)
    * Fail (red x on different red background)
    * Error (red explosion on black square)
* Result detection: a comparable count produces Pass or Fail; every other outcome produces Error, including syntax errors, invalid result types, timeouts, HTTP errors, rate limiting, and network failures
* Store the full error text with the run and make it available on the test detail page
* Every new run stores the desired count and, when available, the actual count; show both on test lists and in run history, with legacy or unavailable values displayed as dashes
* By default, tests run daily at the time the user creates them
* Time stored in UTC and translated in JavaScript to user time zone before presentation
* More test types will be created, but this initial type will be called "Count"
* Tests can be enabled/disabled by the user that created them
* Tests can be deleted by the user that created them
* Tests can be run on demand by the user that created them (no manual pause or stop)
* Scheduling: APScheduler IntervalTrigger anchored at the test's UTC run time; missed runs are ignored (no catch-up)
* Schedules are recreated from SQLite on application restart and updated immediately when a test is saved
* At most one run of a test may be active; scheduled and manual runs use the same per-test lock, and a run requested while that lock is held is skipped without creating a Run record
* Run-now reports when a run was skipped because the test is already running
* Disabling a test prevents new runs but does not interrupt an active run; deleting a test is refused while a run is active

## Testing
* Keep the normal unit-test suite isolated from the network
* Provide one opt-in integration test against a real Overpass server
* Use small, low-impact queries and careful request rates for live testing

## Future plans
* OpenStreetMap OAuth 2.0/OpenID Connect login, mapped to local users by stable OSM subject (`sub`), with a migration path for the existing admin account
* Run-now cooldown / rate limiting
* Password updates after initial deploy
* Application logging and monitoring
* Periodic SQLite .backup to object storage, with retention and restore testing
* Running-state spinner on the main page (test-ipv6.com style)
* Better Terraform state management: remote state with locking (e.g., Civo object store backend) instead of a local file; optionally evaluate Crossplane for stateless reconciliation
