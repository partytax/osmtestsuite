# OpenStreetMap test suite runner

## Summary
* Web application
* Allows user to create tests
* A test consists of an overpass query along with a desired result
* Each test is run daily by default, but interval can be configured
* Main page is a list of these tests with friendly name, queried area (derived from ID , and most recent result
* Clicking on a test goes to page where test can be viewed
* Tests can be edited if user is logged in
* Hardcoded admin username/password at deploy time

## Design principles
* Worse is better
* Visual style like test-ipv6.com

## App technology
* Python Bottle web framework
* Use whatever cron system is most easily managed by Bottle
* Minimal javascript
* SQLite
* Gunicorn (single worker, gthread; serves plain HTTP behind the Traefik edge)
* APScheduler for jobs

# Deployment technology
* Civo managed K3s (created without the marketplace traefik2 apps; cert-manager kept)
* Helm chart
* Github CI
* Traefik v3 via official Helm chart (self-managed, not marketplace), Gateway API provider enabled
* Gateway API standard-channel CRDs installed once per cluster
* One shared Gateway terminates TLS for all apps; one HTTPRoute per app
* Traefik exposed via Service type LoadBalancer → Civo-provisioned external load balancer
* cert-manager + Let's Encrypt: ClusterIssuer once per cluster; certificate issued via annotation on the Gateway

## Database
* Tables:
    * Users (initially just one but want concept in the schema)
        * Username
        * Password
    * Tests
        * Name
        * Query
        * Desired result
        * User who owns test
        * User-supplied area name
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
* Every test specifies a particular OSM boundary to query within
* Queries are run against random set of public overpass servers
* Queries must be in plain overpass syntax (not overpass turbo)
* Queries produce a count of matching objects
* Query result number is compared to desired number
* Four possible end results to display to end user:
    * Pass (green check on different green background)
    * Fail (red x on different red background)
    * Syntax error (red explosion on black square)
    * Invalid query result type that cannot be compared to desired (red zigzag on black square)
    * Timeout, too many requests, etc. (red clock on black square)
* Currently running tests show a spinner like test-ipv6.com
* By default, tests run daily at the time the user creates them
* Time stored in UTC and translated in JavaScript to user time zone before presentation
* More test types will be created, but this intial type will be called "Count"
* Tests can be enabled/disabled by the user that created them
* Tests can be run on demand by the user than created them (no pause or stop for sake of simplicity)
