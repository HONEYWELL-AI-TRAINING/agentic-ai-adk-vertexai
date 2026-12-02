"""Write the synthetic ticket export the Module 7 labs tune on.

    python make_history.py            # writes data/taxonomy.json, data/ticket_history.jsonl, data/backlog.jsonl

The history is **synthetic** and deterministic (fixed seed). It is shaped like a real export, because the
interesting work in this module is what a real export does to a tuning dataset:

* a taxonomy of 44 categories with a long tail (12 rare categories) and five house rules, where the house
  rule decides the label and the wording points to a different category;
* stub tickets, retired labels, labels typed into the description, repeat filings of one incident and
  repeat filings that carry two different labels;
* personal data and secrets pasted into descriptions (e-mail, phone, card number, token);
* a ``resolution`` field that is only known when a ticket is closed (a leakage trap), and a ``backlog``
  of unlabelled tickets for the distillation exercise.
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "data"
SEED = 7
SERVICES = ["orders-api", "payments-gateway", "inventory-sync", "auth-service", "search-api",
            "notification-worker", "reporting-etl", "checkout-web", "catalogue-service", "billing-batch"]
ENVS = ["prod", "prod", "prod", "staging", "uat"]

# (code, definition, frequency, titles, details). Frequency: C common, M medium, R rare (the long tail).
# Placeholders: {svc} service, {env} environment, {ver} release, {n} a number.
T = [
    ("deploy.build_failure", "A CI build or image build fails before anything is deployed", "C",
     ["{svc} build failing on main", "CI pipeline red for {svc} {ver}", "Docker image build breaks for {svc}"],
     ["The build step exited with code 1 after the dependency install. Nothing was released. Compile error in the {svc} module.",
      "Unit tests pass locally but the CI job fails at the packaging stage with a missing wheel. No release was started."]),
    ("deploy.rollout_stuck", "A release has started but the rollout does not finish", "M",
     ["{svc} {ver} rollout stuck at 40%", "Release of {svc} not completing", "Canary for {svc} will not promote"],
     ["The rollout of {ver} to {env} has been at 2 of 5 replicas for {n} minutes and neither completes nor rolls back.",
      "Canary stays at 10% traffic. The promotion job is waiting on a health gate that never reports."]),
    ("deploy.rollback_request", "A request to revert a release that already shipped", "M",
     ["Please roll back {svc} to previous release", "Revert {ver} on {svc}", "Rollback needed for {svc} {env}"],
     ["Release {ver} went live this morning and the team agrees it should be reverted to the previous tag.",
      "Product asks to undo the {ver} deployment on {env}; the change is complete, we just want the old version back."]),
    ("deploy.config_drift", "Running configuration differs from what the repository says it should be", "R",
     ["Config drift detected on {svc}", "{svc} {env} settings do not match git", "Terraform plan shows unexpected diff for {svc}"],
     ["The drift report shows {n} resources in {env} changed by hand. The repository and the live settings disagree.",
      "Someone edited an env var in the console. Terraform wants to revert it and we are not sure which side is right."]),
    ("deploy.pipeline_timeout", "A deployment pipeline job exceeds its time limit", "M",
     ["Deploy job for {svc} timed out", "Pipeline exceeded 60 minutes on {svc}", "Release pipeline hangs on approval step"],
     ["The deploy stage was cancelled after {n} minutes by the pipeline timeout. It was working yesterday.",
      "The job is queued behind other runners and then hits the time limit without starting the deploy."]),
    ("deploy.artifact_missing", "A required artifact or image is not in the registry", "M",
     ["Image for {svc} {ver} not found in registry", "Missing artifact when deploying {svc}", "Registry returns 404 for {svc} package"],
     ["The deploy asks for tag {ver} but the registry returns manifest unknown. The build reported success.",
      "The package was cleaned up by the retention policy and the deploy cannot pull it."]),
    ("avail.service_down", "A service is unreachable for users and not in the middle of a release", "C",
     ["{svc} is down in {env}", "Users cannot reach {svc}", "{svc} returning 503 for all requests"],
     ["All requests to {svc} fail with 503 since {n} minutes ago. No release is in progress. Customers are affected.",
      "The endpoint does not respond at all. Synthetic checks failed from every region."]),
    ("avail.health_check_failing", "A health or readiness probe fails while the service otherwise runs", "M",
     ["Readiness probe failing on {svc}", "Health check red for {svc} instance", "{svc} flapping in load balancer"],
     ["The readiness probe on {svc} returns 500 intermittently, so instances keep leaving rotation, although logs look normal.",
      "One of the {n} instances fails its liveness check every few minutes and is restarted."]),
    ("avail.pod_crashloop", "Containers restart repeatedly", "C",
     ["{svc} pod in CrashLoopBackOff", "Pods restarting repeatedly for {svc}", "{svc} container keeps restarting"],
     ["kubectl shows CrashLoopBackOff with {n} restarts. The last state is OOMKilled or exit code 137.",
      "The container starts, runs for a few seconds, and exits. The previous log ends at startup."]),
    ("avail.dependency_timeout", "A service fails because a downstream dependency does not answer", "M",
     ["{svc} timing out calling downstream", "Upstream timeout from {svc}", "{svc} errors: dependency not responding"],
     ["Calls from {svc} to the downstream API time out after 30 seconds. The downstream team says it is healthy.",
      "Requests fail with deadline exceeded when {svc} calls the partner endpoint; our own CPU is idle."]),
    ("perf.high_latency", "Responses are slow although the service is up", "C",
     ["{svc} slow in {env}", "High latency on {svc} requests", "p95 latency doubled for {svc}"],
     ["p95 latency rose from 300 ms to {n} ms. Requests succeed but users report the pages are slow.",
      "Response times are well above the SLO since this morning, no errors, no release."]),
    ("perf.memory_leak", "Memory grows steadily until the process is restarted", "M",
     ["Memory climbing on {svc}", "Possible memory leak in {svc}", "{svc} heap grows without bound"],
     ["Resident memory increases about {n} MB an hour and drops only after a restart. The heap dump shows retained sessions.",
      "The service needs a restart every day because memory never gets released."]),
    ("perf.cpu_saturation", "CPU is pinned at its limit", "M",
     ["{svc} CPU at 100%", "CPU saturation on {svc} nodes", "{svc} throttled on CPU"],
     ["CPU has been pinned at the limit on all replicas for {n} minutes and requests queue up behind it.",
      "Autoscaling maxed out and the nodes are still CPU throttled."]),
    ("perf.queue_backlog", "Messages or jobs queue up faster than they are processed", "M",
     ["Queue backlog growing for {svc}", "{svc} consumers falling behind", "Message lag on {svc} topic"],
     ["The queue depth is {n} thousand and growing; consumers are healthy but cannot keep up with the producers.",
      "Consumer lag has increased for hours and jobs are processed late."]),
    ("db.connection_pool", "Applications cannot get a database connection from the pool", "M",
     ["Connection pool exhausted on {svc}", "Too many connections from {svc}", "{svc} cannot acquire DB connection"],
     ["Errors say remaining connection slots are reserved or the pool is exhausted. Traffic is normal.",
      "{svc} logs show timeouts waiting for a connection from the pool after {n} seconds."]),
    ("db.deadlock", "Transactions deadlock and one is aborted", "R",
     ["Deadlock detected in {svc} database", "Transactions aborted: deadlock on {svc}", "Deadlock errors on order updates"],
     ["The database logs deadlock detected between two update transactions on the same rows, one is rolled back, {n} times today.",
      "Intermittent error 40P01 for concurrent writes from {svc}. Retrying sometimes helps."]),
    ("db.migration_failure", "A schema migration fails or leaves the schema half applied", "R",
     ["Migration failed on {svc} database", "Schema migration stuck for {svc}", "Alembic upgrade error on {env}"],
     ["The migration to revision {ver} failed halfway and the schema is now half applied. The release is blocked.",
      "ALTER TABLE ran out of lock time and the migration tool left the version table inconsistent."]),
    ("db.storage_full", "A database disk or tablespace is nearly full", "R",
     ["Database disk almost full for {svc}", "Storage 90% on {svc} primary", "Tablespace full on {env} database"],
     ["The disk on the {svc} database is at {n} percent and growing. Writes will fail when it reaches the limit.",
      "Autovacuum cannot reclaim space and the volume is nearly full."]),
    ("db.replica_lag", "A read replica falls behind the primary", "M",
     ["Replica lag on {svc} database", "Read replica behind primary", "Stale reads from {svc} replica"],
     ["Replication lag is {n} seconds. Reports read old data from the replica.",
      "The replica has fallen behind after a big batch write on the primary."]),
    ("net.dns_failure", "Names do not resolve", "M",
     ["DNS resolution failing for {svc}", "Cannot resolve {svc} hostname", "NXDOMAIN for internal service name"],
     ["The hostname returns NXDOMAIN from the cluster but resolves from my laptop. It started {n} minutes ago.",
      "Intermittent name resolution failures from {env} nodes; the resolver logs show SERVFAIL."]),
    ("net.tls_certificate", "A TLS certificate expired or does not validate", "M",
     ["Certificate expired on {svc}", "TLS handshake failing for {svc}", "SSL certificate warning on {svc} endpoint"],
     ["Clients report the certificate expired. The renewal job did not run and {svc} is rejecting handshakes.",
      "Certificate chain is incomplete on the {env} endpoint; browsers show a warning."]),
    ("net.egress", "Outbound traffic is blocked or restricted", "R",
     ["{svc} cannot reach external API", "Egress blocked from {env} subnet", "Outbound firewall rule needed for {svc}"],
     ["Calls from {svc} to the partner network time out; the egress firewall seems to drop them and an allow rule is needed.",
      "NAT gateway exhaustion, {n} dropped connections, for outbound calls to the internet."]),
    ("net.load_balancer", "A load balancer misroutes or rejects traffic", "M",
     ["Load balancer returning 502 for {svc}", "LB routing wrong backend for {svc}", "Sticky sessions broken on {svc}"],
     ["The load balancer returns 502 although healthy backends exist; the target group shows draining instances.",
      "Traffic is sent to only one of {n} backends after the listener rule change."]),
    ("iam.access_request", "A person asks for access to a system or role", "C",
     ["Access request for {svc} {env}", "Need read access to {svc}", "Please add me to the {svc} admins group"],
     ["I joined the team last week and need access to {svc} in {env}. My manager approved it in the thread.",
      "Please grant my user the viewer role on {svc}; I need it for an audit on Friday."]),
    ("iam.password_reset", "A user forgot a local password", "C",
     ["Forgot my password", "Password reset needed", "Cannot log in, forgot password"],
     ["I forgot the password for my local account and the reset e-mail does not arrive. Please reset it.",
      "My password expired and the self-service page rejects the new one."]),
    ("iam.sso_config", "Single sign-on is misconfigured for an application or group", "R",
     ["SSO login loops for {svc}", "SAML assertion rejected by {svc}", "Cannot log in through the company SSO"],
     ["Users are sent back to the login page after the identity provider step. Cannot reset password either, the account is federated.",
      "The SAML audience in the {svc} application does not match the identity provider configuration."]),
    ("iam.token_expiry", "Tokens or sessions expire sooner than intended", "R",
     ["Tokens expiring too early on {svc}", "Session logs users out after 5 minutes", "Refresh token rejected by {svc}"],
     ["Access tokens expire after {n} minutes instead of 60 and users must log in again. Refresh returns invalid_grant.",
      "The JWT exp claim is too short since the last auth change, so clients get 401 on long operations."]),
    ("iam.mfa_lockout", "A user is locked out because the second factor does not work", "M",
     ["Locked out: MFA code rejected", "New phone, cannot pass MFA", "MFA device lost"],
     ["I changed phones and the authenticator codes are not accepted. I cannot get into my account.",
      "My account is locked after too many MFA failures; please reset the second factor."]),
    ("sec.secret_exposure", "A credential, key or token was exposed outside a secret store", "R",
     ["API key committed to repository", "Secret pasted in chat", "Credentials visible in {svc} logs"],
     ["A {svc} API key was pushed to a public branch; rotate it. Please advise.",
      "A production token appears in plain text in a build log that many people can read."]),
    ("sec.vulnerability_alert", "A scanner reports a vulnerable dependency or image", "M",
     ["Critical CVE in {svc} dependency", "Scanner flags {svc} image", "Dependabot alert for {svc}"],
     ["The weekly scan reports a critical vulnerability in a library used by {svc}; a fixed version exists.",
      "The image scan fails the policy gate with {n} high severity findings in the base image."]),
    ("sec.suspicious_login", "Unusual sign-in activity on an account", "M",
     ["Suspicious login for user", "Logins from unusual country", "Possible account takeover"],
     ["Our monitoring shows sign-ins from two countries within ten minutes for the same user. The user says it was not them.",
      "There were {n} failed logins followed by a success from an unknown address."]),
    ("pay.charge_failure", "A card charge is declined or errors at the payment provider", "C",
     ["Card payments failing on {svc}", "Charge declined errors spike", "Payment error at checkout"],
     ["Customers see payment failed at checkout. The provider returns declined or do_not_honor for {n} percent of attempts.",
      "Charge requests to the payment provider return 402 and the order is not paid."]),
    ("pay.refund_request", "A request to return money to a customer", "M",
     ["Refund for order {n}", "Customer wants money back", "Please process refund"],
     ["The customer cancelled order {n} and is owed a refund of the full amount. Please process it.",
      "Double charged by mistake; support asks finance to refund the second payment."]),
    ("pay.settlement_delay", "Payouts or settlement files from the provider arrive late", "R",
     ["Settlement file missing for yesterday", "Payout from provider delayed", "Settlement report not received"],
     ["The daily settlement file from the payment provider has not arrived, so finance cannot reconcile. {n} hours late.",
      "Provider payout is two days late and the bank statement does not match the ledger."]),
    ("pay.webhook_missing", "Payment provider webhooks do not reach the system", "M",
     ["Payment webhooks not arriving", "No webhook events from provider", "Webhook signature failures on {svc}"],
     ["The provider dashboard shows events delivered but {svc} has received none since {n} minutes. Signature checks fail.",
      "Payment succeeded at the provider but the system never got the confirmation callback. Customer charged but order {n} still shows unpaid."]),
    ("ord.order_stuck", "An order does not progress through fulfilment", "C",
     ["Order {n} stuck in processing", "Orders not moving to shipped", "Order status not updating"],
     ["Order {n} has been in PROCESSING for two days and has not been picked. The customer is asking.",
      "A batch of orders sits in the pending state; the fulfilment job shows no errors."]),
    ("ord.duplicate_order", "The same order is created more than once", "R",
     ["Duplicate orders created", "Customer received two orders", "Same basket ordered twice"],
     ["One customer placed order {n} and the system created two identical orders a few seconds apart.",
      "Retry after a timeout created a second order; the customer was charged twice for the goods."]),
    ("ord.inventory_sync", "Stock levels differ between systems", "R",
     ["Inventory counts do not match", "Stock showing wrong in {svc}", "Inventory sync lagging"],
     ["The storefront shows {n} items in stock while the warehouse system says zero. The sync job succeeded.",
      "Oversold items because the inventory feed updates only every few hours."]),
    ("ord.wrong_total", "An order total, tax or discount is calculated wrongly", "M",
     ["Wrong total on order {n}", "Tax miscalculated at checkout", "Discount applied twice"],
     ["The order total is {n} too high because the discount code was applied twice.",
      "Tax is calculated for the wrong region on orders from the new market."]),
    ("req.onboarding", "Set up equipment and accounts for a new joiner", "R",
     ["New joiner setup for next Monday", "Onboarding checklist for new starter", "Accounts for new team member"],
     ["A new engineer starts on Monday. Please create the standard accounts, mailbox and laptop bundle.",
      "Onboarding request for a contractor joining the {svc} team for six months."]),
    ("req.hardware", "A request for a laptop, monitor or peripheral", "M",
     ["Need a new laptop", "Replacement monitor request", "Docking station broken"],
     ["My laptop battery no longer lasts an hour. Please order a replacement.",
      "Please send a second monitor to my home office, my manager has approved it."]),
    ("req.software_licence", "A request for a software licence or seat", "M",
     ["Licence needed for design tool", "Please add me to the IDE licence", "Need a seat for monitoring software"],
     ["I need a licence for the profiler for {svc}; the team has seats left.",
      "Our team is out of seats for the diagramming tool, please buy {n} more."]),
    ("mon.alert_noise", "An alert fires too often to be useful", "M",
     ["Too many alerts from {svc}", "Noisy alert on {svc} threshold", "Alert fatigue: pager firing nightly"],
     ["The same alert paged {n} times this week and each time it self-resolved. We need to tune or silence it.",
      "The threshold on {svc} is too sensitive and creates a flood of low-value notifications."]),
    ("mon.dashboard_broken", "A dashboard or metric panel shows no or wrong data", "M",
     ["Dashboard for {svc} shows no data", "Grafana panel broken", "Metrics missing for {svc}"],
     ["The {svc} dashboard panels say no data since the last agent upgrade. Logs are fine.",
      "The error-rate panel is flat zero although we know there were errors."]),
]

# The five house rules. The wording points to another category; the rule decides the label.
RULES = [
    ("R1", "A symptom seen during a deployment is deploy.*, not avail.* or perf.*", "deploy.rollout_stuck",
     ["{svc} returning 503 while {ver} rolls out", "Latency spike during {svc} deployment", "{svc} pods restarting mid-rollout of {ver}"],
     ["Users get 503 and the pods restart as {ver} is rolled out to {env}. The release has not finished.",
      "Response times jumped right after the rollout of {ver} began; the rollout is still in progress."]),
    ("R2", "Customer charged but order not updated is pay.webhook_missing, not ord.order_stuck or pay.charge_failure", "pay.webhook_missing",
     ["Customer charged but order {n} still unpaid", "Order {n} stuck unpaid though card was charged", "Paid at checkout, order not updated"],
     ["The customer's bank shows the charge and the order {n} still says awaiting payment, for several orders today.",
      "Orders remain pending after a successful card charge. Support sees the money at the provider."]),
    ("R3", "A password reset for an SSO-managed user is iam.sso_config, not iam.password_reset", "iam.sso_config",
     ["Cannot reset password, account is federated", "Password reset page says managed by SSO", "Forgot password for SSO account"],
     ["I forgot my password but the reset page says my account is managed by single sign-on and sends me nowhere.",
      "Reset link for the {svc} account is refused because it is federated through the identity provider."]),
    ("R4", "A credential found in code, logs or chat is sec.secret_exposure, never iam.*", "sec.secret_exposure",
     ["Please rotate the {svc} token", "Password visible in a script", "Key shared in chat, needs rotation"],
     ["A password for the {svc} account was pasted into a team chat channel. It must be rotated and revoked.",
      "A service account key sits in a public repository. Please reset the credential and revoke the old one."]),
    ("R5", "A disk or storage warning on a database is db.storage_full, not mon.alert_noise or perf.*", "db.storage_full",
     ["Disk alert firing on {svc} database", "Storage warning for primary database", "Volume 91% alert on database host"],
     ["The disk usage alert on the {svc} database has fired {n} times; the volume really is nearly full.",
      "Monitoring warns that the database volume is at {n} percent. It is the data volume, not a noisy threshold."]),
]
VAGUE = ["Issue with {svc}", "Help needed on {svc}", "Problem in {env}", "{svc} not working properly", "Urgent: {svc}", "Question about {svc}"]
RETIRED = ["misc.other", "deploy.failure", "net.timeout"]
NOISE = ["Please advise.", "Thanks in advance.", "Seen in {env}.", "Urgent for the customer.", "Not sure if related to last week's change.",
         "Happy to jump on a call.", "Logs attached in the usual place."]
TRACES = ["\nTraceback: File \"/app/{svc}/main.py\", line {n}, in handle\n  raise TimeoutError",
          "\nERROR {svc} [{env}] request_id=a{n}f9 status=500 duration={n}ms"]
NAMES = ["a.rao", "m.silva", "k.nguyen", "j.okafor", "s.larsen", "p.haddad", "t.moreau", "l.chen", "d.novak", "r.iyer"]
FREQ = {"C": 60, "M": 24, "R": 9}


def weight_for(code: str) -> int:
    return FREQ[next(t[2] for t in T if t[0] == code)]


def fill(text: str, rng: random.Random, svc: str, env: str) -> str:
    return text.format(svc=svc, env=env, ver=f"v{rng.randint(1, 4)}.{rng.randint(0, 19)}.{rng.randint(0, 9)}", n=rng.randint(3, 480))


def typo(text: str, rng: random.Random) -> str:
    words = text.split(" ")
    for i, w in enumerate(words):
        if len(w) > 5 and rng.random() < 0.05:
            j = rng.randrange(1, len(w) - 2)
            words[i] = w[:j] + w[j + 1] + w[j] + w[j + 2:]
    return " ".join(words)


def make_ticket(code: str, rng: random.Random, when: datetime, *, rule: bool) -> dict:
    svc, env = rng.choice(SERVICES), rng.choice(ENVS)
    if rule:
        titles, details = next((r[3], r[4]) for r in RULES if r[2] == code)
    else:
        titles, details = next((t[3], t[4]) for t in T if t[0] == code)
    title = fill(rng.choice(titles), rng, svc, env)
    body = fill(rng.choice(details), rng, svc, env)
    if not rule:
        r = rng.random()
        if r < 0.18:        # vague title: the description has to carry the label
            title = fill(rng.choice(VAGUE), rng, svc, env)
        elif r < 0.33:      # a sibling category's description: the title has to carry the label
            sibs = [t for t in T if t[0].split(".")[0] == code.split(".")[0] and t[0] != code]
            if sibs:
                body = fill(rng.choice(rng.choice(sibs)[4]), rng, svc, env)
    if rng.random() < 0.5:
        body += " " + fill(rng.choice(NOISE), rng, svc, env)
    if rng.random() < 0.12:
        body += fill(rng.choice(TRACES), rng, svc, env)
    who = rng.choice(NAMES)
    roll = rng.random()
    if roll < 0.20:
        body += f" Reported by {who}@example-corp.test."
    elif roll < 0.30:
        body += f" Call me on +44 7{rng.randint(100, 999)} {rng.randint(100000, 999999)}."
    elif roll < 0.34:
        body += f" The customer paid with card 4{rng.randint(100, 999)} {rng.randint(1000, 9999)} {rng.randint(1000, 9999)} {rng.randint(1000, 9999)}."
    elif roll < 0.37:
        body += f" Token used: tok_live_{rng.getrandbits(64):016x}."
    prio = rng.choices(["P1", "P2", "P3", "P4"], [1, 3, 5, 2])[0]
    return {"service": svc, "priority": prio, "title": typo(title, rng), "description": typo(body, rng),
            "reporter": f"{who}@example-corp.test", "category": code, "created_at": when.isoformat(timespec="seconds")}


def build(seed: int = SEED) -> tuple[list[dict], list[dict]]:
    rng = random.Random(seed)
    start, span = datetime(2025, 7, 1, 8), timedelta(days=365)
    rule_labels = {r[2] for r in RULES}
    tickets: list[dict] = []
    for code, *_ in T:
        n = int(weight_for(code) * rng.uniform(0.85, 1.15))
        for _ in range(n):
            when = start + span * rng.random()
            use_rule = code in rule_labels and rng.random() < 0.55
            tickets.append(make_ticket(code, rng, when, rule=use_rule))
    # Planted problems, the ones a real export has.
    for t in tickets:
        r = rng.random()
        t["group_id"] = None
        if rng.random() < 0.05:                              # an annotator picked a neighbouring category
            sibs = [x[0] for x in T if x[0].split(".")[0] == t["category"].split(".")[0] and x[0] != t["category"]]
            if sibs:
                t["category"] = rng.choice(sibs)
        t["resolution"] = f"Closed as {t['category']} after {rng.randint(1, 9)} days."
        if r < 0.02:
            t["description"] = rng.choice(["", "pls fix", "see title", "urgent!!"])
        elif r < 0.035:
            t["category"] = rng.choice(RETIRED)
        elif r < 0.055:
            t["description"] += rng.choice([f" Category: {t['category']}", f" [{t['category']}]"])
    extra = []
    for t in rng.sample(tickets, 120):                      # one incident filed several times
        gid = f"G{rng.getrandbits(24):06x}"
        t["group_id"] = gid
        for _ in range(rng.randint(1, 3)):
            c = dict(t)
            c["created_at"] = (datetime.fromisoformat(t["created_at"]) + timedelta(minutes=rng.randint(2, 600))).isoformat(timespec="seconds")
            c["description"] = typo(t["description"], rng)
            extra.append(c)
    groups = {}
    for c in extra:
        groups.setdefault(c["group_id"], []).append(c)
    for gid, items in list(groups.items())[:16]:            # two labels for one incident
        other = rng.choice([x[0] for x in T if x[0] != items[0]["category"]])
        items[0]["category"] = other
    tickets += extra
    rng.shuffle(tickets)
    tickets.sort(key=lambda t: t["created_at"])
    for i, t in enumerate(tickets):
        t["id"] = f"INC-{100001 + i}"
    # Unlabelled backlog for distillation: same generator, later dates, no label.
    backlog = []
    for code, *_ in T:
        for _ in range(max(2, weight_for(code) // 6)):
            b = make_ticket(code, rng, datetime(2026, 7, 1, 8) + timedelta(days=rng.randint(0, 150)), rule=code in rule_labels and rng.random() < 0.55)
            b.pop("category")
            backlog.append(b)
    rng.shuffle(backlog)
    for i, b in enumerate(backlog):
        b["id"] = f"INC-{200001 + i}"
    return tickets, backlog


def main() -> None:
    tickets, backlog = build()
    DATA.mkdir(exist_ok=True)
    taxonomy = {"version": "v3", "categories": [{"code": c, "definition": d, "frequency": f, "example": fill(ti[0], random.Random(0), "orders-api", "prod")} for c, d, f, ti, _ in T],
                "house_rules": [{"id": r[0], "rule": r[1], "label": r[2]} for r in RULES]}
    (DATA / "taxonomy.json").write_text(json.dumps(taxonomy, indent=2) + "\n")
    (DATA / "ticket_history.jsonl").write_text("".join(json.dumps(t) + "\n" for t in tickets))
    (DATA / "backlog.jsonl").write_text("".join(json.dumps(b) + "\n" for b in backlog))
    print(f"{len(tickets)} history tickets, {len(backlog)} unlabelled backlog tickets, {len(T)} categories, {len(RULES)} house rules")


if __name__ == "__main__":
    main()
