# payments-api runbook

Owner: payments-platform. Review cycle: quarterly. Synthetic lab document.

## Service overview

payments-api authorises and settles card payments for checkout and for the month-end
settlement batch. It runs on GKE in the `payments` namespace with 3 replicas behind the
internal load balancer, and it is owned by the payments-platform team. It is tier-1: an
outage stops checkout within minutes, and a degraded rollout reduces capacity without an
alert unless the error budget burn rate rises.

Upstream callers are orders-api (checkout) and the settlement scheduler. Downstream it
calls postgres-payments (primary store), ledger-api (double-entry ledger) and identity-svc
(token introspection). Each pod loads the merchant routing cache into memory at start-up;
the cache is roughly 1.2 GB and is rebuilt from postgres-payments on every new pod.

Reference commands:

```bash
kubectl -n payments get deploy payments-api -o wide
kubectl -n payments get svc payments-api
```

Settings by environment:

| Environment | replicas | cpu request | memory limit | readiness timeout | pool size | warm-up budget |
| --- | --- | --- | --- | --- | --- | --- |
| dev | 1 | 1000m | 4Gi | 30s | 40 | 40s |
| test | 2 | 1000m | 2Gi | 30s | 20 | 35s |
| staging | 3 | 1000m | 3Gi | 30s | 30 | 30s |
| perf | 4 | 750m | 3Gi | 30s | 40 | 45s |
| dr | 3 | 750m | 2Gi | 30s | 40 | 35s |
| canary | 2 | 750m | 3Gi | 30s | 40 | 45s |
| prod-eu | 2 | 500m | 2Gi | 30s | 30 | 35s |
| prod-us | 3 | 750m | 2Gi | 30s | 40 | 35s |
| prod-apac | 4 | 500m | 3Gi | 30s | 20 | 35s |
| prod-latam | 2 | 500m | 3Gi | 30s | 20 | 30s |

Checklist before you close an action from this section:

- [ ] Confirm that the incident ID is in every command you post to the channel.
- [ ] Confirm that a second engineer has read the command before it runs in production.
- [ ] Confirm that the comms lead has the customer-facing wording for any user impact.
- [ ] Confirm that the change request ID is recorded when the action changes the cluster.
- [ ] Confirm that the dashboard link in the ticket points at the right time range.

Known issues and notes:

- Synthetic checks for service overview run every five minutes and may lag behind a fast rollout.
- Older tickets refer to the service overview steps by their 2025 names; search by symptom instead.
- The staging copy of the service overview settings drifts from production between releases.
- Dashboards in the service overview panel group lag by up to two minutes after a deploy.
- A runbook review in October left two service overview steps unverified in the dr environment.

Change history:

| Date | Change | Author |
| --- | --- | --- |
| 2026-10-02 | Revised the service overview notes after review 1 | payments-platform |
| 2026-11-05 | Revised the service overview notes after review 2 | payments-platform |
| 2026-10-08 | Revised the service overview notes after review 3 | payments-platform |
| 2026-09-11 | Revised the service overview notes after review 4 | payments-platform |
| 2026-08-14 | Revised the service overview notes after review 5 | payments-platform |
| 2026-10-17 | Revised the service overview notes after review 6 | payments-platform |
| 2026-08-20 | Revised the service overview notes after review 7 | payments-platform |
| 2026-11-23 | Revised the service overview notes after review 8 | payments-platform |
| 2026-11-26 | Revised the service overview notes after review 9 | payments-platform |
| 2026-10-29 | Revised the service overview notes after review 10 | payments-platform |

## Dashboards and alerts

Start every investigation on the "payments-api / golden signals" dashboard: request rate,
error rate, p95 latency and saturation per pod. The "rollout" panel shows ready replicas
per ReplicaSet, so a stuck rollout appears as a new ReplicaSet that never reaches its
desired count while the previous ReplicaSet keeps serving.

Alerts page the payments-platform on-call rotation. A firing alert links to this runbook
section by name. Silence an alert only from the incident channel, with the incident ID in
the silence comment, and never for longer than two hours.

Reference commands:

```bash
opsctl dashboard open payments-api/golden-signals
opsctl alerts list --service payments-api --firing
```

Settings by environment:

| Environment | replicas | cpu request | memory limit | readiness timeout | pool size | warm-up budget |
| --- | --- | --- | --- | --- | --- | --- |
| dev | 4 | 750m | 2Gi | 30s | 40 | 30s |
| test | 3 | 750m | 4Gi | 30s | 40 | 45s |
| staging | 2 | 750m | 2Gi | 30s | 20 | 35s |
| perf | 3 | 1000m | 2Gi | 30s | 20 | 30s |
| dr | 4 | 500m | 3Gi | 30s | 20 | 35s |
| canary | 3 | 500m | 3Gi | 30s | 30 | 45s |
| prod-eu | 3 | 500m | 3Gi | 30s | 40 | 40s |
| prod-us | 1 | 500m | 3Gi | 30s | 20 | 40s |
| prod-apac | 4 | 750m | 4Gi | 30s | 30 | 35s |
| prod-latam | 3 | 750m | 4Gi | 30s | 20 | 45s |

Alert catalogue:

| Alert | Condition | Severity | Section |
| --- | --- | --- | --- |
| PaymentsApiErrorBudgetBurn | error budget burn > 14x over 1h | page | Dashboards and alerts |
| PaymentsApiP95Latency | p95 > 800 ms for 10 min | page | Database connections |
| PaymentsApiRolloutStalled | new ReplicaSet not progressing for 15 min | page | Deployments and rollout |
| PaymentsApiPodNotReady | pod not ready for 10 min | ticket | Readiness and startup probes |
| PaymentsApiCacheWarmupSlow | warm-up longer than budget | ticket | Cache warm-up |
| PaymentsApiDbPoolSaturation | pool usage > 85% for 5 min | page | Database connections |
| PaymentsApiLedgerErrors | ledger-api 5xx > 1% for 5 min | page | Escalation and communications |
| PaymentsApiCertExpiry | TLS certificate expires in < 14 days | ticket | Service overview |

Checklist before you close an action from this section:

- [ ] Confirm that the change request ID is recorded when the action changes the cluster.
- [ ] Confirm that the dashboard link in the ticket points at the right time range.
- [ ] Confirm that the comms lead has the customer-facing wording for any user impact.
- [ ] Confirm that the timeline entry has the UTC time, the actor and the outcome.
- [ ] Confirm that the incident ID is in every command you post to the channel.

Known issues and notes:

- The staging copy of the dashboards and alerts settings drifts from production between releases.
- Older tickets refer to the dashboards and alerts steps by their 2025 names; search by symptom instead.
- Dashboards in the dashboards and alerts panel group lag by up to two minutes after a deploy.
- A runbook review in October left two dashboards and alerts steps unverified in the dr environment.
- Synthetic checks for dashboards and alerts run every five minutes and may lag behind a fast rollout.

Change history:

| Date | Change | Author |
| --- | --- | --- |
| 2026-10-02 | Revised the dashboards and alerts notes after review 1 | payments-platform |
| 2026-09-05 | Revised the dashboards and alerts notes after review 2 | payments-platform |
| 2026-10-08 | Revised the dashboards and alerts notes after review 3 | payments-platform |
| 2026-09-11 | Revised the dashboards and alerts notes after review 4 | payments-platform |
| 2026-11-14 | Revised the dashboards and alerts notes after review 5 | payments-platform |
| 2026-11-17 | Revised the dashboards and alerts notes after review 6 | payments-platform |
| 2026-10-20 | Revised the dashboards and alerts notes after review 7 | payments-platform |
| 2026-09-23 | Revised the dashboards and alerts notes after review 8 | payments-platform |
| 2026-08-26 | Revised the dashboards and alerts notes after review 9 | payments-platform |
| 2026-09-29 | Revised the dashboards and alerts notes after review 10 | payments-platform |

## Deployments and rollout

Releases go through the deployment pipeline as DEP- records. The pipeline applies the new
Deployment spec and watches the rollout with maxSurge 1 and maxUnavailable 0, so the old
ReplicaSet keeps serving until each new pod passes its readiness check. A rollout that
makes no progress for 15 minutes is paused automatically and the DEP- record is marked
"stalled"; the pipeline does not roll back on its own.

To inspect a stalled rollout, compare the new ReplicaSet's pod events with the previous
release's: image pull, container start, readiness and liveness results. Most stalls in the
last year were configuration changes shipped with the release, not code defects.

Reference commands:

```bash
kubectl -n payments rollout status deploy/payments-api
kubectl -n payments get rs -l app=payments-api
opsctl dep show DEP-<id>
```

Settings by environment:

| Environment | replicas | cpu request | memory limit | readiness timeout | pool size | warm-up budget |
| --- | --- | --- | --- | --- | --- | --- |
| dev | 3 | 1000m | 2Gi | 30s | 20 | 35s |
| test | 3 | 500m | 2Gi | 30s | 20 | 45s |
| staging | 2 | 1000m | 3Gi | 30s | 20 | 35s |
| perf | 4 | 1000m | 2Gi | 30s | 30 | 45s |
| dr | 3 | 250m | 3Gi | 30s | 20 | 35s |
| canary | 3 | 750m | 2Gi | 30s | 30 | 45s |
| prod-eu | 4 | 250m | 2Gi | 30s | 30 | 40s |
| prod-us | 4 | 750m | 3Gi | 30s | 40 | 45s |
| prod-apac | 3 | 750m | 4Gi | 30s | 40 | 30s |
| prod-latam | 1 | 250m | 2Gi | 30s | 30 | 40s |

Checklist before you close an action from this section:

- [ ] Confirm that the incident ID is in every command you post to the channel.
- [ ] Confirm that the comms lead has the customer-facing wording for any user impact.
- [ ] Confirm that the change request ID is recorded when the action changes the cluster.
- [ ] Confirm that a second engineer has read the command before it runs in production.
- [ ] Confirm that the dashboard link in the ticket points at the right time range.

Known issues and notes:

- Synthetic checks for deployments and rollout run every five minutes and may lag behind a fast rollout.
- Dashboards in the deployments and rollout panel group lag by up to two minutes after a deploy.
- The deployments and rollout alerts are noisy during the nightly batch; check the batch schedule before paging.
- Older tickets refer to the deployments and rollout steps by their 2025 names; search by symptom instead.
- The staging copy of the deployments and rollout settings drifts from production between releases.

Change history:

| Date | Change | Author |
| --- | --- | --- |
| 2026-10-02 | Revised the deployments and rollout notes after review 1 | payments-platform |
| 2026-09-05 | Revised the deployments and rollout notes after review 2 | payments-platform |
| 2026-09-08 | Revised the deployments and rollout notes after review 3 | payments-platform |
| 2026-11-11 | Revised the deployments and rollout notes after review 4 | payments-platform |
| 2026-10-14 | Revised the deployments and rollout notes after review 5 | payments-platform |
| 2026-09-17 | Revised the deployments and rollout notes after review 6 | payments-platform |
| 2026-09-20 | Revised the deployments and rollout notes after review 7 | payments-platform |
| 2026-09-23 | Revised the deployments and rollout notes after review 8 | payments-platform |
| 2026-08-26 | Revised the deployments and rollout notes after review 9 | payments-platform |
| 2026-10-29 | Revised the deployments and rollout notes after review 10 | payments-platform |

## Readiness and startup probes

The readiness probe calls GET /ready on port 8080. A pod is added to the load balancer only
after the probe succeeds, so a probe that times out keeps the pod out of rotation and
stalls a rollout. The current settings are timeoutSeconds 30, periodSeconds 10,
failureThreshold 3 and initialDelaySeconds 0.

If pods are slow to start, raise readinessProbe timeoutSeconds and initialDelaySeconds
above the measured start-up time, then redeploy. Measure start-up on a canary pod first:
the "startup complete" log line reports the total time. Keep the liveness probe on
/healthz, which must stay local and must not call dependencies.

Reference commands:

```bash
kubectl -n payments describe pod <pod>
kubectl -n payments get deploy payments-api -o jsonpath='{.spec.template.spec.containers[0].readinessProbe}'
```

Settings by environment:

| Environment | replicas | cpu request | memory limit | readiness timeout | pool size | warm-up budget |
| --- | --- | --- | --- | --- | --- | --- |
| dev | 1 | 250m | 3Gi | 30s | 40 | 40s |
| test | 2 | 1000m | 2Gi | 30s | 20 | 35s |
| staging | 1 | 750m | 4Gi | 30s | 40 | 30s |
| perf | 4 | 250m | 3Gi | 30s | 30 | 30s |
| dr | 3 | 500m | 4Gi | 30s | 20 | 45s |
| canary | 1 | 750m | 3Gi | 30s | 40 | 40s |
| prod-eu | 3 | 1000m | 4Gi | 30s | 40 | 35s |
| prod-us | 4 | 250m | 4Gi | 30s | 20 | 35s |
| prod-apac | 2 | 750m | 4Gi | 30s | 20 | 45s |
| prod-latam | 3 | 750m | 3Gi | 30s | 30 | 40s |

Checklist before you close an action from this section:

- [ ] Confirm that the timeline entry has the UTC time, the actor and the outcome.
- [ ] Confirm that the dashboard link in the ticket points at the right time range.
- [ ] Confirm that the comms lead has the customer-facing wording for any user impact.
- [ ] Confirm that the incident ID is in every command you post to the channel.
- [ ] Confirm that a second engineer has read the command before it runs in production.

Known issues and notes:

- Dashboards in the readiness and startup probes panel group lag by up to two minutes after a deploy.
- A runbook review in October left two readiness and startup probes steps unverified in the dr environment.
- Older tickets refer to the readiness and startup probes steps by their 2025 names; search by symptom instead.
- The readiness and startup probes alerts are noisy during the nightly batch; check the batch schedule before paging.
- The staging copy of the readiness and startup probes settings drifts from production between releases.

Change history:

| Date | Change | Author |
| --- | --- | --- |
| 2026-09-02 | Revised the readiness and startup probes notes after review 1 | payments-platform |
| 2026-08-05 | Revised the readiness and startup probes notes after review 2 | payments-platform |
| 2026-08-08 | Revised the readiness and startup probes notes after review 3 | payments-platform |
| 2026-11-11 | Revised the readiness and startup probes notes after review 4 | payments-platform |
| 2026-10-14 | Revised the readiness and startup probes notes after review 5 | payments-platform |
| 2026-08-17 | Revised the readiness and startup probes notes after review 6 | payments-platform |
| 2026-11-20 | Revised the readiness and startup probes notes after review 7 | payments-platform |
| 2026-09-23 | Revised the readiness and startup probes notes after review 8 | payments-platform |
| 2026-09-26 | Revised the readiness and startup probes notes after review 9 | payments-platform |
| 2026-11-29 | Revised the readiness and startup probes notes after review 10 | payments-platform |

## Cache warm-up

On start-up each pod rebuilds the merchant routing cache before it reports ready. Warm-up
time grows with the number of merchants and with postgres-payments load; month-end and
the first hour after a large merchant import are the slowest periods. The pod logs report
warm-up progress every few seconds and a final "startup complete" line.

To shorten warm-up, enable the routing-cache snapshot so a new pod loads the last snapshot
and replays only recent changes. Snapshots are written every 30 minutes by the
cache-snapshot CronJob in the same namespace.

Reference commands:

```bash
kubectl -n payments logs <pod> | grep -E 'warm-up|startup complete'
kubectl -n payments get cronjob cache-snapshot
```

Settings by environment:

| Environment | replicas | cpu request | memory limit | readiness timeout | pool size | warm-up budget |
| --- | --- | --- | --- | --- | --- | --- |
| dev | 1 | 1000m | 2Gi | 30s | 40 | 30s |
| test | 1 | 500m | 4Gi | 30s | 30 | 35s |
| staging | 3 | 500m | 2Gi | 30s | 40 | 40s |
| perf | 3 | 250m | 3Gi | 30s | 20 | 35s |
| dr | 4 | 250m | 2Gi | 30s | 30 | 30s |
| canary | 4 | 750m | 3Gi | 30s | 20 | 45s |
| prod-eu | 2 | 1000m | 2Gi | 30s | 20 | 40s |
| prod-us | 2 | 250m | 2Gi | 30s | 20 | 35s |
| prod-apac | 3 | 750m | 3Gi | 30s | 40 | 40s |
| prod-latam | 2 | 250m | 3Gi | 30s | 20 | 40s |

Checklist before you close an action from this section:

- [ ] Confirm that the change request ID is recorded when the action changes the cluster.
- [ ] Confirm that the incident ID is in every command you post to the channel.
- [ ] Confirm that the dashboard link in the ticket points at the right time range.
- [ ] Confirm that a second engineer has read the command before it runs in production.
- [ ] Confirm that the comms lead has the customer-facing wording for any user impact.

Known issues and notes:

- Older tickets refer to the cache warm-up steps by their 2025 names; search by symptom instead.
- The cache warm-up alerts are noisy during the nightly batch; check the batch schedule before paging.
- A runbook review in October left two cache warm-up steps unverified in the dr environment.
- Synthetic checks for cache warm-up run every five minutes and may lag behind a fast rollout.
- Dashboards in the cache warm-up panel group lag by up to two minutes after a deploy.

Change history:

| Date | Change | Author |
| --- | --- | --- |
| 2026-08-02 | Revised the cache warm-up notes after review 1 | payments-platform |
| 2026-10-05 | Revised the cache warm-up notes after review 2 | payments-platform |
| 2026-10-08 | Revised the cache warm-up notes after review 3 | payments-platform |
| 2026-11-11 | Revised the cache warm-up notes after review 4 | payments-platform |
| 2026-08-14 | Revised the cache warm-up notes after review 5 | payments-platform |
| 2026-11-17 | Revised the cache warm-up notes after review 6 | payments-platform |
| 2026-11-20 | Revised the cache warm-up notes after review 7 | payments-platform |
| 2026-11-23 | Revised the cache warm-up notes after review 8 | payments-platform |
| 2026-10-26 | Revised the cache warm-up notes after review 9 | payments-platform |
| 2026-11-29 | Revised the cache warm-up notes after review 10 | payments-platform |

## Rollback

Rollback is a change. Under POL-004 automation is read-only, so the Service Desk Agent never
rolls back; a human release manager runs the pipeline's rollback job after a change
request is approved (KB-0112). During the month-end settlement window a rollback also
needs the settlement owner's agreement, because a release may carry a schema migration
that the previous version cannot read.

Before you propose a rollback, check whether the release includes a migration, whether the
previous ReplicaSet is still serving, and whether a forward fix is smaller.

Reference commands:

```bash
opsctl change new --service payments-api --type rollback
opsctl pipeline rollback --dep DEP-<id> --approved-change CR-<id>
```

Settings by environment:

| Environment | replicas | cpu request | memory limit | readiness timeout | pool size | warm-up budget |
| --- | --- | --- | --- | --- | --- | --- |
| dev | 2 | 750m | 4Gi | 30s | 40 | 30s |
| test | 2 | 1000m | 3Gi | 30s | 20 | 40s |
| staging | 4 | 500m | 4Gi | 30s | 40 | 45s |
| perf | 3 | 250m | 4Gi | 30s | 30 | 35s |
| dr | 1 | 250m | 3Gi | 30s | 40 | 30s |
| canary | 3 | 250m | 3Gi | 30s | 40 | 30s |
| prod-eu | 3 | 250m | 4Gi | 30s | 30 | 35s |
| prod-us | 3 | 750m | 2Gi | 30s | 40 | 35s |
| prod-apac | 2 | 500m | 2Gi | 30s | 30 | 30s |
| prod-latam | 3 | 1000m | 4Gi | 30s | 30 | 35s |

Checklist before you close an action from this section:

- [ ] Confirm that the timeline entry has the UTC time, the actor and the outcome.
- [ ] Confirm that the change request ID is recorded when the action changes the cluster.
- [ ] Confirm that the incident ID is in every command you post to the channel.
- [ ] Confirm that a second engineer has read the command before it runs in production.
- [ ] Confirm that the dashboard link in the ticket points at the right time range.

Known issues and notes:

- Older tickets refer to the rollback steps by their 2025 names; search by symptom instead.
- Dashboards in the rollback panel group lag by up to two minutes after a deploy.
- The staging copy of the rollback settings drifts from production between releases.
- Synthetic checks for rollback run every five minutes and may lag behind a fast rollout.
- A runbook review in October left two rollback steps unverified in the dr environment.

Change history:

| Date | Change | Author |
| --- | --- | --- |
| 2026-11-02 | Revised the rollback notes after review 1 | payments-platform |
| 2026-11-05 | Revised the rollback notes after review 2 | payments-platform |
| 2026-10-08 | Revised the rollback notes after review 3 | payments-platform |
| 2026-10-11 | Revised the rollback notes after review 4 | payments-platform |
| 2026-11-14 | Revised the rollback notes after review 5 | payments-platform |
| 2026-08-17 | Revised the rollback notes after review 6 | payments-platform |
| 2026-11-20 | Revised the rollback notes after review 7 | payments-platform |
| 2026-08-23 | Revised the rollback notes after review 8 | payments-platform |
| 2026-09-26 | Revised the rollback notes after review 9 | payments-platform |
| 2026-08-29 | Revised the rollback notes after review 10 | payments-platform |

## Database connections

Each pod opens a pool of connections to postgres-payments. The pool size is 40 per pod
since INC-1964, when the month-end batch saturated a pool of 20. Pool exhaustion shows up
as rising p95 latency and "connection pool timeout" errors, not as probe failures.

If a rollout adds pods, check the primary's max_connections headroom first: 3 replicas
plus 1 surge pod at 40 connections each must stay below 70% of the limit.

Reference commands:

```bash
opsctl db connections --cluster postgres-payments
kubectl -n payments exec <pod> -- curl -s localhost:8080/metrics | grep pool
```

Settings by environment:

| Environment | replicas | cpu request | memory limit | readiness timeout | pool size | warm-up budget |
| --- | --- | --- | --- | --- | --- | --- |
| dev | 2 | 250m | 4Gi | 30s | 20 | 35s |
| test | 4 | 250m | 2Gi | 30s | 30 | 30s |
| staging | 2 | 500m | 2Gi | 30s | 20 | 40s |
| perf | 4 | 500m | 2Gi | 30s | 20 | 40s |
| dr | 2 | 250m | 3Gi | 30s | 40 | 35s |
| canary | 1 | 1000m | 4Gi | 30s | 40 | 30s |
| prod-eu | 3 | 750m | 4Gi | 30s | 20 | 40s |
| prod-us | 3 | 500m | 3Gi | 30s | 40 | 35s |
| prod-apac | 3 | 1000m | 2Gi | 30s | 20 | 45s |
| prod-latam | 3 | 1000m | 2Gi | 30s | 40 | 35s |

Checklist before you close an action from this section:

- [ ] Confirm that the dashboard link in the ticket points at the right time range.
- [ ] Confirm that the timeline entry has the UTC time, the actor and the outcome.
- [ ] Confirm that the comms lead has the customer-facing wording for any user impact.
- [ ] Confirm that the change request ID is recorded when the action changes the cluster.
- [ ] Confirm that a second engineer has read the command before it runs in production.

Known issues and notes:

- The staging copy of the database connections settings drifts from production between releases.
- Older tickets refer to the database connections steps by their 2025 names; search by symptom instead.
- A runbook review in October left two database connections steps unverified in the dr environment.
- Dashboards in the database connections panel group lag by up to two minutes after a deploy.
- Synthetic checks for database connections run every five minutes and may lag behind a fast rollout.

Change history:

| Date | Change | Author |
| --- | --- | --- |
| 2026-10-02 | Revised the database connections notes after review 1 | payments-platform |
| 2026-11-05 | Revised the database connections notes after review 2 | payments-platform |
| 2026-10-08 | Revised the database connections notes after review 3 | payments-platform |
| 2026-08-11 | Revised the database connections notes after review 4 | payments-platform |
| 2026-09-14 | Revised the database connections notes after review 5 | payments-platform |
| 2026-11-17 | Revised the database connections notes after review 6 | payments-platform |
| 2026-08-20 | Revised the database connections notes after review 7 | payments-platform |
| 2026-11-23 | Revised the database connections notes after review 8 | payments-platform |
| 2026-11-26 | Revised the database connections notes after review 9 | payments-platform |
| 2026-08-29 | Revised the database connections notes after review 10 | payments-platform |

## Escalation and communications

The incident commander owns decisions and the timeline; the comms lead posts customer and
stakeholder updates every 30 minutes for P1 and P2 incidents. Page the payments-platform
secondary after 30 minutes without a mitigation, and the database on-call for any
postgres-payments symptom.

Record decisions, owners and open actions in the incident ticket as they happen, so a
hand-over never depends on reading the whole channel.

Reference commands:

```bash
opsctl page --team payments-platform --level secondary
opsctl incident timeline INC-<id>
```

Settings by environment:

| Environment | replicas | cpu request | memory limit | readiness timeout | pool size | warm-up budget |
| --- | --- | --- | --- | --- | --- | --- |
| dev | 3 | 750m | 2Gi | 30s | 30 | 40s |
| test | 4 | 500m | 2Gi | 30s | 20 | 35s |
| staging | 1 | 1000m | 3Gi | 30s | 30 | 35s |
| perf | 3 | 250m | 3Gi | 30s | 40 | 45s |
| dr | 3 | 750m | 4Gi | 30s | 40 | 45s |
| canary | 1 | 1000m | 3Gi | 30s | 40 | 45s |
| prod-eu | 2 | 500m | 3Gi | 30s | 20 | 40s |
| prod-us | 4 | 750m | 3Gi | 30s | 40 | 30s |
| prod-apac | 1 | 500m | 3Gi | 30s | 20 | 45s |
| prod-latam | 3 | 250m | 2Gi | 30s | 30 | 35s |

Checklist before you close an action from this section:

- [ ] Confirm that the change request ID is recorded when the action changes the cluster.
- [ ] Confirm that the timeline entry has the UTC time, the actor and the outcome.
- [ ] Confirm that the dashboard link in the ticket points at the right time range.
- [ ] Confirm that the incident ID is in every command you post to the channel.
- [ ] Confirm that the comms lead has the customer-facing wording for any user impact.

Known issues and notes:

- Older tickets refer to the escalation and communications steps by their 2025 names; search by symptom instead.
- Dashboards in the escalation and communications panel group lag by up to two minutes after a deploy.
- The staging copy of the escalation and communications settings drifts from production between releases.
- A runbook review in October left two escalation and communications steps unverified in the dr environment.
- The escalation and communications alerts are noisy during the nightly batch; check the batch schedule before paging.

Change history:

| Date | Change | Author |
| --- | --- | --- |
| 2026-10-02 | Revised the escalation and communications notes after review 1 | payments-platform |
| 2026-11-05 | Revised the escalation and communications notes after review 2 | payments-platform |
| 2026-10-08 | Revised the escalation and communications notes after review 3 | payments-platform |
| 2026-10-11 | Revised the escalation and communications notes after review 4 | payments-platform |
| 2026-10-14 | Revised the escalation and communications notes after review 5 | payments-platform |
| 2026-11-17 | Revised the escalation and communications notes after review 6 | payments-platform |
| 2026-11-20 | Revised the escalation and communications notes after review 7 | payments-platform |
| 2026-11-23 | Revised the escalation and communications notes after review 8 | payments-platform |
| 2026-08-26 | Revised the escalation and communications notes after review 9 | payments-platform |
| 2026-09-29 | Revised the escalation and communications notes after review 10 | payments-platform |
