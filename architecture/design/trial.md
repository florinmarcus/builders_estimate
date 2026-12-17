# ERP trial: ERPNext and Odoo Community (W1.1)

Can a free, open-source ERP run the estimating and commercial flow of a UK interior fit-out specialist
subcontractor? We installed both products locally, ran the same mock job through each by API, and recorded what
works. Results: [trial results](../../requirements/trial-results.md).

## Test flow

```mermaid
flowchart LR
    items["items in m, m2<br/>partition, ceiling, board"] --> bom["rate build-up<br/>labour + materials per unit"]
    bom --> quote["quote"] --> so["sales order<br/>(quote accepted)"] --> job["project + budget"]
    job --> vo["variation"]
    job --> po["purchase order<br/>materials"] --> bill["supplier bill"]
    job --> sub["labour-only sub invoice<br/>DRC + CIS 20%"]
    job --> ts["timesheet hours"]
    so --> app["application for payment<br/>measured %, less 5% retention"]
    app --> drc["sales invoice<br/>VAT reverse charge"] --> pay["payment<br/>less CIS suffered"]
    bill & sub & ts --> avb["actual vs budget"]
```

Each box is one scripted step. A step ends as **PASS** (built in), **WORKAROUND** (done with set-up or a trick that
a user would have to know) or **FAIL** (missing or broken).

## How it was installed

```mermaid
flowchart TB
    subgraph container["trial container (local only, thrown away)"]
        pg[("Postgres 16")] --- odoo["Odoo 19.0 Community<br/>from github.com/odoo/odoo"]
        maria[("MariaDB 10.11")] --- frappe["Frappe v15 + ERPNext v15<br/>from github.com/frappe, via bench"]
        redis[("Redis x2")] --- frappe
    end
    scripts["trial/*.py<br/>JSON-RPC and REST"] --> odoo & frappe
    shots["trial/screenshots.py<br/>Playwright"] --> odoo & frappe
```

- Docker images were the first choice (`odoo:19`, `frappe/erpnext`). Docker Hub refused anonymous pulls
  (429 Too Many Requests), so both run from official source instead.
- ERPNext front-end assets could not be built: `yarn install` needs a package from `codeload.github.com`, which the
  network policy of the trial container blocks (403). The server, database and REST API work; the desk UI does not
  load. ERPNext screenshots are therefore the server-rendered print view of each record, not the screen.
- Odoo: `trial/odoo_setup.sh` makes the database and installs the modules; `trial/odoo_company.py` adds a GB company,
  which gets the `l10n_uk` chart, and a warehouse.
- ERPNext: `bench new-site ... --install-app erpnext`; the set-up wizard runs inside `trial/erpnext_scenario.py`.
- Versions seen 4 Dec 2026: Odoo 19.0 commit 32b73431; Frappe version-15 1b762ed; ERPNext version-15 377d04a.

## Rerun

1. Start both servers (Odoo on 8069, `bench serve` on 8000) on fresh databases.
2. `python3 trial/odoo_company.py`, then `python3 trial/odoo_scenario.py` and `python3 trial/erpnext_scenario.py`.
   Results go to `trial/out/*.json` (not in git).
3. `python trial/screenshots.py` (needs Playwright) writes `architecture/img/trial/*.png`.

The scenario is not idempotent: run it once per fresh database.

## Where in the code

Odoo: `trial/odoo_rpc.py:call`, `trial/odoo_company.py`, `trial/odoo_scenario.py:quote`,
`trial/odoo_scenario.py:rate_buildup`, `trial/odoo_scenario.py:variation`, `trial/odoo_scenario.py:purchase`,
`trial/odoo_scenario.py:sub_invoice`, `trial/odoo_scenario.py:application`, `trial/odoo_scenario.py:drc_sale`,
`trial/odoo_scenario.py:cis_suffered`, `trial/odoo_scenario.py:actual_vs_budget`.

ERPNext: `trial/erpnext_scenario.py:setup`, `trial/erpnext_scenario.py:quote`, `trial/erpnext_scenario.py:budget`,
`trial/erpnext_scenario.py:sub_invoice`, `trial/erpnext_scenario.py:application`,
`trial/erpnext_scenario.py:cis_suffered`, `trial/erpnext_scenario.py:actual_vs_budget`.

Screenshots: `trial/screenshots.py:odoo_shots`, `trial/screenshots.py:erpnext_shots`.

## ERPNext v16 on AWS (W1.7)

A second, web-reachable ERPNext for hands-on use and for connecting Claude (Frappe's MCP connector). Mock data only.
One throwaway server; delete it when the trial ends.

```mermaid
flowchart LR
    you["browser / Claude connector"] -->|HTTPS| caddy["Caddy<br/>Let's Encrypt cert"]
    subgraph ec2["EC2 t3.large, 60 GB, eu-west-2, default VPC<br/>firewall: 80 and 443 only, no SSH"]
        caddy -->|127.0.0.1:8080| fe["ERPNext v16<br/>Frappe pwd.yml, Docker"]
        fe --- db[("MariaDB")] & rd[("Redis x2")]
    end
    ssm[("Parameter Store<br/>/builders-lab/erpnext-trial/")] -.->|admin password| script["trial/erpnext_aws.py"]
    script -->|launch, status, rotate, teardown| ec2
```

- Address: `erpnext.<ip-with-dashes>.sslip.io`. sslip.io maps the name to the fixed IP, so no domain is needed.
- The start-up script installs Docker, Frappe's official `pwd.yml` (ERPNext v16.62.0 images) and Caddy. The
  database password is made on the server and never leaves it. ERPNext listens on localhost only.
- The start-up password is one-time: it sits in the user-data, so `rotate` swaps it for the password kept in
  Parameter Store and deletes the one-time copy.
- Limits of the AWS user: no IAM (so no Session Manager role), no Route 53, no price API. Changes go through the
  start-up script or the web API; to change the server, tear it down and launch again.
- Frappe Flow (AI inside ERPNext) stays off: rule 6, no model calls from our server.
- Cost estimate (not checked against the price API): about £55-70 a month while running.

### Shared trial server: OpenConstructionERP and Bidwright too (W1.9)

The same EC2 also runs the two open-source estimating tools from the W1.5 study, so we can try them hands-on.
Nobody uses two at once, so they share one t3.large (8 GB) with 8 GB of swap, on an 80 GB disk.

```mermaid
flowchart LR
    you["browser / Claude"] -->|HTTPS| caddy["Caddy"]
    caddy -->|erpnext.*| erp["ERPNext v16 :8080"]
    caddy -->|oce.*| oce["OpenConstructionERP :8081<br/>+ Postgres"]
    caddy -->|bidwright.*| bw["Bidwright web :3000"]
    caddy -->|bidwright-api.*| bwapi["Bidwright API :3001<br/>+ Postgres, Redis, worker, Ollama"]
```

- Published images, compose files pinned to the commits studied in W1.5. All apps listen on 127.0.0.1 only.
- Treat both as untrusted code: no AWS keys on the server. Until test A (W1.21, ADR 0007): mock data only and no
  secrets. For test A, a capped Claude key (Parameter Store `/builders-lab/estimate/anthropic-key`) and real drawings
  go into Bidwright and OpenConstructionERP; both leave at teardown (P31).
- AI: no API keys are on the server. Bidwright ships a small local embedding model (Ollama). Florin agreed to try
  all three tools on the trial server (5 Dec 2026); this is a trial-only exception to rule 6, gone at teardown.
- MCP login links (P12): Caddy ends TLS and sends `X-Forwarded-Proto: https`. Frappe's nginx passes it on only with
  `TRUST_UPSTREAM_FORWARDED_PROTO=on`, and gunicorn trusts it only from listed IPs (`FORWARDED_ALLOW_IPS`; the
  backend port is open only inside Docker, so `*` is safe). The start-up script sets both, plus `host_name`.
- Self-heal: Frappe's nginx keeps the backend's old address after a backend restart, so ERPNext gives 502 (seen
  5 Dec 2026). A cron job (`erpnext-watchdog`, every 2 minutes) starts ERPNext's containers and restarts its nginx
  when ERPNext does not answer.
- No shell, but a way in: stop the server, replace its user-data with a MIME script that runs at every boot
  (cloud-init `scripts-user, always`), start it. Output written to `/dev/console` shows in the EC2 console log.
  Used on 5 Dec 2026 to find the 502 cause; drop lines that look like secrets before writing them.
- `rebuild` makes a new server from the current script and keeps the IP, so links stay the same. It wipes the
  data; then run `rotate`, `trial/erpnext_users.py` and `trial/erpnext_estimate.py`.
- Set-up wizard timing: the site answers before ERPNext is installed on it (minutes later). A wizard run in that
  gap says "ok", marks set-up done and makes no company. `wait_for_erpnext` waits for ERPNext first;
  `setup_company` undoes an early "set-up done" flag, runs the wizard, then logs back in as Administrator.

Where in the code: `trial/erpnext_aws.py:boot_patch`, `trial/erpnext_aws.py:rescue`, `trial/erpnext_aws.py:rescue_script`, `trial/erpnext_aws.py:launch`, `trial/erpnext_aws.py:user_data`, `trial/erpnext_aws.py:status`,
`trial/erpnext_aws.py:rebuild`, `trial/erpnext_aws.py:patch`, `trial/erpnext_aws.py:boot_patch`,
`trial/erpnext_aws.py:caddyfile`, `trial/erpnext_aws.py:rotate`, `trial/erpnext_aws.py:teardown`. Company and mock users (one per commercial role, plus a learning agent; passwords in `/builders-lab/erpnext-trial/users`): `trial/erpnext_users.py:wait_for_erpnext`, `trial/erpnext_users.py:setup_company`, `trial/erpnext_users.py:make_users`.

- Caddy: Bidwright's web app calls `/api/*` on its own host, so that path goes to its API. Bidwright has open
  sign-up and no switch to turn it off, so `/api/auth/signup` is refused on both its hosts (P14).
- OpenConstructionERP has a password-free demo login as an admin account: Caddy refuses
  `/api/v1/users/auth/demo-login` (found in W1.11).
- OpenConstructionERP's app was refused by its own Postgres after a restart (password mismatch; cause not
  confirmed, its set-up wizard is the suspect). `boot_patch` sets the role's password back to the one in
  `/opt/oce/.env` at each boot, over the container's local socket; the password stays on the server.
- `patch` applies today's Caddy config and the watchdog to the running server without a rebuild: stop, set a
  boot script as user-data, start. Data and IP stay. Caddy's old config is kept if the new one fails its check.

### OpenConstructionERP users and mock job (W1.11)

- `oce_users.py`: the first sign-up becomes admin; then one user per role and the mock job J-002 (bill, sections,
  lines, an assembly, markups). Re-runs make nothing new. Passwords: one SecureString JSON in
  `/builders-lab/oce-trial/users`, never printed.
- OCE has only four real levels (admin, manager, editor, viewer); our role names map onto them.
- Guide: [knowledge/oce](../../knowledge/oce/README.md), all paths checked live 5 Dec 2026. Viewers can still change markups;
  assemblies are private to their maker (no shared recipe library).

Where in the code: `trial/oce_users.py:admin_login`, `trial/oce_users.py:make_users`,
`trial/oce_users.py:make_project`.

### Bidwright users and mock bid (W1.12)

```mermaid
flowchart LR
    users["bidwright_users.py<br/>first admin + org (setup/init),<br/>one user per role"] --> bid["bidwright_bid.py<br/>catalogs, ratebook, labour units,<br/>assembly, J-002 worksheet, OH&P"]
    bid --> guide["knowledge/bidwright/guide.md<br/>click paths per role"]
```

- Passwords: one SecureString JSON in `/builders-lab/bidwright-trial/users`, saved before the first call; never
  printed. Users are made by the admin with a password set, so no email is needed.
- Mock bid J-002 matches the offline plan (`--plan`): cost £22,925.40, total £26,245.00. Re-runs make nothing new.
- Roles are mostly labels in Bidwright (a Viewer could change a cost). Fine for a trial with mock data only (P14).

Where in the code: `trial/bidwright_users.py:setup`, `trial/bidwright_users.py:make_users`,
`trial/bidwright_bid.py:totals`, `trial/bidwright_bid.py:main`. Guide: [knowledge/bidwright](../../knowledge/bidwright/README.md).

## Sample estimate on ERPNext v16 (W1.8)

A mock fit-out estimate, priced from rate build-ups, then the won-bid path to a job budget, built on the v16 site
by a learning agent. What was learnt is stored in [knowledge/erpnext](../../knowledge/erpnext/README.md) (YAML per
module, gaps with severity, MCP and add-ons). Mock data and made-up rates only.

```mermaid
flowchart LR
    model["estimate_model.py<br/>build-ups, OH&P, VAT, cost heads<br/>plain sums, no network"] --> run["erpnext_estimate.py<br/>find or create each record"]
    run --> pre["preflight<br/>company, fiscal year, VAT account"] --> masters["units, item group,<br/>tax category"]
    masters --> acc["cost-head accounts, job cost centre,<br/>DRC VAT template, tax rule"] --> items["items"]
    items --> bom["BOM per measured item"] --> parties["customer, suppliers"] --> prices["buying prices"]
    prices --> q["Quotation"] --> won["Project, Sales Order, Tasks"]
    won --> bud["Budget per cost head"] --> buy["RFQ, Supplier Quotation,<br/>draft Purchase Order"]
```

- Logs in as `learning.agent@example.com`; the password comes from Parameter Store and is never printed.
- Re-runnable: every step looks for its record first (fixed name, title, subject or reference) and creates only
  what is missing. Cancelled records are ignored. It stops at the first failed step and saves what it did to
  `trial/out/erpnext_estimate.json`.
- Nothing is emailed. RFQ supplier rows have `send_email = 0`; the Purchase Order stays a draft.
- `--plan` prints the estimate from the model alone.
- 5 Dec 2026: the full run passes on the live site and a re-run creates nothing new. Quotation net £36,437.54,
  the same as the model. It needed the v16 master-data roles on the learning agent (Sales and Purchase Master
  Manager, Projects User) and `status: Draft` on the RFQ. Records and findings: `knowledge/erpnext/`.
- BOM lines cost from the item's `valuation_rate` (set to the mock price), so the build-up does not wait for the
  price list. Counted resources (bags, hangers) use a fractional UOM "Nr (part)": Nos is whole-number in v16.

Where in the code: `trial/estimate_model.py:build_up`, `trial/estimate_model.py:material_orders`,
`trial/estimate_model.py:estimate`, `trial/erpnext_estimate.py:Site`, `trial/erpnext_estimate.py:ensure`,
`trial/erpnext_estimate.py:preflight`, `trial/erpnext_estimate.py:resolve_uoms`,
`trial/erpnext_estimate.py:masters`, `trial/erpnext_estimate.py:accounts`,
`trial/erpnext_estimate.py:items`, `trial/erpnext_estimate.py:res_uom`, `trial/erpnext_estimate.py:boms`,
`trial/erpnext_estimate.py:parties`, `trial/erpnext_estimate.py:prices`,
`trial/erpnext_estimate.py:quotation`, `trial/erpnext_estimate.py:won_bid`, `trial/erpnext_estimate.py:budgets`,
`trial/erpnext_estimate.py:buying`, `trial/erpnext_estimate.py:run`. Tests: `tests/test_erpnext_estimate.py`.

### Test A pilot: AI take-off on real drawings (W1.21, ADR 0007)

One job (F-012), one AI take-off run per tool, scored by builders-takeoff's judge. Plain code here only drives the
tools' web APIs; the tools call Claude (`claude-sonnet-5-5`) with a capped key.

```mermaid
flowchart LR
    s3[("jobs bucket<br/>drawings F-012")] -->|"laptop / scratch, not git"| run["trial/testa.py"]
    ssm[("Parameter Store<br/>anthropic-key")] -->|"settings API"| bw & oce
    run -->|"upload package, /api/cli/start"| bw["Bidwright agent<br/>(Claude Agent SDK)"]
    run -->|"upload, plan-read per page, accept"| oce["OpenConstructionERP<br/>vision plan-read"]
    bw -->|"ANTHROPIC_BASE_URL"| meter["meter container<br/>trial/meter.py<br/>logs tokens, stops at $100"]
    meter --> api["Claude API<br/>workspace trial-testA"]
    oce -->|"fixed address"| api
    run -->|"/meter/stats"| meter
    bw & oce -->|"items / measurements"| csv["OUT/tool/takeoff.csv<br/>section, description, quantity, unit"]
    csv --> judge["builders-takeoff judge<br/>(read-only)"]
```

- The meter is a small standard-library proxy in its own `python:3.12-alpine` container, put there by the boot
  patch with a compose override; Bidwright's API and worker get `ANTHROPIC_BASE_URL=http://meter:8099`. It logs
  one line per call (model, tokens, dollars; no headers, prompts or answers) and refuses calls past `CAP_USD`.
  Totals: `GET https://bidwright-api.<ip>.sslip.io/meter/stats` or `python3 trial/testa.py meter`.
- Bidwright: key, runtime `claude-code` and model set with `PATCH /settings`; files go up as one intake package;
  the build-estimate agent (`/api/cli/start`) reads them and writes worksheet items. Questions it asks get one fixed
  answer ("use your best judgement"). Model `claude-sonnet-5-5[1m]`: Claude Code's name for the same model with its
  1M window (with 200k the agent stopped on F-012, "autocompact is thrashing"). Its own automatic review after the
  build is turned off (`autoReview`), as it changes nothing in the build. Full run: the Console's $100 limit is the
  only stop (Florin, 16 Dec 2026); the runner stops a runaway run at $90.
- OpenConstructionERP is an ERP with a take-off toolkit, not a take-off product: no single button reads a pack
  into quantities. `trial/testa.py:oce` runs its own steps in the order its UI offers them, every proposal accepted
  as it comes (no human edits, which would be tuning):

```mermaid
flowchart LR
    up["upload PDFs"] --> sc["1 detect-scale<br/>text layer, no model"]
    sc --> pr["2 plan-read per page<br/>Claude vision, with that scale<br/>accept all"]
    sc --> rc["3 recognize per page<br/>vector shapes, no model<br/>accept all"]
    up --> an["4 analyze per document<br/>Claude on the text layer<br/>items into a BOQ"]
    pr & rc --> est["5 ai-estimator<br/>groups accepted measurements<br/>(read back, not applied: needs rates)"]
    an & pr & rc --> csv["takeoff.csv: BOQ lines + measurements with a quantity"]
```

  OCE's Claude client reads the first block of the reply as text (`ai_client.py`, `data["content"][0]["text"]`);
  Sonnet 5.5 can put a thinking block first, so its text step failed on 13 of 15 F-012 documents and some vision
  reads failed as `provider_unavailable`. For the full run (Florin's yes, 16 Dec 2026) that one line was patched in
  the running container to take the first text block; a container recreate would undo it. Runs before the patch
  are kept apart and not in the table.
  Why OCE scores 0 quantity right (F-007 and F-012 run 1, from the judge's saved pairs): the judge can only pair
  its `analyze` lines, the only ones with item words, and most carry quantity 0 (the text has no quantity: F-007
  74 of 105, F-012 12 of 40); OCE writes `pcs` where the judge wants `nr`; the measured lines, which do carry
  quantities, have no item name (recognize shapes are all labelled "AI takeoff", plan-read lines are room names),
  so they never pair. Scale was calibrated on F-007 7 of 7 sheets, F-012 3 of 15; not the main cause.
  Key and model with `PATCH /api/v1/ai/settings/` (per user, timeout 600 s); a plan-read that fails as
  `provider_unavailable` is started again after 60 and 120 s. Its cost is read from the Console workspace spend
  (P30). The CAD route (DWG, IFC) does not apply: the packs are PDF.
- Set-up runs on F-007 (Florin, 16 Dec 2026), as each tool's makers intend, accepted as proposed:
  Bidwright: Material and Subcontractor categories given metric units (M, M2, M3, NR, ITEM, KG, T, LS; its seeded
  units are imperial and the agent swaps any other unit for the default), GBP and Europe/London, project location
  United Kingdom, and one catalog of 70 item types (generic names and units only, no quantities or prices, written
  from another job's (F-012) firm list, like a firm's catalogue from past jobs), linked to Material. No prompt.
  OCE: its UK onboarding (region UK_GBP), the open CWICR UK cost database (55,719 items; not vectorised), the full
  take-off path, then its AI estimator to a BOQ with catalogue GB_LONDON, then UK_GBP. Neither worked: 3 groups by
  unit, none matched, apply refused (validation), so no BOQ.
  Bands, 56 firm lines (within 10 / 25 / 50 %, over 50 %, unit mismatch, not found): Bidwright run 1
  2 / 19 / 19, 1, 27, 9; Bidwright with set-up 16 / 31 / 35, 14, 2, 5 ($8.60, 37 min); OCE run 1 0 / 0 / 0, 6, 1, 49;
  OCE with set-up 0 / 0 / 0, 9, 0, 47. Bidwright's gain is the units: mismatches 27 to 2.
- Re-score on the take-off's approved expected sets (Florin, 16 Dec 2026; `trial/testa_expected.py`): F-007
  (set v1) and F-012 (set v2) only. Its plain judge joins on dictionary node; each tool line is placed on a node
  once by builders-takeoff's own placer (model, 3 votes) and kept in one memo file reused for every run, so the
  mapping is frozen. Building: the job's one; storey: none (summed). A wrong-job control scores a F-007 take-off
  against F-012's set.
- Units (Florin, 16 Dec 2026): the export renames US estimating units to the UK / NRM names the answer keys use:
  EA and pcs to nr, LS and lsum to item (`trial/testa.py:uk_unit`). A label change, not tuning; a lump sum against
  a measured m2 or m stays a miss. Bidwright also wrote SF (square feet) on job 3: a conversion, not a label, so it
  is left as written. Runs scored before the mapping were scored again; both scores are kept.
- Outputs (`run.json`, `takeoff.csv`) stay outside git; only job ids and counts are written here.
- Scoring (`trial/testa_score.py`), one judge per job for both tools: the first firm's jobs (F-0xx) by
  builders-takeoff's pair judge (`evals.judge_flow.judge_job`, plain counting), run inside a read-only checkout; the
  drawings-only set's approval marker is laptop-only, so that check is skipped and every score says so. The second
  firm's jobs by our answer key v3 and `golden/judge.py` (found = coverage, quantity within 10%, fit-a lines).
- Bidwright runs as user 1000, not root (P34): Claude Code refuses bypass mode as root, and its safety check stays
  on. Its home and Claude config move to the data volume, handed to that user at boot.
- ERPNext 502 after the boots that re-ran the start-up script: the boot patch prints what runs and its logs, then
  migrates the site and restarts it if the watchdog cannot bring it back (`ERPNEXT_HEAL`).
- The boot patch is sent gzipped: EC2 takes 16 KB of user-data and the meter alone is 9 KB.
- Disk root cause (16 Dec 2026, over SSM, P36): every ERPNext container start copies the whole frappe-bench
  (about 3.3 GB) into its own layer for a few minutes. Recreates and restart loops (old start-up script, the
  watchdog's `compose up`, restarts in the heal) stacked these copies; a copy cut short by a full disk was left as
  an orphan no prune removes. Now: no watchdog; the heal only starts stopped containers and restarts the frontend;
  ERPNext containers stop after 3 failed restarts; the boot patch skips every compose step at 85% disk, and a
  10-minute cron (`disk-alarm`) stops the ERPNext stack at 90%. Deletes nothing.
- Disk full at boot (P35): cloud-init fails before any boot script or its own disk-grow step. `rescue` stops
  the server, moves its root volume to a small helper in the same zone, grows partition and file system there,
  drops the old start-up script, trims logs, moves the volume back and starts the server; the helper is
  terminated. No Docker daemon on the helper (it would start the apps); the boot patch prunes images afterwards.
- OpenConstructionERP's own AI spend cap (`TAKEOFF_AI_MAX_COST_USD`, $2 per 24 h by its price table) is raised
  to $30 for the full run by a compose override in the boot patch.
- Pilot results, F-012, 15 Dec 2026 (judge: pair, plain counting, 110 measured firm lines; counts only):

  | Tool | Ran | Found | Quantity right | Cost of run | Time |
  |---|---|---|---|---|---|
  | Bidwright | no: agent failed at start (P34) | - | - | $0 (meter) | 10 s |
  | OpenConstructionERP | 11 of 14 sheets (3 `provider_unavailable`) | 0 / 110 | 0 / 110 | 73,190 tokens; Console spend not read yet | 6 min |
  | Ours, v1a (older version, not a fair comparison yet), same judge set-up | yes | 86 / 110 | 39 / 110 | - | - |
  | Ours, E43 v12 d1/d2 (older version, not a fair comparison yet; laptop judge) | yes | - | 28 / 110, 29 / 110 | - | - |

  OpenConstructionERP's plan-read gave 61 lines: 57 room areas (23 with no area: no scale read) and 4 symbol
  counts; nothing a firm prices (walls, ceilings, boards) by item. Judge cost: $0.27 (OCE), $0.58 (control). The boot patch also found the disk full: each boot re-ran the original start-up script,
  which re-pulls every app's latest images; `DISK_CLEAN` now drops that script and unused images.

Where in the code: `trial/meter.py:cost`, `trial/meter.py:Usage`, `trial/meter.py:record`,
`trial/meter.py:Handler`, `trial/erpnext_aws.py:bidwright_meter`, `trial/testa.py:bidwright`,
`trial/testa.py:oce`, `trial/testa.py:bidwright_rows`, `trial/testa.py:oce_rows`, `trial/testa.py:write_csv`, `trial/testa.py:points_per_metre`, `trial/testa.py:uk_unit`, `trial/testa.py:bidwright_setup`, `trial/testa.py:oce_uk_setup`,
`trial/testa.py:oce_estimator`,
`trial/testa_score.py:score_drawn`, `trial/testa_score.py:score_key`, `trial/testa_score.py:draft_from_csv`, `trial/testa_expected.py:main`,
`trial/testa_expected.py:approved`.

#### Test A results (W1.21, 15-17 Dec 2026)

Counts only. Old judge: F-0xx by builders-takeoff's pair judge (bands of the firm's measured lines), jobs 2 and 3
by our answer key v3 and `golden/judge.py` (word match; bands on matched fit-a lines). Plain judge: builders-takeoff's
approved expected sets (F-007 set v1, F-012 set v2), node join, building level. Bands: within 10 / 25 / 50 %
(cumulative), over 50 %, unit mismatch, not found. Bidwright $ from our meter; OCE $ estimated from its own
plan-read tokens (its text-reading calls not counted). Run 1 = no set-up; set-up = UK units and item types (Bidwright)
or UK onboarding, cost database and AI estimator (OCE).

| Job (lines) | Tool, run | Old judge | Plain judge | $ | min | lines |
|---|---|---|---|---|---|---|
| F-007 (56; 55) | Bidwright run 1 | 2 / 19 / 19, 1, 27, 9 | 0 / 0 / 0, 0, 4, 51 | 5.47 | 26 | 114 |
| F-007 | Bidwright set-up | 16 / 31 / 35, 14, 2, 5 | 7 / 12 / 15, 3, 0, 37 | 8.60 | 37 | 118 |
| F-007 | Bidwright set-up run 2 | 12 / 32 / 43, 3, 5, 5 | 5 / 9 / 12, 2, 0, 41 | 8.79 | 46 | 135 |
| F-007 | OCE run 1 / run 2 / set-up | 0 / 0 / 0 (49, 48, 47 not found) | 0 / 0 / 0 (51-52 not found) | ~0.3 each | 8-12 | ~420 |
| F-012 (110; 113) | Bidwright run 1 | 5 / 5 / 8, 3, 81, 18 | 9 / 9 / 9, 0, 6, 98 | 9.17 | 43 | 146 |
| F-012 | Bidwright set-up | 20 / 30 / 52, 26, 18, 14 | 12 / 18 / 21, 6, 0, 86 | 13.05 | 42 | 150 |
| F-012 | Bidwright set-up run 2 | 13 / 18 / 26, 21, 41, 22 | 6 / 10 / 13, 6, 0, 94 | 8.66 | 32 | 146 |
| F-012 | OCE run 1 / run 2 | 0 / 0 / 0-1 (102, 94 not found) | 0 / 0 / 0-1 (110, 107) | ~0.9 each | 15-18 | ~430 |
| F-012 | ours v1a (older, not a fair comparison yet) | 24 / 39 / 44, 28, 14, 24 | 23 / 32 / 40, 6, 0, 67 | - | - | 245 |
| F-012 | control: Bidwright F-007 set-up output | 11 / 14 / 40, 26, 1, 43 | 7 / 13 / 23, 15, 0, 75 | - | - | 118 |
| F-007 | control: Bidwright F-012 set-up output | 8 / 19 / 30, 22, 0, 4 | 3 / 7 / 11, 16, 0, 28 | - | - | 150 |
| F-008 (45) | Bidwright run 1 | 2 / 3 / 4, 5, 30, 6 | - | 10.09 | 46 | 116 |
| F-008 | Bidwright set-up (item types from F-007 + F-012) | 12 / 19 / 25, 11, 3, 6 | no approved set | 12.32 | 48 | 180 |
| F-008 | Bidwright set-up run 2 (stopped by Florin, 17 Dec) | - | - | 2.61 | 9 | - |
| F-008 | OCE run 1 / run 2 | 0 / 0 / 1 and 0 / 0 / 0 (34, 24 not found) | - | ~1.5 each | 29-33 | ~1340 |
| job 2 (53 fit-a) | Bidwright run 1 | 0 / 1 / 2; 21 found >50 % or no qty; 30 not found (8 comparable) | - | 5.36 | 26 | 71 |
| job 2 | Bidwright set-up | 1 / 3 / 6; 25; 22 not found (14 comparable) | - | 6.28 | 31 | 107 |
| job 2 | Bidwright set-up run 2 | 0 / 0 / 2; 22; 29 not found (10 comparable) | - | 8.47 | 28 | 63 |
| job 2 | OCE run 1 / run 2 | 0 / 0 / 0; 32; 21 (12 comparable) | - | ~0.6 each | 10-13 | ~490 |
| job 3 (20 fit-a) | Bidwright run 1 | 0 / 0 / 0; 2 found; 18 not found | - | 16.40 | 60 | 48 |
| job 3 | Bidwright set-up (cut short: Console limit) | 12 found; 3 of 9 comparable within 10 % | - | ~11 | - | 140 |
| job 3 | OCE run 1 | failed twice (expired login, then OCE dropped the connection) | - | - | - | - |

Run-to-run noise seen: OCE F-008 found 13 then 21 (old judge); the same take-off judged twice moved 1 to 3 lines
(judge re-match). Bidwright set-up run 2 (17 Dec, same set-up, item types never from the job run) on F-007, F-012
and job 2: see the table and the conclusions below. The 16 Dec Console limit stop was lifted on 17 Dec (Florin, "try
now"). Florin stopped Bidwright on 17 Dec 2026: F-008 run 2 was stopped on the server after 9 min; job 3 was not
re-run. F-008 has no approved expected set, so it has the old judge only, and no wrong-house control (one would need
new judge spend).

Conclusions, each with what it rests on:
- OCE does not turn PDF drawings into quantities a firm prices: 0 within 25 % on every run (4 jobs, 9 runs, both
  judges). Its measured shapes carry no item names, its named items carry quantity 0, its estimator matched nothing.
  Solid.
- Bidwright out of the box measures in US estimating units (lump sum, each), so few quantities can be right (run 1,
  5 jobs, old judges: 19, 5, 3, 1, 0 within 25 %). Solid.
- With metric units and a list of item types from another job, Bidwright gets much closer: F-007 19 to 31 of 56,
  F-012 5 to 30 of 110, job 2 1 to 3 of 53 (old judges); plain judge F-007 0 to 12, F-012 9 to 18. Early (3 jobs,
  1 run each, noise not measured).
- Against our older take-off on F-012: ours 39 / Bidwright set-up 30 within 25 % (old judge), 32 / 18 (plain).
  Early (1 job; ours is an older version).
- A take-off of another house scores a good part of a right one (wrong-job controls, both ways, within 25 %):
  old judge 14 vs 30 on F-012, 19 vs 31 on F-007; plain judge 13 vs 18, 7 vs 12. Right beats wrong by about 1.5
  to 2 times, not more. Early (2 controls, 2 jobs): read scores against this floor, not against zero.
- Bidwright run 2 (UK set-up) on F-007 failed at once ($0): the trial-testA workspace's own usage limit was still
  reached on 16 Dec 2026 17:36 UTC after the organisation limit was raised; all other run 2s were not started.

Conclusions (17 Dec 2026). Old = old judge, plain = plain judge on an approved expected set; counts within 25 %.
Floor = the wrong-house control. Decision: the open-source tools are parked, not ruled out: low relevance
right now, no more spend on them; results stand ([ADR 0008](../../decisions/0008-open-source-takeoff-tools-parked.md)).

- In short: Bidwright with set-up sometimes gets near 40 % of lines within 25 %, is not steady run to run, and gets
  almost nothing on the second firm's job.
- Bidwright out of the box (no set-up): few right, in US units (19, 5, 3, 1, 0 within 25 % on 5 jobs, old). Solid.
- Bidwright with set-up is not good enough to measure for a firm. Job 2: 3 then 0 of 53 (old). F-012 run 2 sits
  at or below the wrong-house floor: old 18 vs 14, plain 10 vs 13. F-007: old 31 and 32 vs floor 19; plain 12 and
  9 vs floor 7. F-008 is the best result: 19 of 45 (old; unit mismatch 30 to 3; item types not from F-008), but
  one run, old judge only, no floor. Job 3 was not run again (stopped). Solid for job 2 and F-012 (2 runs each,
  both below or near the floor); early for F-007 and F-008.
- Run noise is large. Same drawings, same set-up: within 25 % halves from run 1 to run 2 on F-012 (30 to 18 old,
  18 to 10 plain) and on job 2 (3 to 0). Cause seen: the agent picks a different unit for the same line each run
  (unit mismatch 18 to 41 on F-012) while its overall unit mix stays the same. Solid for F-012 (one job, 2 runs,
  both judges agree); early as a general rule.
- Can Bidwright be fixed? Probably in part, by tighter instructions: the same Claude model does the reading inside.
  But fixing its measuring means building our own take-off inside its shell. Its value is its screens and estimate
  workflow, not its measuring. Guess, not tested.
- OpenConstructionERP: no usable quantities from PDF drawings, 0 within 25 % on every job and run (above). Solid.
  ERPNext has no take-off at all. Solid.
- Ours is not proven better. Only F-012, an older version, one run: plain 32 within 25 % vs Bidwright 18 then 10.
  Ours has run noise too, and has not been run on the second firm's jobs. Early.
- What would prove it (P38): our current version, 2 runs each on F-007, F-008, F-012, job 2 and job 3, the same plain
  judge (answer key v3 for jobs 2 and 3), the same wrong-house controls.
- Spend for test A: Bidwright $132.43 on our meter (all runs, pilot to 17 Dec, set-up catalogue reads included).
  OpenConstructionERP about $7, estimated from its plan-read tokens only (not confirmed). Judge and node-placing
  calls (about $0.3-1.1 each) were not summed. The Console's own spend total was not read: not confirmed.
