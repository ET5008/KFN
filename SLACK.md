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
Test mode refuses `DATABASE_URL`, so it cannot use the production Supabase database.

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

## Deployment on Render

Production runs on Render with a Supabase database (see `deploy/README.md`). Credentials are never
in GitHub; they go in the Render dashboard (Environment tab) or in private files under `.local/`.
Don't run `migrate` against Supabase yourself; the web service runs migrations at startup.

Optionally, confirm outbound access from the service first. In the Render Shell, with the code
deployed and synchronization disabled:

```bash
python backend/manage.py slack_probe
```

This sends a credential-free HTTPS GET to Slack's `api.test` and reports whether Slack is reachable from that runtime.

### Direct worker (the web service syncs)

Add these in the Render dashboard only after reviewing test results:

```
SLACK_USER_TOKEN=<user token>          # secret; never in render.yaml or Git
KFN_SLACK_SYNC_ENABLED=true
KFN_SLACK_WORKER_MODE=direct
```

`deploy/start.sh` starts one worker alongside gunicorn, so it runs without an open dashboard. Do not
also run an external worker. To stop collection, set `KFN_SLACK_SYNC_ENABLED=false` and let the
service restart. On Render's free plan the service sleeps after 15 minutes without traffic, and the
worker sleeps with it. Use a paid instance, or the external worker, for continuous sync.

### External Python worker

Run the worker on an existing always-on computer; it needs no extra Python packages. The token stays
on that machine. The worker sends metadata to the app over HTTPS, has **no database credentials**,
and never exposes a listening port. All authoritative sync state stays in Supabase.

Generate a random worker key once and save it in a private environment file:

```bash
backend/.venv/bin/python scripts/configure_slack_worker.py
source .local/slack-worker.env
```

Enter the same value in the Render dashboard as `KFN_SLACK_WORKER_KEY`, along with
`KFN_SLACK_SYNC_ENABLED=true` and `KFN_SLACK_WORKER_MODE=external`. Never paste it into chat or a command argument.

The worker key is checked in constant time at `/api/slack/worker/`. The request must also pass the
app's shared-password gate, so the worker needs `KFN_ACCESS_PASSWORD` in its environment, kept in a
private file under `.local/` just like the worker key:

```bash
source .local/slack.env
source .local/slack-worker.env          # KFN_SLACK_WORKER_KEY and KFN_ACCESS_PASSWORD
backend/.venv/bin/python scripts/slack_worker.py --url https://<service>.onrender.com
```

The worker accepts only an `https://*.onrender.com` origin, or the exact custom domain set in
`KFN_PUBLIC_HOST`. Run it under your existing OS process manager with automatic restart and private
environment files, and keep the machine awake and online. Closing the dashboard has no effect.
`--once` completes a single snapshot for a smoke check. Do not use a scheduled GitHub workflow for a
60-second cadence. Each worker request wakes a sleeping free-plan service.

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

Render's free plan sleeps the service after 15 minutes idle, and Supabase's free plan pauses a project
after a week without activity. Synchronization pauses while the backend is unavailable and resumes
from Supabase once it is back. Continuous 24/7 service cannot be guaranteed on free plans. No paid
service has been introduced or provisioned.

## API additions and validation

Existing routes and response shapes are unchanged. New routes:

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/slack/?offset=0&limit=30` | Status, identities, paginated encounter review |
| POST | `/api/slack/sync/` | Queue manual synchronization; 202 or disabled 409 |
| PATCH | `/api/slack/identities/:id/` | `{person_id: existing_id_or_null}` |
| PATCH | `/api/slack/encounters/:id/` | Local correction/exclusion/round decision |
| GET/POST | `/api/slack/worker/` | Authenticated, revision-fenced metadata transport |

Organizer routes sit behind KFN's shared-password gate (`config/access.py`); local development has no login.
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
[Slack rate limits](https://docs.slack.dev/apis/web-api/rate-limits/).
