"""Deterministic synthetic data generator for PayKaro (2026-06-01 to 2026-11-30).

Generates services, engineers, commits, deploys, incidents, Markdown postmortems,
and demo PRs with realistic Indian fintech context and baked-in failure patterns.
"""

from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
START_DT = datetime(2026, 6, 1, 9, 0, tzinfo=IST)
END_DT = datetime(2026, 11, 30, 22, 0, tzinfo=IST)

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "data" / "paykaro"
PM_DIR = OUT_DIR / "postmortems"
PR_DIR = OUT_DIR / "demo_prs"


def _sha(rng: random.Random, seed_text: str) -> str:
    return hashlib.sha1(f"{seed_text}:{rng.random()}".encode()).hexdigest()[:12]


def _iso(dt: datetime) -> str:
    return dt.astimezone(IST).isoformat()


def build_services() -> list[dict]:
    return [
        {
            "id": "payments-service",
            "description": "UPI collect/pay, NPCI switch integration",
            "stack": ["Go", "Postgres", "PgBouncer"],
            "key_configs": ["DB_POOL_MAX", "NPCI_TIMEOUT_MS", "RETRY_BACKOFF_MS"],
            "primary_owner": "ravi.k",
        },
        {
            "id": "ledger-service",
            "description": "Double-entry settlement and reconciliation ledger",
            "stack": ["Java Spring", "Postgres"],
            "key_configs": ["BATCH_SIZE", "ISOLATION_LEVEL"],
            "primary_owner": "ananya.s",
        },
        {
            "id": "notification-service",
            "description": "OTP SMS, push alerts, and WhatsApp receipts",
            "stack": ["Node.js", "Kafka"],
            "key_configs": ["KAFKA_CONSUMER_CONCURRENCY", "SMS_PROVIDER"],
            "primary_owner": "farhan.m",
        },
        {
            "id": "auth-service",
            "description": "OTP login, JWT issuance, and device sessions",
            "stack": ["Python FastAPI", "Redis"],
            "key_configs": ["JWT_TTL", "REDIS_MAXCONN", "OTP_RATE_LIMIT"],
            "primary_owner": "priya.r",
        },
        {
            "id": "kyc-service",
            "description": "PAN and Aadhaar verification pipeline",
            "stack": ["Python", "S3", "3rd-party API"],
            "key_configs": ["VENDOR_TIMEOUT", "MAX_UPLOAD_MB"],
            "primary_owner": "vikram.t",
        },
    ]


def build_engineers() -> list[dict]:
    return [
        {"handle": "ravi.k", "name": "Ravi Kulkarni", "role": "Staff SRE", "services": ["payments-service", "ledger-service"]},
        {"handle": "ananya.s", "name": "Ananya Sharma", "role": "Senior Backend Engineer", "services": ["ledger-service"]},
        {"handle": "farhan.m", "name": "Farhan Merchant", "role": "Platform Engineer", "services": ["notification-service"]},
        {"handle": "priya.r", "name": "Priya Ramanathan", "role": "Security & Auth Lead", "services": ["auth-service"]},
        {"handle": "vikram.t", "name": "Vikram Tiwari", "role": "Backend Engineer", "services": ["kyc-service"]},
        {"handle": "sneha.p", "name": "Sneha Patil", "role": "Payments Engineer", "services": ["payments-service"]},
        {"handle": "arjun.n", "name": "Arjun Nair", "role": "Distributed Systems Engineer", "services": ["notification-service", "payments-service"]},
        {"handle": "divya.l", "name": "Divya Krishnan", "role": "Data & Ledger Engineer", "services": ["ledger-service", "kyc-service"]},
        {"handle": "karthik.b", "name": "Karthik Balasubramanian", "role": "SRE", "services": ["auth-service", "payments-service"]},
        {"handle": "meera.j", "name": "Meera Joshi", "role": "KYC & Compliance Engineer", "services": ["kyc-service", "auth-service"]},
    ]


def _hero_incidents_spec() -> list[dict]:
    return [
        {
            "incident_id": "INC-1987",
            "title": "UPI collect failures during Independence Day flash sale due to DB connection exhaustion",
            "severity": "SEV1",
            "service": "payments-service",
            "started_at": "2026-08-15T19:12:00+05:30",
            "duration_min": 31,
            "customer_impact": "38,400 UPI collect and intent requests failed with 503 during Independence Day evening peak",
            "commit_message": "payments: raise DB_POOL_MAX 50->100 ahead of Independence Day sale",
            "commit_author": "sneha.p",
            "files_changed": ["config/payments.yaml", "internal/db/pool.go"],
            "config_keys": ["DB_POOL_MAX"],
            "root_cause_summary": (
                "Raised DB_POOL_MAX from 50 to 100 in config/payments.yaml without raising "
                "PgBouncer max_client_conn (120) or Postgres max_connections across 3 replicas."
            ),
            "resolution": (
                "Rolled back DB_POOL_MAX to 50 first, then raised PgBouncer max_client_conn to 320 "
                "and default_pool_size proportionally before re-applying."
            ),
            "resolved_by": "ravi.k",
            "error_logs": [
                "2026-08-15T19:12:08+05:30 ERROR payments-service pgx: FATAL: sorry, too many clients already (SQLSTATE 53300)",
                "2026-08-15T19:12:14+05:30 WARN  payments-service pgbouncer: client_login_timeout pool=payments_ro active=120",
                "2026-08-15T19:12:19+05:30 ERROR payments-service upi_handler: acquire db conn timeout after 3000ms txn_id=PK7A19C0",
            ],
            "tags": ["db-pool", "pgbouncer", "upi", "sale-peak"],
        },
        {
            "incident_id": "INC-2041",
            "title": "Diwali sale UPI outage after DB_POOL_MAX bumped without PgBouncer tuning",
            "severity": "SEV1",
            "service": "payments-service",
            "started_at": "2026-10-20T19:40:00+05:30",
            "duration_min": 47,
            "customer_impact": "~1.2 lakh failed UPI transactions and Rs 18.4 Cr delayed GMV during Diwali sale",
            "commit_message": "payments: bump DB_POOL_MAX 80->150 for Diwali festive traffic",
            "commit_author": "arjun.n",
            "files_changed": ["config/payments.yaml", "deploy/helm/values-prod.yaml"],
            "config_keys": ["DB_POOL_MAX"],
            "root_cause_summary": (
                "DB_POOL_MAX increased from 80 to 150 without matching PgBouncer max_client_conn "
                "and Postgres superuser slot headroom, exhausting DB connections across 4 pods."
            ),
            "resolution": (
                "Reverted DB_POOL_MAX to 80 and paired future increases with PgBouncer max_client_conn=450 "
                "plus connection budget validation in staging."
            ),
            "resolved_by": "ravi.k",
            "error_logs": [
                "2026-10-20T19:42:11+05:30 ERROR payments-service pgx: FATAL: remaining connection slots are reserved for non-replication superuser connections (SQLSTATE 53300)",
                "2026-10-20T19:42:11+05:30 WARN  payments-service npci_client: collect request timeout after 8000ms txn_id=PK8F2A91",
                "2026-10-20T19:43:05+05:30 ERROR payments-service circuit_breaker: opened for postgres_primary failures=94/100",
            ],
            "tags": ["db-pool", "pgbouncer", "diwali", "upi", "sev1"],
        },
        {
            "incident_id": "INC-2077",
            "title": "Duplicate OTP SMS storm caused by Kafka consumer rebalance loop",
            "severity": "SEV1",
            "service": "notification-service",
            "started_at": "2026-11-04T15:20:00+05:30",
            "duration_min": 39,
            "customer_impact": "40,000 users received 3-5 duplicate OTP SMS messages and push alerts were delayed by 11 min",
            "commit_message": "notif: raise KAFKA_CONSUMER_CONCURRENCY 8->32 for festive OTP burst",
            "commit_author": "farhan.m",
            "files_changed": ["config/notifications.json", "src/consumers/otpConsumer.ts"],
            "config_keys": ["KAFKA_CONSUMER_CONCURRENCY"],
            "root_cause_summary": (
                "Raising KAFKA_CONSUMER_CONCURRENCY from 8 to 32 exceeded the 16 topic partitions, "
                "triggering continuous group rebalances before offset commit and re-delivering SMS batches."
            ),
            "resolution": (
                "Capped KAFKA_CONSUMER_CONCURRENCY at 16 (matching partition count), added idempotency key "
                "deduplication in Redis, and increased session.timeout.ms."
            ),
            "resolved_by": "farhan.m",
            "error_logs": [
                "2026-11-04T15:20:44+05:30 WARN  notification-service kafkajs: group rebalance triggered reason=max_poll_interval_exceeded",
                "2026-11-04T15:21:02+05:30 ERROR notification-service sms_worker: offset commit failed Error: RebalanceInProgress topic=otp-dispatch",
                "2026-11-04T15:21:19+05:30 WARN  notification-service gupshup_client: duplicate msg_id detected phone=XXXXXX4821",
            ],
            "tags": ["kafka", "consumer-lag", "duplicate-sms"],
        },
        {
            "incident_id": "INC-2103",
            "title": "Mass user logout wave after reducing JWT_TTL from 24h to 1h",
            "severity": "SEV1",
            "service": "auth-service",
            "started_at": "2026-11-12T11:05:00+05:30",
            "duration_min": 28,
            "customer_impact": "210,000 active PayKaro app sessions forcefully logged out; OTP retry spike 6x",
            "commit_message": "auth: tighten JWT_TTL from 24h to 1h for compliance audit",
            "commit_author": "priya.r",
            "files_changed": ["config/auth.env", "app/tokens.py"],
            "config_keys": ["JWT_TTL"],
            "root_cause_summary": (
                "JWT_TTL was shortened from 86400s (24h) to 3600s (1h) without deploying silent refresh "
                "token rotation in mobile clients, invalidating sessions mid-checkout."
            ),
            "resolution": "Restored JWT_TTL to 24h and staged 4h expiry behind mobile app v4.8+ feature flag.",
            "resolved_by": "priya.r",
            "error_logs": [
                "2026-11-12T11:05:30+05:30 WARN  auth-service jwt_verify: TokenExpiredError exp=1794461700 client=android-4.6",
                "2026-11-12T11:06:11+05:30 ERROR auth-service otp_gateway: rate limit saturated queue_depth=14820",
            ],
            "tags": ["jwt", "auth", "logout"],
        },
    ]


def _extra_incidents_spec() -> list[dict]:
    return [
        # Pattern: additional DB_POOL_MAX without PgBouncer incident
        {
            "incident_id": "INC-1912",
            "title": "Month-end UPI autopay slowdown after DB_POOL_MAX bump",
            "severity": "SEV2",
            "service": "payments-service",
            "started_at": "2026-06-30T20:15:00+05:30",
            "duration_min": 24,
            "customer_impact": "14,200 UPI autopay mandates delayed by 15 minutes",
            "commit_message": "payments: tune DB_POOL_MAX 40->75 for month-end SIP mandates",
            "commit_author": "sneha.p",
            "files_changed": ["config/payments.yaml"],
            "config_keys": ["DB_POOL_MAX"],
            "root_cause_summary": "DB_POOL_MAX raised without updating PgBouncer pool_size; connection wait queue backed up.",
            "resolution": "Reverted DB_POOL_MAX and synced PgBouncer max_client_conn.",
            "resolved_by": "ravi.k",
            "error_logs": [
                "2026-06-30T20:16:03+05:30 ERROR payments-service pgx: FATAL: too many clients already for role 'paykaro_app'",
            ],
            "tags": ["db-pool", "pgbouncer", "autopay"],
        },
        # Pattern: Friday evening deploy rollback in payments-service
        {
            "incident_id": "INC-1934",
            "title": "Friday evening NPCI timeout tweak caused collect callback drops",
            "severity": "SEV2",
            "service": "payments-service",
            "started_at": "2026-07-10T18:45:00+05:30",
            "duration_min": 22,
            "customer_impact": "9,500 UPI collect callbacks marked pending until manual reconciliation",
            "commit_message": "payments: lower NPCI_TIMEOUT_MS 8000->3500 to fail fast",
            "commit_author": "arjun.n",
            "files_changed": ["config/payments.yaml", "internal/npci/client.go"],
            "config_keys": ["NPCI_TIMEOUT_MS"],
            "root_cause_summary": "Friday evening deploy lowered NPCI_TIMEOUT_MS below P95 NPCI bank switch latency during salary-week traffic.",
            "resolution": "Rolled back Friday release and restored NPCI_TIMEOUT_MS=8000.",
            "resolved_by": "ravi.k",
            "error_logs": [
                "2026-07-10T18:46:12+05:30 WARN  payments-service npci_client: context deadline exceeded after 3500ms bank=HDFC",
            ],
            "tags": ["friday-deploy", "npci", "timeout"],
        },
        # Pattern: kyc VENDOR_TIMEOUT reduction
        {
            "incident_id": "INC-1948",
            "title": "Aadhaar eKYC failures spiked after VENDOR_TIMEOUT reduced to 1500ms",
            "severity": "SEV2",
            "service": "kyc-service",
            "started_at": "2026-07-17T14:10:00+05:30",
            "duration_min": 34,
            "customer_impact": "62% of merchant onboarding KYC checks failed with gateway timeout",
            "commit_message": "kyc: cut VENDOR_TIMEOUT 5000->1500 for snappier onboarding UI",
            "commit_author": "vikram.t",
            "files_changed": ["config/kyc.yaml", "kyc/vendor_client.py"],
            "config_keys": ["VENDOR_TIMEOUT"],
            "root_cause_summary": "UIDAI/NSDL partner APIs average 2.1s p95 latency; reducing VENDOR_TIMEOUT to 1500ms aborted valid responses.",
            "resolution": "Restored VENDOR_TIMEOUT=5000 and added async status polling.",
            "resolved_by": "vikram.t",
            "error_logs": [
                "2026-07-17T14:11:05+05:30 ERROR kyc-service vendor_client: ReadTimeoutError nsdl-pan-api exceeded 1500ms",
            ],
            "tags": ["kyc", "timeout", "vendor"],
        },
        {
            "incident_id": "INC-1959",
            "title": "Ledger batch deadlock under SERIALIZABLE isolation during settlement",
            "severity": "SEV2",
            "service": "ledger-service",
            "started_at": "2026-07-24T21:00:00+05:30",
            "duration_min": 41,
            "customer_impact": "Merchant T+1 payout batch delayed by 45 minutes",
            "commit_message": "ledger: switch ISOLATION_LEVEL to SERIALIZABLE and raise BATCH_SIZE to 5000",
            "commit_author": "ananya.s",
            "files_changed": ["src/main/resources/application.yml", "src/main/java/com/paykaro/ledger/BatchSettler.java"],
            "config_keys": ["ISOLATION_LEVEL", "BATCH_SIZE"],
            "root_cause_summary": "Large BATCH_SIZE=5000 combined with SERIALIZABLE isolation caused lock escalation and Postgres serialization failures.",
            "resolution": "Reverted ISOLATION_LEVEL to REPEATABLE_READ and reduced BATCH_SIZE to 500.",
            "resolved_by": "ananya.s",
            "error_logs": [
                "2026-07-24T21:02:19+05:30 ERROR ledger-service hikari: ERROR: could not serialize access due to read/write dependencies among transactions",
            ],
            "tags": ["ledger", "deadlock", "isolation"],
        },
        {
            "incident_id": "INC-1965",
            "title": "Redis OOM evicted active OTP sessions after REDIS_MAXCONN raised without memory cap",
            "severity": "SEV2",
            "service": "auth-service",
            "started_at": "2026-08-01T16:30:00+05:30",
            "duration_min": 25,
            "customer_impact": "18,000 login OTP verifications failed with session not found",
            "commit_message": "auth: raise REDIS_MAXCONN 100->400 for marketing campaign",
            "commit_author": "karthik.b",
            "files_changed": ["config/auth.env", "app/redis_pool.py"],
            "config_keys": ["REDIS_MAXCONN"],
            "root_cause_summary": "Connection buffers consumed Redis RAM and triggered allkeys-lru eviction of live OTP tokens.",
            "resolution": "Scaled Redis instance class and set REDIS_MAXCONN=200.",
            "resolved_by": "priya.r",
            "error_logs": [
                "2026-08-01T16:31:40+05:30 ERROR auth-service redis: OOM command not allowed when used memory > 'maxmemory'",
            ],
            "tags": ["redis", "oom", "otp"],
        },
        {
            "incident_id": "INC-1973",
            "title": "SMS provider failover bug dropped transaction alerts for 19 minutes",
            "severity": "SEV3",
            "service": "notification-service",
            "started_at": "2026-08-08T13:15:00+05:30",
            "duration_min": 19,
            "customer_impact": "Delayed debit SMS confirmations for RuPay/UPI alerts",
            "commit_message": "notif: switch primary SMS_PROVIDER from gupshup to kaleyra_v2",
            "commit_author": "farhan.m",
            "files_changed": ["config/notifications.json", "src/providers/smsRouter.ts"],
            "config_keys": ["SMS_PROVIDER"],
            "root_cause_summary": "kaleyra_v2 DLT template ID header mapping omitted PE_ID in production env.",
            "resolution": "Switched SMS_PROVIDER back to gupshup and added DLT header contract test.",
            "resolved_by": "farhan.m",
            "error_logs": [
                "2026-08-08T13:16:02+05:30 ERROR notification-service kaleyra_v2: 400 DLT_TEMPLATE_MISMATCH",
            ],
            "tags": ["sms", "dlt", "provider"],
        },
        {
            "incident_id": "INC-1994",
            "title": "S3 upload throttling after MAX_UPLOAD_MB raised to 50MB for video KYC",
            "severity": "SEV3",
            "service": "kyc-service",
            "started_at": "2026-08-22T17:05:00+05:30",
            "duration_min": 29,
            "customer_impact": "KYC document uploads returned 503 SlowDown for 2,400 merchants",
            "commit_message": "kyc: bump MAX_UPLOAD_MB 10->50 without multipart presigned URLs",
            "commit_author": "meera.j",
            "files_changed": ["config/kyc.yaml", "kyc/s3_uploader.py"],
            "config_keys": ["MAX_UPLOAD_MB"],
            "root_cause_summary": "Streaming 50MB buffers synchronously through FastAPI workers saturated outbound S3 sockets and worker memory.",
            "resolution": "Reverted MAX_UPLOAD_MB to 10MB until direct S3 presigned multipart upload was enabled.",
            "resolved_by": "vikram.t",
            "error_logs": [
                "2026-08-22T17:06:18+05:30 ERROR kyc-service boto3: ClientError SlowDown: Please reduce your request rate",
            ],
            "tags": ["s3", "upload", "memory"],
        },
        {
            "incident_id": "INC-2002",
            "title": "Friday evening retry backoff change triggered thundering herd against NPCI",
            "severity": "SEV2",
            "service": "payments-service",
            "started_at": "2026-08-28T19:05:00+05:30",
            "duration_min": 27,
            "customer_impact": "NPCI rate-limited PayKaro VPA checks for 27 minutes",
            "commit_message": "payments: cut RETRY_BACKOFF_MS 500->50 for faster UPI retries",
            "commit_author": "sneha.p",
            "files_changed": ["config/payments.yaml", "internal/npci/retry.go"],
            "config_keys": ["RETRY_BACKOFF_MS"],
            "root_cause_summary": "50ms retry backoff without jitter amplified transient bank timeouts into a 12x request burst.",
            "resolution": "Rolled back Friday deploy and restored exponential backoff starting at 500ms with full jitter.",
            "resolved_by": "ravi.k",
            "error_logs": [
                "2026-08-28T19:06:44+05:30 ERROR payments-service npci_client: HTTP 429 Too Many Requests code=ZM9",
            ],
            "tags": ["friday-deploy", "retry", "npci"],
        },
        {
            "incident_id": "INC-2009",
            "title": "OTP rate limit tightening blocked legitimate SIM-binding logins",
            "severity": "SEV2",
            "service": "auth-service",
            "started_at": "2026-09-03T10:30:00+05:30",
            "duration_min": 21,
            "customer_impact": "4,800 new app installs blocked from OTP verification",
            "commit_message": "auth: tighten OTP_RATE_LIMIT from 5/min to 1/min per IP",
            "commit_author": "karthik.b",
            "files_changed": ["config/auth.env", "app/rate_limiter.py"],
            "config_keys": ["OTP_RATE_LIMIT"],
            "root_cause_summary": "Carrier NAT gateways (Jio/Airtel CGNAT) share public IPs across thousands of users; IP-based 1/min limit caused false blocks.",
            "resolution": "Switched rate limit key to device_fingerprint + phone_hash and restored 5/min.",
            "resolved_by": "priya.r",
            "error_logs": [
                "2026-09-03T10:31:15+05:30 WARN  auth-service ratelimit: blocked ip=49.36.x.x reason=OTP_RATE_LIMIT",
            ],
            "tags": ["otp", "ratelimit", "cgnat"],
        },
        {
            "incident_id": "INC-2015",
            "title": "Ledger Liquibase migration locked settlement_entries table during daytime",
            "severity": "SEV2",
            "service": "ledger-service",
            "started_at": "2026-09-09T14:20:00+05:30",
            "duration_min": 18,
            "customer_impact": "Real-time merchant balance updates paused for 18 minutes",
            "commit_message": "ledger: add composite index on settlement_entries without CONCURRENTLY",
            "commit_author": "divya.l",
            "files_changed": ["migrations/V042__settlement_idx.sql"],
            "config_keys": ["BATCH_SIZE"],
            "root_cause_summary": "CREATE INDEX without CONCURRENTLY acquired ShareLock on 90M-row settlement_entries table.",
            "resolution": "Terminated blocking DDL and recreated index using CREATE INDEX CONCURRENTLY.",
            "resolved_by": "ananya.s",
            "error_logs": [
                "2026-09-09T14:20:55+05:30 ERROR ledger-service postgres: canceling statement due to lock timeout on settlement_entries",
            ],
            "tags": ["migration", "postgres", "lock"],
        },
        {
            "incident_id": "INC-2021",
            "title": "Kafka consumer concurrency bump caused WhatsApp receipt duplication",
            "severity": "SEV2",
            "service": "notification-service",
            "started_at": "2026-09-14T16:10:00+05:30",
            "duration_min": 26,
            "customer_impact": "11,500 users received duplicate payment receipt WhatsApp messages",
            "commit_message": "notif: increase KAFKA_CONSUMER_CONCURRENCY 8->24 for receipt backlog",
            "commit_author": "arjun.n",
            "files_changed": ["config/notifications.json"],
            "config_keys": ["KAFKA_CONSUMER_CONCURRENCY"],
            "root_cause_summary": "Concurrency 24 exceeded 16 partitions and triggered consumer group churn + duplicate delivery.",
            "resolution": "Reverted KAFKA_CONSUMER_CONCURRENCY to 8.",
            "resolved_by": "farhan.m",
            "error_logs": [
                "2026-09-14T16:11:22+05:30 WARN  notification-service kafkajs: rebalancing consumer group=receipt-workers",
            ],
            "tags": ["kafka", "duplicate-sms", "rebalance"],
        },
        {
            "incident_id": "INC-2028",
            "title": "Internal mTLS certificate expiry broke payments->ledger webhook verification",
            "severity": "SEV1",
            "service": "payments-service",
            "started_at": "2026-09-21T06:02:00+05:30",
            "duration_min": 35,
            "customer_impact": "Settlement postings queued in DLQ for 35 minutes",
            "commit_message": "payments: update internal mTLS trust bundle rotation script",
            "commit_author": "ravi.k",
            "files_changed": ["deploy/certs/rotate.sh", "internal/ledger/client.go"],
            "config_keys": ["NPCI_TIMEOUT_MS"],
            "root_cause_summary": "Cert rotation cron failed silently on payments-service ingress pod after namespace rename.",
            "resolution": "Rotated cert via cert-manager and replayed DLQ events.",
            "resolved_by": "ravi.k",
            "error_logs": [
                "2026-09-21T06:02:19+05:30 ERROR payments-service tls: x509: certificate has expired or is not yet valid",
            ],
            "tags": ["tls", "cert", "dlq"],
        },
        {
            "incident_id": "INC-2033",
            "title": "KYC PAN verification backlog after VENDOR_TIMEOUT reduced to 2000ms",
            "severity": "SEV2",
            "service": "kyc-service",
            "started_at": "2026-09-26T12:40:00+05:30",
            "duration_min": 23,
            "customer_impact": "38% of PAN verification checks timed out during Saturday onboarding rush",
            "commit_message": "kyc: set VENDOR_TIMEOUT=2000 for synchronous PAN checks",
            "commit_author": "vikram.t",
            "files_changed": ["config/kyc.yaml"],
            "config_keys": ["VENDOR_TIMEOUT"],
            "root_cause_summary": "Aggressive VENDOR_TIMEOUT=2000 dropped slow NSDL responses and filled retry queue.",
            "resolution": "Restored VENDOR_TIMEOUT=5000.",
            "resolved_by": "vikram.t",
            "error_logs": [
                "2026-09-26T12:41:09+05:30 ERROR kyc-service pan_adapter: ReadTimeout after 2000ms",
            ],
            "tags": ["kyc", "timeout"],
        },
        {
            "incident_id": "INC-2049",
            "title": "Friday evening payments deploy caused Redis idempotency cache stampede",
            "severity": "SEV2",
            "service": "payments-service",
            "started_at": "2026-10-23T18:50:00+05:30",
            "duration_min": 20,
            "customer_impact": "Duplicate VPA validation calls slowed checkout latency by 3.4x",
            "commit_message": "payments: shorten idempotency key prefix on Friday hotfix",
            "commit_author": "sneha.p",
            "files_changed": ["internal/idempotency/store.go"],
            "config_keys": ["RETRY_BACKOFF_MS"],
            "root_cause_summary": "Friday 18:50 deploy invalidated existing VPA cache keys simultaneously under peak load.",
            "resolution": "Rolled back deploy within 20 minutes.",
            "resolved_by": "ravi.k",
            "error_logs": [
                "2026-10-23T18:51:33+05:30 WARN  payments-service vpa_cache: cache miss ratio=0.98",
            ],
            "tags": ["friday-deploy", "cache"],
        },
        {
            "incident_id": "INC-2055",
            "title": "Ledger Hikari connection leak on failed batch rollback",
            "severity": "SEV3",
            "service": "ledger-service",
            "started_at": "2026-10-28T15:10:00+05:30",
            "duration_min": 16,
            "customer_impact": "Delayed ledger entries for 16 minutes on refund settlements",
            "commit_message": "ledger: increase BATCH_SIZE 500->2000 for refund settlement",
            "commit_author": "ananya.s",
            "files_changed": ["src/main/java/com/paykaro/ledger/RefundProcessor.java"],
            "config_keys": ["BATCH_SIZE"],
            "root_cause_summary": "Oversized batch exceeded statement_timeout and leaked connection in catch block.",
            "resolution": "Restored BATCH_SIZE=500 and closed connection in finally block.",
            "resolved_by": "ananya.s",
            "error_logs": [
                "2026-10-28T15:11:12+05:30 ERROR ledger-service HikariPool-1: Connection is not available, request timed out after 30000ms",
            ],
            "tags": ["ledger", "hikari", "batch"],
        },
        {
            "incident_id": "INC-2062",
            "title": "Auth service JWKS cache miss storm after Redis failover",
            "severity": "SEV2",
            "service": "auth-service",
            "started_at": "2026-10-30T11:45:00+05:30",
            "duration_min": 15,
            "customer_impact": "API gateway returned sporadic 401s for 15 minutes",
            "commit_message": "auth: lower REDIS_MAXCONN 200->40 during pool refactor",
            "commit_author": "priya.r",
            "files_changed": ["config/auth.env"],
            "config_keys": ["REDIS_MAXCONN"],
            "root_cause_summary": "Too few Redis connections starved concurrent JWT verification workers.",
            "resolution": "Raised REDIS_MAXCONN back to 200 and added local in-process JWKS cache.",
            "resolved_by": "priya.r",
            "error_logs": [
                "2026-10-30T11:46:02+05:30 ERROR auth-service redis_pool: PoolError: No connections available",
            ],
            "tags": ["auth", "redis", "jwks"],
        },
        {
            "incident_id": "INC-2084",
            "title": "Friday evening payments deploy dropped UPI intent deep links on iOS",
            "severity": "SEV2",
            "service": "payments-service",
            "started_at": "2026-11-06T19:10:00+05:30",
            "duration_min": 25,
            "customer_impact": "iOS UPI intent checkouts failed with malformed pa= parameter",
            "commit_message": "payments: encode VPA query params in intent URL builder",
            "commit_author": "arjun.n",
            "files_changed": ["internal/upi/intent.go"],
            "config_keys": ["NPCI_TIMEOUT_MS"],
            "root_cause_summary": "Double URL-encoding of '@' in merchant VPA broke iOS PSP intent parsing on Friday evening push.",
            "resolution": "Rolled back Friday deploy and added PSP deep-link snapshot test.",
            "resolved_by": "ravi.k",
            "error_logs": [
                "2026-11-06T19:11:40+05:30 WARN  payments-service intent_builder: invalid_vpa_format client=ios",
            ],
            "tags": ["friday-deploy", "upi", "ios"],
        },
        {
            "incident_id": "INC-2091",
            "title": "Kafka lag spike on promotional push notifications",
            "severity": "SEV3",
            "service": "notification-service",
            "started_at": "2026-11-09T17:00:00+05:30",
            "duration_min": 33,
            "customer_impact": "Cashback push notifications delayed 33 minutes",
            "commit_message": "notif: change SMS_PROVIDER retry policy and batch flush",
            "commit_author": "farhan.m",
            "files_changed": ["src/consumers/pushConsumer.ts"],
            "config_keys": ["SMS_PROVIDER"],
            "root_cause_summary": "Synchronous Firebase HTTP calls blocked Kafka consumer event loop.",
            "resolution": "Switched to async batched FCM dispatch.",
            "resolved_by": "farhan.m",
            "error_logs": [
                "2026-11-09T17:02:10+05:30 WARN  notification-service fcm_worker: consumer lag=92400 partition=3",
            ],
            "tags": ["kafka", "push", "lag"],
        },
        {
            "incident_id": "INC-2118",
            "title": "Ledger rounding drift in GST fee split on micro-transactions",
            "severity": "SEV2",
            "service": "ledger-service",
            "started_at": "2026-11-18T16:40:00+05:30",
            "duration_min": 30,
            "customer_impact": "1,900 sub-Rs-10 merchant payouts held by imbalance check",
            "commit_message": "ledger: switch fee calculation to HALF_EVEN rounding",
            "commit_author": "divya.l",
            "files_changed": ["src/main/java/com/paykaro/ledger/FeeCalculator.java"],
            "config_keys": ["ISOLATION_LEVEL"],
            "root_cause_summary": "HALF_EVEN caused 1-paise discrepancy between gross debit and fee+net credit.",
            "resolution": "Restored HALF_UP rounding on paise integer arithmetic.",
            "resolved_by": "ananya.s",
            "error_logs": [
                "2026-11-18T16:41:08+05:30 ERROR ledger-service invariant_check: DebitCreditImbalanceException diff=1_paise",
            ],
            "tags": ["ledger", "rounding", "gst"],
        },
        {
            "incident_id": "INC-2124",
            "title": "Friday evening payments config hotfix dropped NPCI callback headers",
            "severity": "SEV2",
            "service": "payments-service",
            "started_at": "2026-11-20T18:25:00+05:30",
            "duration_min": 18,
            "customer_impact": "4,100 UPI merchant webhooks delayed until rollback",
            "commit_message": "payments: refactor webhook signature header middleware",
            "commit_author": "karthik.b",
            "files_changed": ["internal/webhook/signer.go"],
            "config_keys": ["RETRY_BACKOFF_MS"],
            "root_cause_summary": "Friday evening deploy stripped X-PayKaro-Signature header case-sensitively.",
            "resolution": "Rolled back Friday deploy immediately.",
            "resolved_by": "ravi.k",
            "error_logs": [
                "2026-11-20T18:26:12+05:30 ERROR payments-service webhook: merchant returned 401 missing X-PayKaro-Signature",
            ],
            "tags": ["friday-deploy", "webhook"],
        },
        {
            "incident_id": "INC-2131",
            "title": "Auth JWT signing key rotation race during rolling pod restart",
            "severity": "SEV2",
            "service": "auth-service",
            "started_at": "2026-11-24T10:15:00+05:30",
            "duration_min": 14,
            "customer_impact": "2% of token refreshes failed during 14-minute rollout",
            "commit_message": "auth: rotate RS256 signing key kid=2026-11",
            "commit_author": "priya.r",
            "files_changed": ["config/auth.env", "app/jwks.py"],
            "config_keys": ["JWT_TTL"],
            "root_cause_summary": "New key began signing before old pods refreshed JWKS cache.",
            "resolution": "Pre-published new public key in JWKS 15 minutes before activating signing.",
            "resolved_by": "priya.r",
            "error_logs": [
                "2026-11-24T10:15:40+05:30 ERROR auth-service jwt: UnknownKidError kid=2026-11",
            ],
            "tags": ["jwt", "jwks", "rotation"],
        },
    ]


def _render_postmortem(inc: dict) -> str:
    start_dt = datetime.fromisoformat(inc["started_at"])
    detect_dt = start_dt + timedelta(minutes=2)
    mitigate_dt = start_dt + timedelta(minutes=max(5, inc["duration_min"] // 2))
    resolve_dt = start_dt + timedelta(minutes=inc["duration_min"])
    logs_block = "\n".join(inc["error_logs"])
    return (
        f"# {inc['incident_id']}: {inc['title']}\n\n"
        f"- **Severity:** {inc['severity']}\n"
        f"- **Service:** `{inc['service']}`\n"
        f"- **Started:** {_iso(start_dt)}\n"
        f"- **Duration:** {inc['duration_min']} minutes\n"
        f"- **Root Cause Commit:** `{inc['root_cause_commit_sha']}`\n"
        f"- **Config Keys Touched:** {', '.join(f'`{k}`' for k in inc['config_keys'])}\n"
        f"- **Resolved By:** `@{inc['resolved_by']}`\n\n"
        f"## Summary\n{inc['root_cause_summary']}\n\n"
        f"## Impact\n{inc['customer_impact']}\n\n"
        f"## Timeline (IST)\n"
        f"- `{_iso(start_dt)}` — Change deployed (`{inc['root_cause_commit_sha']}`).\n"
        f"- `{_iso(detect_dt)}` — PagerDuty / Prometheus alert triggered on `{inc['service']}`.\n"
        f"- `{_iso(mitigate_dt)}` — `@{inc['resolved_by']}` initiated rollback / mitigation.\n"
        f"- `{_iso(resolve_dt)}` — Service metrics returned to baseline.\n\n"
        f"## Error Logs\n```text\n{logs_block}\n```\n\n"
        f"## Root Cause\n{inc['root_cause_summary']}\n\n"
        f"## Resolution\n{inc['resolution']}\n\n"
        f"## Action Items\n"
        f"- Add pre-merge DéjàDeploy check for `{', '.join(inc['config_keys'])}` changes on `{inc['service']}`.\n"
        f"- Require review from `@{inc['resolved_by']}` on high-risk config changes.\n\n"
        f"## Lessons Learned\n"
        f"Never ship `{', '.join(inc['config_keys'])}` changes in `{inc['service']}` without checking coupled downstream limits and deploy-window risk.\n"
    )


def build_demo_prs() -> list[dict]:
    return [
        {
            "pr_number": 412,
            "title": "payments: increase DB_POOL_MAX to 200 for Big Billion Days",
            "author": "sneha.p",
            "service": "payments-service",
            "base_branch": "main",
            "head_branch": "perf/bbd-db-pool-200",
            "created_at": "2026-11-27T18:30:00+05:30",  # Friday 18:30 IST
            "unified_diff": (
                "diff --git a/config/payments.yaml b/config/payments.yaml\n"
                "index 8f31c02..c914d11 100644\n"
                "--- a/config/payments.yaml\n"
                "+++ b/config/payments.yaml\n"
                "@@ -12,7 +12,7 @@ service:\n"
                "   port: 8080\n"
                " database:\n"
                "-  DB_POOL_MAX: 120\n"
                "+  DB_POOL_MAX: 200\n"
                "   DB_POOL_MIN: 20\n"
                "   NPCI_TIMEOUT_MS: 8000\n"
                "   RETRY_BACKOFF_MS: 500\n"
                "diff --git a/internal/db/pool.go b/internal/db/pool.go\n"
                "index 41a90be..9b2210f 100644\n"
                "--- a/internal/db/pool.go\n"
                "+++ b/internal/db/pool.go\n"
                "@@ -24,6 +24,7 @@ func NewPool(cfg Config) (*pgxpool.Pool, error) {\n"
                " \tpoolCfg.MaxConns = int32(cfg.DBPoolMax)\n"
                " \tpoolCfg.MinConns = int32(cfg.DBPoolMin)\n"
                "+\t// Bumped for Big Billion Days UPI rush\n"
                " \treturn pgxpool.NewWithConfig(context.Background(), poolCfg)\n"
                " }\n"
            ),
        },
        {
            "pr_number": 413,
            "title": "notif: bump KAFKA_CONSUMER_CONCURRENCY to 32 for festive alerts",
            "author": "arjun.n",
            "service": "notification-service",
            "base_branch": "main",
            "head_branch": "perf/kafka-concurrency-32",
            "created_at": "2026-11-26T14:15:00+05:30",
            "unified_diff": (
                "diff --git a/config/notifications.json b/config/notifications.json\n"
                "index 22b19a0..77c812e 100644\n"
                "--- a/config/notifications.json\n"
                "+++ b/config/notifications.json\n"
                "@@ -3,7 +3,7 @@\n"
                "   \"topic\": \"otp-dispatch\",\n"
                "-  \"KAFKA_CONSUMER_CONCURRENCY\": 8,\n"
                "+  \"KAFKA_CONSUMER_CONCURRENCY\": 32,\n"
                "   \"SMS_PROVIDER\": \"gupshup\"\n"
                " }\n"
                "diff --git a/src/consumers/otpConsumer.ts b/src/consumers/otpConsumer.ts\n"
                "index 918c012..d4029ab 100644\n"
                "--- a/src/consumers/otpConsumer.ts\n"
                "+++ b/src/consumers/otpConsumer.ts\n"
                "@@ -18,5 +18,5 @@ export async function startOtpConsumer(cfg: NotifConfig) {\n"
                "   await consumer.run({\n"
                "-    partitionsConsumedConcurrently: 8,\n"
                "+    partitionsConsumedConcurrently: cfg.KAFKA_CONSUMER_CONCURRENCY,\n"
                "     eachMessage: handleOtpMessage,\n"
                "   });\n"
                " }\n"
            ),
        },
        {
            "pr_number": 414,
            "title": "docs: clarify local runbook instructions and structured log field",
            "author": "divya.l",
            "service": "ledger-service",
            "base_branch": "main",
            "head_branch": "docs/runbook-logging-cleanup",
            "created_at": "2026-11-25T11:20:00+05:30",
            "unified_diff": (
                "diff --git a/README.md b/README.md\n"
                "index 1120a44..8821b09 100644\n"
                "--- a/README.md\n"
                "+++ b/README.md\n"
                "@@ -14,3 +14,6 @@\n"
                " ## Local Development\n"
                " Run `./gradlew bootRun` with Java 21.\n"
                "+\n"
                "+### Troubleshooting\n"
                "+Check `/actuator/health` before running settlement tests.\n"
                "diff --git a/src/main/java/com/paykaro/ledger/HealthLogger.java b/src/main/java/com/paykaro/ledger/HealthLogger.java\n"
                "index 701ab12..9102bc3 100644\n"
                "--- a/src/main/java/com/paykaro/ledger/HealthLogger.java\n"
                "+++ b/src/main/java/com/paykaro/ledger/HealthLogger.java\n"
                "@@ -8,5 +8,5 @@ public class HealthLogger {\n"
                "     public void logStartup() {\n"
                "-        log.info(\"Ledger service started\");\n"
                "+        log.info(\"Ledger service started version=2.4.1\");\n"
                "     }\n"
                " }\n"
            ),
        },
        {
            "pr_number": 415,
            "title": "kyc: raise MAX_UPLOAD_MB from 10 to 20 with presigned S3 multipart enabled",
            "author": "meera.j",
            "service": "kyc-service",
            "base_branch": "main",
            "head_branch": "feat/kyc-presigned-upload-20mb",
            "created_at": "2026-11-26T16:10:00+05:30",
            "unified_diff": (
                "diff --git a/config/kyc.yaml b/config/kyc.yaml\n"
                "index 33c18b2..a192c44 100644\n"
                "--- a/config/kyc.yaml\n"
                "+++ b/config/kyc.yaml\n"
                "@@ -4,6 +4,7 @@ upload:\n"
                "-  MAX_UPLOAD_MB: 10\n"
                "+  MAX_UPLOAD_MB: 20\n"
                "+  USE_PRESIGNED_S3_MULTIPART: true\n"
                "   VENDOR_TIMEOUT: 5000\n"
                "diff --git a/kyc/s3_uploader.py b/kyc/s3_uploader.py\n"
                "index 9b02c11..e201f77 100644\n"
                "--- a/kyc/s3_uploader.py\n"
                "+++ b/kyc/s3_uploader.py\n"
                "@@ -10,4 +10,6 @@ def create_upload_target(merchant_id: str, size_mb: int) -> dict:\n"
                "     if size_mb > settings.MAX_UPLOAD_MB:\n"
                "         raise ValueError(\"File too large\")\n"
                "+    if settings.USE_PRESIGNED_S3_MULTIPART:\n"
                "+        return generate_presigned_multipart_url(merchant_id)\n"
                "     return buffer_and_upload(merchant_id)\n"
            ),
        },
    ]


def generate() -> dict:
    rng = random.Random(42)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PM_DIR.mkdir(parents=True, exist_ok=True)
    PR_DIR.mkdir(parents=True, exist_ok=True)

    services = build_services()
    engineers = build_engineers()
    svc_map = {s["id"]: s for s in services}

    all_inc_specs = _hero_incidents_spec() + _extra_incidents_spec()
    assert len(all_inc_specs) == 25, f"Expected 25 incidents, got {len(all_inc_specs)}"

    commits: list[dict] = []
    deploys: list[dict] = []
    incidents: list[dict] = []

    # 1. Create commits, deploys, and incidents for all 25 incidents
    for idx, spec in enumerate(all_inc_specs, start=1):
        inc_dt = datetime.fromisoformat(spec["started_at"])
        commit_dt = inc_dt - timedelta(minutes=rng.randint(25, 90))
        deploy_dt = inc_dt - timedelta(minutes=rng.randint(4, 15))
        sha = _sha(rng, f"inc-{spec['incident_id']}")

        commits.append(
            {
                "sha": sha,
                "service": spec["service"],
                "author": spec["commit_author"],
                "timestamp": _iso(commit_dt),
                "message": spec["commit_message"],
                "files_changed": spec["files_changed"],
                "config_keys_changed": spec["config_keys"],
                "diff_summary": spec["root_cause_summary"],
            }
        )

        outcome = "rolled_back" if "rollback" in spec["resolution"].lower() or "rolled back" in spec["resolution"].lower() or "reverted" in spec["resolution"].lower() else "degraded"
        deploys.append(
            {
                "deploy_id": f"DEP-{1000 + idx}",
                "service": spec["service"],
                "commit_sha": sha,
                "timestamp": _iso(deploy_dt),
                "day_of_week": deploy_dt.strftime("%A"),
                "hour": deploy_dt.hour,
                "deployer": spec["commit_author"],
                "outcome": outcome,
                "linked_incident_id": spec["incident_id"],
            }
        )

        inc_record = {
            "incident_id": spec["incident_id"],
            "title": spec["title"],
            "severity": spec["severity"],
            "service": spec["service"],
            "started_at": spec["started_at"],
            "duration_min": spec["duration_min"],
            "customer_impact": spec["customer_impact"],
            "root_cause_commit_sha": sha,
            "root_cause_summary": spec["root_cause_summary"],
            "config_keys": spec["config_keys"],
            "resolution": spec["resolution"],
            "resolved_by": spec["resolved_by"],
            "error_logs": spec["error_logs"],
            "tags": spec["tags"],
        }
        incidents.append(inc_record)

        pm_path = PM_DIR / f"{spec['incident_id']}.md"
        pm_path.write_text(_render_postmortem(inc_record), encoding="utf-8")

    # 2. Generate routine commits up to 300 total
    routine_templates = [
        ("Add Prometheus histogram labels for {svc} latency", ["metrics/prom.go"], []),
        ("Refactor unit test fixtures for {svc} CI", ["tests/test_smoke.py"], []),
        ("Update structured JSON error logging format", ["app/logging.py"], []),
        ("Bump dependency patch versions and lockfile", ["package-lock.json"], []),
        ("Optimize SQL query index hint on read replica", ["internal/repo/queries.sql"], []),
        ("Add healthcheck readiness probe timeout", ["deploy/helm/values.yaml"], []),
        ("Improve circuit-breaker observability tags", ["internal/resilience/cb.go"], []),
    ]
    total_days = (END_DT - START_DT).days
    for i in range(len(commits), 300):
        svc = rng.choice(services)
        svc_id = svc["id"]
        eligible_engs = [e["handle"] for e in engineers if svc_id in e["services"]] or [svc["primary_owner"]]
        author = rng.choice(eligible_engs)
        dt = START_DT + timedelta(
            days=rng.randint(0, total_days),
            hours=rng.randint(0, 9),
            minutes=rng.randint(0, 59),
        )
        msg_tpl, files, cfg_keys = rng.choice(routine_templates)
        sha = _sha(rng, f"routine-{i}")
        commits.append(
            {
                "sha": sha,
                "service": svc_id,
                "author": author,
                "timestamp": _iso(dt),
                "message": f"{svc_id.split('-')[0]}: {msg_tpl.format(svc=svc_id)}",
                "files_changed": files,
                "config_keys_changed": cfg_keys,
                "diff_summary": f"Routine maintenance commit in {svc_id}: {msg_tpl.format(svc=svc_id)}.",
            }
        )

    # 3. Ensure explicit Friday-evening payments-service deploys (~75% rolled back; 3 of last 4 rolled back)
    # Earlier Friday deploys (Jun-Oct) + last 4 Friday evenings in Nov
    friday_dates = [
        (datetime(2026, 6, 19, 18, 20, tzinfo=IST), "rolled_back"),
        (datetime(2026, 7, 3, 19, 10, tzinfo=IST), "rolled_back"),
        (datetime(2026, 7, 31, 18, 5, tzinfo=IST), "success"),
        (datetime(2026, 9, 18, 18, 40, tzinfo=IST), "rolled_back"),
        # Last 4 Friday evenings on payments-service -> 3 rolled_back, 1 success
        (datetime(2026, 10, 30, 18, 15, tzinfo=IST), "rolled_back"),
        (datetime(2026, 11, 6, 19, 5, tzinfo=IST), "rolled_back"),
        (datetime(2026, 11, 13, 18, 30, tzinfo=IST), "success"),
        (datetime(2026, 11, 20, 18, 20, tzinfo=IST), "rolled_back"),
    ]
    pay_commits = [c for c in commits if c["service"] == "payments-service" and not c["config_keys_changed"]]
    for idx, (fdt, fout) in enumerate(friday_dates):
        commit = pay_commits[idx % len(pay_commits)]
        deploys.append(
            {
                "deploy_id": f"DEP-{1100 + idx}",
                "service": "payments-service",
                "commit_sha": commit["sha"],
                "timestamp": _iso(fdt),
                "day_of_week": "Friday",
                "hour": fdt.hour,
                "deployer": commit["author"],
                "outcome": fout,
                "linked_incident_id": None,
            }
        )

    # 4. Fill remaining routine deploys up to 180 total (avoid Friday >= 17:00 for payments-service so pattern stays sharp)
    routine_commits = [c for c in commits if not c["config_keys_changed"]]
    dep_counter = 1200
    while len(deploys) < 180:
        c = rng.choice(routine_commits)
        base_dt = datetime.fromisoformat(c["timestamp"])
        # Shift off Friday evening for payments-service routine deploys
        if c["service"] == "payments-service" and base_dt.strftime("%A") == "Friday":
            base_dt = base_dt - timedelta(days=1)
        hour = rng.randint(10, 16)
        dep_dt = base_dt.replace(hour=hour, minute=rng.randint(0, 59))
        deploys.append(
            {
                "deploy_id": f"DEP-{dep_counter}",
                "service": c["service"],
                "commit_sha": c["sha"],
                "timestamp": _iso(dep_dt),
                "day_of_week": dep_dt.strftime("%A"),
                "hour": dep_dt.hour,
                "deployer": c["author"],
                "outcome": "success",
                "linked_incident_id": None,
            }
        )
        dep_counter += 1

    # Sort chronologically
    commits.sort(key=lambda x: x["timestamp"])
    deploys.sort(key=lambda x: x["timestamp"])
    incidents.sort(key=lambda x: x["started_at"])

    # Write JSON files
    (OUT_DIR / "services.json").write_text(json.dumps(services, indent=2), encoding="utf-8")
    (OUT_DIR / "engineers.json").write_text(json.dumps(engineers, indent=2), encoding="utf-8")
    (OUT_DIR / "commits.json").write_text(json.dumps(commits, indent=2), encoding="utf-8")
    (OUT_DIR / "deploys.json").write_text(json.dumps(deploys, indent=2), encoding="utf-8")
    (OUT_DIR / "incidents.json").write_text(json.dumps(incidents, indent=2), encoding="utf-8")

    demo_prs = build_demo_prs()
    for pr in demo_prs:
        (PR_DIR / f"pr_{pr['pr_number']}.json").write_text(json.dumps(pr, indent=2), encoding="utf-8")

    return {
        "services": len(services),
        "engineers": len(engineers),
        "commits": len(commits),
        "deploys": len(deploys),
        "incidents": len(incidents),
        "postmortems": len(list(PM_DIR.glob("*.md"))),
        "demo_prs": len(demo_prs),
    }


if __name__ == "__main__":
    summary = generate()
    print("Generated PayKaro dataset:", json.dumps(summary, indent=2))
