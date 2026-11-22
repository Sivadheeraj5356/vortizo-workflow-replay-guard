# Workflow Replay Guard

Small offline engineering demo for Vortizo AI's Full Stack Developer internship. Vortizo's own site describes invoice processing, AI agents, and workflow automation: http://vortizoai.com . This demo explores one reliability boundary for those kinds of workflows, not a defect found in Vortizo's products.

A retry should not create a second recorded invoice action. A reused idempotency key with a different amount should fail instead of returning a misleading success. Records must be scoped by tenant.

## Run

Python 3 standard library only:

```sh
python3 guard.py
```

Ten tests cover first insert, exact replay, payload conflicts, tenant denial and isolation, boolean/invalid amounts, missing keys, canonical field ordering, and reuse across a new Guard instance.

## Scope

- SQLite transaction and `(tenant, key)` unique constraint.
- Canonical JSON payload hash and stored response replay.
- Positive integer minor-unit amounts, no float currency math.
- Only synthetic example data. No secrets, external API calls, charges, or company systems.

## Limits

This is a local backend primitive, not a deployed product or production authentication system. The caller-supplied `actor_tenant` represents a value a real service would derive from a verified session, never trust from request JSON. There is no JWT/session verification here. It records local actions only, and does not promise exactly-once execution of an external payment or AI tool call. A production integration needs an outbox/state machine, expiry policy, concurrency/load testing, and authorization tied to the actual identity provider. The reopen test creates a new Guard on the same database connection, not a process restart. No integration with Vortizo was tested.
