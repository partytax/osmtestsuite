# OpenStreetMap test suite runner

## Summary
* Web application
* Allows user to create tests
* A test consists of an overpass query along with a desired result
* Each test is run daily by default, but interval can be configured
* Main page is a list of these tests with friendly name, queried area (user-entered label), and most recent result
* Clicking on a test goes to a detail page: name at top, query collapsed (click to expand), then a table of runs and results
* Tests can be edited if user is logged in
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
* Civo managed K3s (created without the marketplace traefik2 apps; cert-manager kept)
* Helm chart
* Github CI
* Infrastructure (cluster, VPC, firewall, load balancer, DNS) deployed with Terraform (civo/civo provider); Helm deploys the app on top. Terraform state file stored locally for now
* Traefik v3 via official Helm chart (self-managed, not marketplace), Gateway API provider enabled
* Gateway API standard-channel CRDs installed once per cluster
* One shared Gateway terminates TLS for all apps; one HTTPRoute per app
* Traefik exposed via Service type LoadBalancer → Civo-provisioned external load balancer
* cert-manager + Let's Encrypt: ClusterIssuer once per cluster; certificate issued via annotation on the Gateway
* Own domain (value stored in Github CI secrets); DNS A record points at the Civo load balancer public IP
* SQLite constraints: single replica, PVC for the database file, Recreate update strategy (ReadWriteOnce volume)
* Backup: periodic SQLite .backup to object storage
* Security: Civo's default firewall rules are permissive and apply to managed K3s, not just VPS — the auto-created cluster firewall opens the Kubernetes API (6443) to 0.0.0.0/0. Tighten before production: restrict 6443 to an admin/bastion IP (kubectl via SSH tunnel), restrict SSH, and allow only the ingress path (Civo LB → NodePorts → Traefik) plus required inter-node traffic

## Auth
* Reads are public; all writes (create, edit, enable/disable, delete, run) require login
* Single admin seeded at deploy time from environment variables (Helm secret)
* Password stored as a salted hash (stdlib scrypt — simplest secure option)
* Sessions via signed cookie

## Database
* Tables:
    * Users (initially just one but want concept in the schema)
        * Username
        * Password (salted hash)
    * Tests
        * Name
        * Query
        * Desired result
        * User who owns test
        * User-supplied area name (label only)
        * Enabled
        * UTC run time
        * Interval seconds between runs
    * TestTypes
        * Name
    * Runs
        * Timestamp
        * Test
        * Result
        * Overpass endpoint
    * Overpass endpoints
        * Name
        * URL
* Relationships
    * One User to many Tests
    * One Test to many Runs
    * One TestType to many Tests
    * One Overpass endpoint to many Runs
* Store queries in database
* Enable SQLite WAL mode + busy_timeout to handle concurrent writes

## Tests
* Each test's query targets a particular OSM boundary; the area name is a user-entered label (not enforced)
* Overpass servers are managed by the user on a servers page
* Queries are run against a random server from the user-managed Overpass endpoints list
* Queries must be in plain overpass syntax (not overpass turbo)
* The user writes the query ending in `out count;`, selecting only the object types to be counted; the test passes when the returned total equals the desired number
* Five possible end results to display to end user:
    * Pass (green check on different green background)
    * Fail (red x on different red background)
    * Syntax error (red explosion on black square)
    * Invalid query result type that cannot be compared to desired (red zigzag on black square)
    * Timeout, too many requests, etc. (red clock on black square)
* Result detection: HTTP 400 parse error → syntax error; 429/5xx/network failure → timeout bucket; HTTP 200 with a timeout remark → timeout bucket
* By default, tests run daily at the time the user creates them
* Time stored in UTC and translated in JavaScript to user time zone before presentation
* More test types will be created, but this initial type will be called "Count"
* Tests can be enabled/disabled by the user that created them
* Tests can be deleted by the user that created them
* Tests can be run on demand by the user that created them (no manual pause or stop)
* Scheduling: APScheduler IntervalTrigger anchored at the test's UTC run time; missed runs are ignored (no catch-up); a new run cancels any in-flight run of the same test

## Future plans
* Run-now cooldown / rate limiting
* Running-state spinner on the main page (test-ipv6.com style)
* Richer Runs table: store the actual count and error detail per run, so failures show the number that caused them
* Better Terraform state management: remote state with locking (e.g., Civo object store backend) instead of a local file; optionally evaluate Crossplane for stateless reconciliation
