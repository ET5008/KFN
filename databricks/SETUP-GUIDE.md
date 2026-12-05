# Databricks setup guide (human steps for lane B)

Do these on your Windows laptop, in order. Each step ends with a **Check**: don't move on until it passes.
Commands go in **PowerShell** (Start menu → type `PowerShell` → Enter).

At the end you'll have 6 values to send to the lane B agent. Copy them into the table in
[Step 8](#step-8-send-the-values) as you go.

---

## Step 1: Install the Databricks CLI

```powershell
winget install Databricks.DatabricksCLI
```

Accept any prompts (type `Y` if asked about source agreements).

**Then close PowerShell and open a new one.** The new command isn't found until you do this.

**Check:**
```powershell
databricks --version
```
You should see something like `Databricks CLI v0.2xx.x`.

- `databricks : The term 'databricks' is not recognized` → you didn't open a new window. Close every
  PowerShell/VS Code terminal and open a fresh one. Still failing? Restart VS Code fully.
- `winget` not recognized → download `databricks_cli_<version>_windows_amd64.zip` from
  https://github.com/databricks/cli/releases, unzip, and move `databricks.exe` to `C:\Users\<you>\bin\`
  (create the folder if needed; Git Bash already has it on PATH).

---

## Step 2: Get a Databricks Free Edition workspace (the step between install and login)

The CLI needs a workspace to log in to. If you already have one, skip to "Find your workspace URL".

1. Go to https://www.databricks.com/learn/free-edition and click **Sign up**.
2. Sign up with your email or Google account and verify the email.
3. Wait until the workspace loads (the Databricks home page with the left sidebar). The first time can take a few minutes.

**Find your workspace URL:** look at the browser address bar while you're in the workspace. Copy
everything up to and including `.com`, for example:

```
https://dbc-a1b2c3d4-e5f6.cloud.databricks.com
```

Don't include anything after `.com` (no `/?o=...`, no `/browse`).

**Check:** pasting that URL into a new tab opens your workspace. → Write it down as **WORKSPACE_URL**.

---

## Step 3: Log the CLI in

```powershell
databricks auth login --host https://dbc-a1b2c3d4-e5f6.cloud.databricks.com
```
(use **your** WORKSPACE_URL)

1. If it asks for a **profile name**, type `kfn` and press Enter.
2. A browser tab opens. Log in if asked and click **Allow**/**Continue**.
3. When the browser says you can close the tab, go back to PowerShell.

**Check:**
```powershell
databricks current-user me --profile kfn
```
You should see JSON with your email in `"userName"`. → Write it down as **DATABRICKS_EMAIL**.

- `Error: ... profile kfn not found` → you named the profile something else. Run `databricks auth profiles`
  and use the name shown there (write it down as the profile instead of `kfn`).
- Browser never opened → copy the URL printed in PowerShell into the browser yourself.

---

## Step 4: Create the App

1. In the workspace, left sidebar → **Compute** → **Apps** tab → **Create app**.
   (Can't find it? Use **+ New** at the top of the sidebar → **App**.)
2. Choose **Create a custom app** (not a template).
3. Name: `kfn` (lowercase, no spaces). Leave everything else as default. Click **Create**.
4. Wait for the App's compute to show **Active**/**Running** (a few minutes). It's fine that there's no code yet.

**Check (gets the service principal id for you):**
```powershell
databricks apps get kfn --profile kfn
```
In the JSON, find `"service_principal_client_id"`: a value like `1a2b3c4d-....`.
→ Write it down as **SP_CLIENT_ID**. Also note `"url"` (the App's web address) as **APP_URL**.

- `App kfn does not exist` → you used another name. Use that name in the command, and send it as the App name.

---

## Step 5: Create the Lakebase project

1. In the workspace, use the search bar at the top: type `Lakebase` and open **Lakebase** / **Lakebase Postgres**.
   (Or open the app switcher grid icon in the top right → **Lakebase**.)
2. Click **Create project**. Name: `kfn`. Keep the defaults (Postgres version, region). Click **Create**.
   Free Edition allows only **one** project. If one already exists, use that one.
3. Wait until the project and its default branch (`production` or `main`) show as ready.

**Get the host:** in the project, click **Connect** (or open the branch → its compute/endpoint → **Connection details**).
Copy the **Host**: something like `ep-xxxx-xxxx.database.<region>.cloud.databricks.com`.
→ Write it down as **PGHOST**.

**Get the endpoint name:** it has the form `projects/<project>/branches/<branch>/endpoints/<endpoint>`.
Look for it on the endpoint/compute details page. If you can't find it, try:
```powershell
databricks postgres list-projects --profile kfn
```
If you still can't get it, **skip it**: send the project name and the agent will look it up with the CLI.
→ Write it down as **ENDPOINT_NAME**.

**Check:** the project page shows the compute as running or idle (idle is fine: it scales to zero).

---

## Step 6: Let the App use the database

1. In the Lakebase project, open the **SQL editor** (on the project or branch page).
2. Make sure the database selected at the top is `databricks_postgres`.
3. Paste this, replacing **all four** `<SP_CLIENT_ID>` with your value from Step 4 (keep the quotes):

```sql
CREATE EXTENSION IF NOT EXISTS databricks_auth;
SELECT databricks_create_role('<SP_CLIENT_ID>', 'SERVICE_PRINCIPAL');
GRANT CONNECT, CREATE ON DATABASE databricks_postgres TO "<SP_CLIENT_ID>";
GRANT USAGE, CREATE ON SCHEMA public TO "<SP_CLIENT_ID>";
```

4. Click **Run** (run all statements).

**Check:** no red errors.
- `role ... already exists` on line 2 → fine, someone already did it. Lines 3–4 still need to succeed.
- `function databricks_create_role does not exist` → stop here. Screenshot the error and send it to the
  agent; the Lakebase + Apps tutorial may use a different step on your workspace:
  https://docs.databricks.com/aws/en/oltp/projects/tutorial-databricks-apps-autoscaling
- Alternative if SQL fails: open the App (Compute → Apps → `kfn`) → **Edit** → **Add resource** →
  **Database / Lakebase** → pick your project and branch, permission **Can connect and create**. Save.

---

## Step 7 (optional): Secret for Django

Skip this if you're short on time. The agent will use a random value instead.

1. Compute → Apps → `kfn` → **Edit** → **Add resource** → **Secret**.
2. If it asks for a secret scope/key you don't have, skip this step.

---

## Step 8: Send the values

Paste this to the lane B agent, filled in:

```
WORKSPACE_URL    = https://dbc-....cloud.databricks.com
CLI profile      = kfn
DATABRICKS_EMAIL = you@example.com
App name         = kfn
SP_CLIENT_ID     = ........-....-....-....-............
APP_URL          = https://kfn-....databricksapps.com
PGHOST           = ep-....database.....cloud.databricks.com
ENDPOINT_NAME    = projects/.../branches/.../endpoints/...   (or "couldn't find it, project = kfn")
Step 6 result    = OK / error text
```

None of these are passwords, so it's safe to paste them into the chat. **Never** paste tokens or
anything from `C:\Users\<you>\.databrickscfg`.
