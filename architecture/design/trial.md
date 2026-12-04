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

Where in the code: `trial/erpnext_aws.py:launch`, `trial/erpnext_aws.py:user_data`, `trial/erpnext_aws.py:status`,
`trial/erpnext_aws.py:rotate`, `trial/erpnext_aws.py:teardown`. Company and mock users (one per commercial role, plus a learning agent; passwords in `/builders-lab/erpnext-trial/users`): `trial/erpnext_users.py:setup_company`, `trial/erpnext_users.py:make_users`.
