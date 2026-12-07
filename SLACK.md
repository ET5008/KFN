# Read-only Slack connections

KFN imports picture-post metadata from workspace `T04GZ4EBU2X`, channel `pictures`, using a
**user OAuth token**, without inviting a bot or changing Slack. App reference: `A0CPE93TX39`.
The user token's own access and Slack retention determine the accessible history.

## Secure local configuration

From the repository root on macOS/Linux:

```bash
python3 scripts/configure_slack.py
source .local/slack.env
```

Enter the `xoxp-` token at the hidden prompt. The helper writes a mode-0600 shell environment
file inside ignored `.local/` (directory mode 0700). The token never appears in a command argument,
shell history, chat, frontend bundle, dataset, or API response. Source it in each worker terminal.
Windows users can use `getpass.getpass()` in a private Python session to set
`os.environ['SLACK_USER_TOKEN']` and launch the management command as a subprocess inheriting that
environment; do not use `setx`, paste it into command history, or put it in a Vite variable.

User token scopes for a **public** pictures channel: `channels:read` and `channels:history`.
Resolving members' actual Slack names also requires `users:read`. Only imported picture-post
participants are looked up with `users.info`; names are cached for a day. Emails and avatars
are discarded, and `users:read.email` is not required. Names are presentation labels; mappings
continue to use stable Slack IDs, including when people share a name or change it.
For a private pictures channel the user must already have authorized access, with `groups:read`
and `groups:history`. Public discovery is attempted first so private scopes are not necessary for
a public channel. KFN never calls join, invite, chat, reaction, file-download, or write methods.
Do not add scopes unless the actual read request requires them and your administrator approves.

If Python on macOS reports a CA trust error, install your Python distribution's certificates.
With KFN's existing dependencies you may also use its installed CA bundle:

```bash
export SSL_CERT_FILE="$(backend/.venv/bin/python -m certifi)"
```

TLS verification remains enabled. `SLACK_USER_TOKEN` is read from the environment; KFN does not
automatically load `.env` files. Never turn off certificate verification.

## Export and inspect history before enabling production

```bash
KFN_SLACK_TEST_MODE=true backend/.venv/bin/python backend/manage.py migrate
KFN_SLACK_TEST_MODE=true backend/.venv/bin/python backend/manage.py slack_export
# Replay without Slack access, as often as needed:
KFN_SLACK_TEST_MODE=true backend/.venv/bin/python backend/manage.py slack_load_dataset .local/slack-pictures.json
```

`slack_export` resumes durable pagination after interruptions. It reads all accessible channel
history and thread replies; it writes `.local/slack-pictures.json` only after a complete snapshot.
The JSON includes exact string timestamps, author IDs, explicit mention IDs, thread/edit timestamps,
and image IDs/types/sizes/dimensions. It contains no image bytes, message text, private URLs, or tokens.
The export's schema version, workspace, and channel are validated during replay. All test data and
the separate `.local/slack-test.sqlite3` database are excluded from Git and deployment bundles.
Test mode refuses `KFN_DB` and `DATABASE_URL`, so it cannot use production Lakebase.

Create local test participants through the roster and map their stable Slack IDs on `/slack`.
To inspect the exported metadata with the built frontend:

```bash
cd frontend && npm ci && npm run build && cd ..
KFN_SLACK_TEST_MODE=true backend/.venv/bin/python backend/manage.py runserver 127.0.0.1:8765
```

Open `http://127.0.0.1:8765/slack`, then Connections. The graph and heatmap share `/api/graph/`
and refresh every 15 seconds and on window focus. The optimizer uses exactly the same weights.
Test mappings are deliberately separate from production mappings and must not be copied as guesses.

Refresh cached names from Slack, and replace only the isolated preview's generated `Test <Slack ID>`
participant labels with actual names:

```bash
KFN_SLACK_TEST_MODE=true backend/.venv/bin/python backend/manage.py slack_refresh_names --rename-test-participants
```

The normal worker refreshes cached names in idle time between scans. An existing organizer-chosen
participant name is never overwritten by that worker. Real name is preferred, then Slack display
name; unavailable names fall back to the stable ID. Cached Slack names appear in identity review,
authors and mentions. The test-only renaming command also updates graph, heatmap and roster labels.

## What counts and how to correct it

The author plus unique explicit `<@USERID>` or rich-text user mentions define participants.
User groups, `@here`, plain display names, bots, reactions, and image recognition do not count.
Each distinct mapped pair gets +1 per post, regardless of the number of pictures. Unmatched users
remain in the review list; pairs among already mapped users may count before every identity is mapped.
Two Slack identities mapped to the same KFN participant are deduplicated within a post.

The Slack page shows connection/channel, full-scan completion time, imported post count, identities,
and paginated encounters. **Sync now** queues the worker, never runs the import inside the HTTP request.
Use **Review or correct encounter** to exclude a post, override participants, leave a correction note,
or choose a round decision. These corrections survive edits and future synchronization.

By default, pairs already present in a confirmed round on the post's **UTC date** are withheld for
review. Choose **A separate encounter** for a distinct meeting, or link the exact KFN round to avoid
double-counting those pairs. Other pairs in the picture still add weight. A picture posted on a later
day needs an explicit round link; the source has no KFN event ID. This is a conservative review
heuristic, not a claim that matching people/dates prove the same event.

## Free deployment: first check Databricks outbound access

The repository's existing Databricks profile is named `kfn`; it is **not configured automatically**
on a new computer and credentials are never in GitHub. Sign in with an account authorized for the App
using the [Databricks CLI login flow](https://docs.databricks.com/aws/en/dev-tools/cli/authentication).
Do not migrate Lakebase as your user. The App's service principal runs migrations at startup.

Run this **inside the Databricks App runtime**, after deploying the code with synchronization disabled:

```bash
python backend/manage.py slack_probe
```

This is a credential-free HTTPS GET to Slack's `api.test`. A successful local probe or notebook
probe does not prove App network access. The command reports whether Slack is reachable from that
runtime. If you cannot open an App runtime terminal, temporarily add the same command just after
`migrate` in `start.sh`, deploy the disabled integration, and read its startup logs; then remove that
temporary probe. The test needs a Databricks login/deployment; it cannot be performed from a local
checkout alone. Production startup does not automatically probe the network.

### If App outbound access works: direct worker

Attach a Databricks secret resource containing the user token to the App, following the existing
`django-secret` pattern in `databricks/README.md`. Add these entries to `databricks/app.yaml` only
after reviewing test results:

```yaml
  - name: SLACK_USER_TOKEN
    valueFrom: slack-user-token
  - name: KFN_SLACK_SYNC_ENABLED
    value: "true"
  - name: KFN_SLACK_WORKER_MODE
    value: "direct"
```

The `valueFrom` name must match the attached secret resource; never place a token in YAML.
`start.sh` starts one worker alongside gunicorn, so it works without an open dashboard.
Do not also run an external worker. Set `KFN_SLACK_SYNC_ENABLED=false` and restart to stop collection.

### If App outbound access is blocked: external Python worker

Run the worker on an existing always-on computer (no paid hosting or additional Python packages).
The token stays on that machine. It sends metadata to the authenticated App; it has **no Lakebase
credentials** and never exposes a listening port. All authoritative sync state remains in Lakebase.

Generate a random worker key once, save it in a private environment file, and attach the same value
as an App secret resource `slack-worker-key`. A safe local creation command is:

```bash
backend/.venv/bin/python scripts/configure_slack_worker.py
source .local/slack-worker.env
```

Store the value in a Databricks secret using the secret UI or a private stdin-based workflow.
Never paste it into chat or a command argument. Add to `app.yaml`:

```yaml
  - name: KFN_SLACK_WORKER_KEY
    valueFrom: slack-worker-key
  - name: KFN_SLACK_SYNC_ENABLED
    value: "true"
  - name: KFN_SLACK_WORKER_MODE
    value: "external"
```

The worker key is checked in constant time at `/api/slack/worker/`. In addition, the Databricks
gateway must authenticate the caller with App `CAN_USE` permission; keep the App private.
`databricks-sdk`, already a runtime dependency, uses unified auth and refreshes OAuth headers.
After configuring the CLI/SDK profile and granting that identity App access:

```bash
source .local/slack.env
source .local/slack-worker.env
backend/.venv/bin/python scripts/slack_worker.py \
  --url https://kfn-7474660439731669.aws.databricksapps.com --profile kfn
```

Run under your existing OS process manager with automatic restart and private environment files.
Keep the machine awake and online. Closing the dashboard has no effect. `--once` completes a single
snapshot for a smoke check. Do not use a scheduled GitHub workflow for a 60-second cadence.

### Scheduling, reconciliation, and limits

Full snapshots start on a 60-second cadence. A long backfill yields every 60 seconds to paginated
recent-post polling, then resumes its older history/thread cursor. Old thread replies and message
edits/deletions are reconciled by full scans. Each page commits atomically with a database revision
check; retries, duplicated pages, restarts, and competing workers cannot double-import a post.
Cursor expiry restarts a snapshot without deleting records from a partial scan. Slack `Retry-After`
and temporary network failures persist a retry deadline. Per-method pacing defaults to 1.2 seconds;
`SLACK_API_MIN_INTERVAL=60` can deliberately lower request frequency if the App's Slack tier requires it.
Rate limits and large thread histories can make freshness longer than 60 seconds; this is a polling
schedule, not a guaranteed delivery deadline. A disappeared post becomes unavailable and stops
counting only after a full successful snapshot. Retention/visibility changes can also cause absence.

Databricks Free Edition restricts outbound domains and stops Apps after up to 24 hours. Neither
worker mode bypasses that limit; synchronization pauses while the backend is stopped and resumes
from Lakebase after an authorized restart. Continuous 24/7 service cannot be guaranteed on Free
Edition. No paid service has been introduced or provisioned.

## API additions and validation

Existing routes and response shapes are unchanged. New routes:

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/slack/?offset=0&limit=30` | Status, identities, paginated encounter review |
| POST | `/api/slack/sync/` | Queue manual synchronization; 202 or disabled 409 |
| PATCH | `/api/slack/identities/:id/` | `{person_id: existing_id_or_null}` |
| PATCH | `/api/slack/encounters/:id/` | Local correction/exclusion/round decision |
| GET/POST | `/api/slack/worker/` | Authenticated, revision-fenced metadata transport |

Organizer routes inherit KFN's existing App gateway access model (local development has no login).
Mutations reject browser requests from other origins. The worker accepts only its private key,
authorized channel binding, typed metadata, and current revision. TLS redirects are refused.
See `contracts/slack_*.json` and types in `frontend/src/api.ts`.

```bash
cd backend
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python -m pytest
cd ../frontend
npx tsc && npx vitest run && npm run build
```

Sources: [Slack user-token history access](https://docs.slack.dev/reference/methods/conversations.history/),
[thread replies](https://docs.slack.dev/reference/methods/conversations.replies/),
[Slack rate limits](https://docs.slack.dev/apis/web-api/rate-limits/),
[Databricks Free Edition limits](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations).
