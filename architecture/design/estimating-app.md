# Estimating app inside ERPNext (W2.34 to W2.40)

Our own small Frappe app, `be_estimating`, for ERPNext v16
([ADR 0024](../../decisions/0024-build-our-own-small-estimating-app-inside-erpnext.md)). Step 1 of 5: the four
doctypes and a made-up mock job (W2.34). Step 2: a `validate` hook that sets every rate and amount in plain code on
each save (W2.35, [pricing on save](#pricing-on-save-w235)). Step 3: an Estimator role, a draft ERPNext Quotation
from an approved Estimate, and issued revisions frozen (W2.36, [approve, quote, freeze](#approve-quote-freeze-w236)).
Step 4: Claude, on the estimator's own machine and with the estimator's own login, fills Draft lines and the server
prices them (W2.37, [Claude fills Draft lines](#claude-fills-draft-lines-w237)). Since W2.40 Claude logs in as its
own API user with a narrow role, enforced on the server ([who can do what](#who-can-do-what-w240)).
No model on the server, no outbound calls, never sends anything (rules 5, 6).

```mermaid
erDiagram
    RATE_LIBRARY_ITEM ||--o{ BUILD_UP_ITEM : "used in"
    BUILD_UP ||--|{ BUILD_UP_ITEM : "rows (child table)"
    BUILD_UP ||--o{ ESTIMATE_LINE : "prices"
    ESTIMATE ||--o{ ESTIMATE_LINE : "lines (child table)"
    RATE_LIBRARY_ITEM }o--o| ITEM : "optional link, ERPNext"
    ESTIMATE }o--o| CUSTOMER : "optional link, ERPNext"
    ESTIMATE |o--o| QUOTATION : "quotation / be_estimate, ERPNext draft"
    RATE_LIBRARY_ITEM {
        Data code "name"
        Select kind "material labour plant subcontract"
        Select unit
        Currency rate "3 decimals"
        Float pack_size "3 decimals"
    }
    BUILD_UP {
        Data code "name"
        Select unit "output unit"
        Int version
    }
    BUILD_UP_ITEM {
        Link rate_library_item
        Float qty_per_unit "3 decimals"
        Percent waste_pct
        Select kind "from the item, on save"
        Select unit "from the item, on save"
        Float pack_size "from the item, on save"
    }
    ESTIMATE {
        Data job_ref
        Int revision "name is job_ref-Rrevision"
        Select status "Draft Approved Issued"
        Percent overheads_pct
        Percent profit_pct
        Link currency "always GBP"
        Link quotation "draft Quotation, read-only"
        Link revised_from "the issued revision copied"
        Currency grand_total "read-only"
        SmallText materials_to_order "read-only"
    }
    ESTIMATE_LINE {
        Data section
        Float qty
        Link build_up
        Data source_ref
        Select line_status "priced rate-only excluded TBC included"
        Check provisional_sum
        Currency rate "read-only, 3 decimals"
        Currency amount "read-only"
    }
```

## The doctypes

| Doctype | Kind | Named by | Holds |
|---|---|---|---|
| Rate Library Item | normal | `code` | one resource: kind, unit, rate (3 decimals), pack size and name, optional ERPNext Item, source, effective date, disabled (old rates kept) |
| Build-up | normal | `code` | output unit, version, rows of Build-up Item, note |
| Build-up Item | child of Build-up | - | rate library item, kind, unit and pack size (read-only, set from the item on save), qty per unit, waste %, note (e.g. "2 people x day rate") |
| Estimate | normal | `{job_ref}-R{revision}` | job ref and title, revision, status (Draft, Approved, Issued), date, customer, currency (always GBP), overheads %, profit %, markups shown (in rates, apart), lines, totals and materials to order (read-only), its draft Quotation and the revision it was copied from (read-only, W2.36) |
| Estimate Line | child of Estimate | - | section, ref, description, qty, unit, Build-up, line status, provisional sum flag and amount, source ref, confidence, note; cost rate, rate, amount (read-only) |

Terms mirror `src/builders_estimate/engine.py`: kinds (`KINDS`), units (`UNITS`), markups shown (`SHOW`), confidence
(sure, likely, guess), qty per unit, waste %, pack.

**Line status** (from the W2.31 gaps, [pricing test](../../research/erpnext-pricing-test.md) section 5): `priced`
(qty x rate counts in the total), `rate only` (a rate, no qty, never added), `excluded`, `TBC`, `included` (listed,
never added). A provisional sum is a flag plus its own amount, since the rate is read-only.

**Precision.** Rates are 3 decimal places (`precision: 3`): W2.31 showed ERPNext's default of 2 cuts the firm's rates
and drifts the total. Amounts and totals are to the penny (2), as `engine.py` `money`. Qty, qty per unit and pack
size are 3, as `qround`. Set on each field, so no site-wide currency setting is needed for the rates.

## Pricing on save (W2.35)

Every save of an Estimate recomputes every line and the totals. A rate, amount or total sent by the client (a form,
the REST API, Claude in W2.37) is never kept: it is overwritten from the Build-ups and the rate library. A Build-up
save fills each row's kind, unit and pack size from its rate library item and checks the rows.

```mermaid
flowchart TD
    S[Save Estimate] --> C[currency = GBP]
    C --> L[load the lines' Build-ups and their rate library items]
    L --> K{Build-ups fine?<br/>rows, items found,<br/>waste on materials only}
    K -- no --> X[stop the save:<br/>Cannot price, every problem listed]
    K -- yes --> E[each line in order]
    E --> PS{provisional sum?}
    PS -- yes --> PA{priced, no Build-up,<br/>amount above 0?}
    PA -- no --> X
    PA -- yes --> PV[amount = the estimator's sum<br/>never marked up]
    PS -- no --> ST{line status}
    ST -- excluded, TBC, included --> Z[no rate, no amount]
    ST -- rate only, priced --> U{unit empty or<br/>the Build-up's unit?}
    U -- no --> X
    U -- yes --> R[cost = sum of qty per unit x 1 + waste % x rate<br/>rate = cost x 1 + OH % x 1 + profit %, or cost if apart<br/>rate to 3 decimals, half up]
    R --> RO{rate only?}
    RO -- yes --> Z2[a rate, no amount]
    RO -- no --> Q{qty above 0?}
    Q -- no --> X
    Q -- yes --> A[amount = qty x rate, to the penny<br/>add its materials to the job's need]
    PV & Z & Z2 & A --> T[lines total = priced amounts + provisional sums]
    T --> M{markups shown}
    M -- in rates --> T1[overheads 0, profit 0]
    M -- apart --> T2[overheads = measured x OH %<br/>profit = measured + overheads x profit %<br/>each to the penny; provisional sums not marked up]
    T1 & T2 --> G[grand total = lines total + overheads + profit]
    G --> P[materials to order: need over the whole job,<br/>then whole packs, never per line]
    P --> W[write every rate, amount, total back]
```

The rules are `engine.py`'s, in the same order and rounding: Decimal maths (floats through their text), half up,
waste on materials only, `money` to the penny, whole packs over the job. Estimate sections have no subtotal field,
so there are no section subtotals. The maths is one pure module with no `frappe` import; the controllers only read
the records, call it and write the result back.

**One shared set of test cases (closes P88).** `tests/cases/pricing_cases.json` (mock numbers only) runs on both
`engine.py` `price` and the app's `price_estimate`. Both round a rate to 3 decimals and money to the penny, half up
([ADR 0026](../../decisions/0026-app-pricing-rules-and-a-narrow-role-for-claude.md), W2.39), so they agree to the
penny on every rate, amount, total, overheads, profit and pack count. Each case holds one answer.

**Differences from `engine.py`** (said, not hidden):

- Line status and provisional sums are app-only (W2.31 gaps); `engine.py` prices every line. A provisional sum is
  added at the estimator's amount and never marked up (P92, Florin to confirm).
- Prelims: `engine.py` adds a prelims block from `prelims.v1`; the app prices prelims as ordinary lines from a
  prelims Build-up (`PRE-SUP`).
- Currency: the app sets GBP on every save, as the rate library holds GBP rates only (P92).

Checked on 10 Dec 2026 on a local ERPNext v16.63.0 Docker site, containers removed after: the mock Estimate saved to
15,954.78; a forged rate 999 and amount 99,999 were overwritten (32.215, 3,865.80); a new Estimate sent with USD
saved as GBP; a provisional sum of 0, a unit that does not match its Build-up, and waste on a labour row were each
stopped; a Build-up row's kind, unit and pack size were filled from its item over the values sent.

## Approve, quote, freeze (W2.36)

An **Estimator** role (made by the app on install and migrate) is the only one that moves an Estimate out of Draft.
Other users with write access (Sales User, Sales Manager) edit Drafts only. All checks run on the server, in
`validate` and `on_trash`, so the REST API and the MCP server (W2.37) meet the same rules as the form.

```mermaid
stateDiagram-v2
    [*] --> Draft: new Estimate, or new revision
    Draft --> Draft: edit, any user<br/>with write
    Draft --> Approved: Estimator only
    Approved --> Draft: Estimator only<br/>status only, Quotation link cleared
    Approved --> Approved: Make draft Quotation<br/>Estimator only
    Approved --> Issued: Estimator only<br/>status only, needs its Quotation
    Issued --> [*]: frozen: no edit, no delete,<br/>never repriced
    Issued --> Draft: New revision:<br/>a copy as R+1, Draft
```

| Old status | New status | Who | What may change |
|---|---|---|---|
| (new) | Draft | any user with create | everything; a new Estimate is always Draft, with no Quotation |
| Draft | Draft | any user with write | everything (inputs); every number recomputed |
| Draft | Approved | Estimator | inputs too; priced on this save, then frozen |
| Approved | Draft | Estimator | the status only; the Quotation link is cleared |
| Approved | Issued | Estimator | the status only; a Quotation must be linked |
| Approved or Issued | the same | nobody | nothing; not repriced, even if the rate library changed |
| Issued | anything else | nobody | refused: make a new revision |

Approved and Issued Estimates cannot be deleted. "What may change" compares every field the doctype holds (inputs
and stored numbers, lines in order), so a forged rate on a frozen Estimate is refused, not overwritten.

**Make draft Quotation** (a button on an Approved Estimate, for an Estimator; the whitelisted method
`make_quotation`):

```mermaid
flowchart TD
    B[Make draft Quotation] --> R{Estimator?<br/>Approved?<br/>customer set?<br/>company in GBP?}
    R -- no --> X[refused, nothing made]
    R -- yes --> D[quotation dict from the stored numbers:<br/>never repriced]
    D --> I[one Quotation Item per priced line:<br/>qty, unit, the app's rate]
    D --> P[provisional sum: an item, qty 1,<br/>at the estimator's sum]
    D --> O{markups shown}
    O -- in rates --> O1[already in each rate:<br/>no extra row]
    O -- apart --> O2[two items: Overheads n%, Profit n%,<br/>at the Estimate's amounts]
    D --> T[terms: per section a heading, its subtotal,<br/>then Not priced: ref status: text<br/>for rate only, excluded, TBC, included;<br/>provisional sums named again]
    I & P & O1 & O2 & T --> F{a draft Quotation already<br/>points at this Estimate?}
    F -- yes --> U[replace its items and terms]
    F -- no --> N[insert a new one]
    U & N --> C{Quotation total = items added up<br/>with the site's rounding?}
    C -- no --> X2[refused, rolled back]
    C -- yes --> L[docstatus 0, never submitted, never emailed;<br/>Estimate.quotation and Quotation.be_estimate linked]
    L --> W{differs from the Estimate's<br/>grand total by half pennies?}
    W -- yes --> W1[a warning, and a Rounding line in the terms]
    W -- no --> W0[equal to the penny:<br/>the site is on Commercial Rounding,<br/>set on install and after the setup wizard]
```

- **Rates.** Each priced line goes in at its stored rate (3 decimals) and qty. The app sets the Quotation Item rate
  fields to 3 decimals (a Property Setter, on install and migrate); ERPNext's default of 2 would move the total by
  pennies (W2.31). The Quotation's rounded total is off, so it is not rounded to the pound.
- **Rounding.** ERPNext's amount is qty x rate to the penny, rounded by the site's rounding method (System
  Settings). "Commercial Rounding" is half-up, like the app, so the totals match. A new v16 site is set to banker's
  rounding: a half penny goes to even. On the mock job 85.5 m2 x £33.790 = £2,889.045 is £2,889.05 in the app and
  £2,889.04 in ERPNext, so the Quotation adds to £15,954.77 against £15,954.78. The app keeps its rates,
  checks the Quotation against the total it expects (`erpnext_app/be_estimating/quoting.py:row_amount`), and says
  the difference in a warning and in the terms. Since W2.39 the app's install sets the site to Commercial Rounding
  (`erpnext_app/be_estimating/install.py:set_half_up_rounding`) on install and again at the end of the setup wizard,
  which sets Banker's Rounding first (`erpnext_app/be_estimating/install.py:after_setup_wizard`). Not on migrate: a
  firm that sets it back keeps its choice. The warning and the terms line stay as a guard for such a site, or one installed before W2.39.
- **Overheads and profit.** "In rates": already in each line's rate, nothing more. "Apart": two Quotation Items,
  Overheads and Profit, at the Estimate's own amounts. Either way the Quotation total (before any tax) equals the
  Estimate's grand total, checked after the insert.
- **Lines not priced ride in the terms**, as [ADR 0022](../../decisions/0022-direction-2-blind-reader-chooses-items-plain-code-types-rates.md):
  one `Not priced: <ref> (<status>[, <rate> per <unit>]): <description> - <note>` paragraph each, no zero lines.
  A rate-only line keeps its rate in the paragraph.
- **Provisional sums** are an item (so the Quotation total is the Estimate's) and are named again in the terms as a
  provisional sum to be adjusted against the actual cost. A provisional sum only in the terms would leave the
  Quotation short of the Estimate.
- **Sections are headings in the terms**, each with its subtotal. ERPNext Quotation Items have no heading row, and
  Item Groups are shared master data (stock, reports), so a group per job section would fill them with one-off
  groups. The items keep the Estimate's order, so a section's lines stay together, each described `ref: text`.
- **One ERPNext Item** carries every line, `BE-EST-LINE` (non-stock), made the first time it is needed, with every
  unit the app uses at a conversion of 1 (m2 to Square Meter, nr to Nos, and so on). The real work is in each
  item's description, qty and unit. Its stock unit is its own UOM, `Estimate unit`, which allows fractions: ERPNext's
  Unit and Nos are whole-number only, and at a conversion of 1 a row of 85.5 m2 is 85.5 stock units.
- **Never sent.** The Quotation is inserted with docstatus 0. The app never submits it and never emails it; it is the
  estimator's to check, change and send by hand (rule 5).

**New revision** (a button on an Issued Estimate; the whitelisted method `new_revision`): copies the inputs and
lines into a new Draft, revision = the job's highest revision + 1 (R n+1 when n is the latest), today's date,
no Quotation, `revised_from` = the issued one. The copy is priced on its first save with today's rates.

## Claude fills Draft lines (W2.37)

Claude runs on the estimator's own machine, on the firm's own Claude plan. It reads the tender and writes Draft
lines with the estimator's own login. It sends only what a line is: quantity, unit, Build-up, section, description,
status, source ref. It never sends a rate or an amount. The server's `validate` prices every save (W2.35) and the
role and freeze rules apply (W2.36). No model runs on the server (rule 6).

```mermaid
sequenceDiagram
    actor E as Estimator
    participant C as Claude (estimator's machine)
    participant T as app_client.py
    participant S as ERPNext site<br/>(MCP /api/v2/mcp or REST /api/resource)
    participant V as Estimate.validate
    E->>C: tender text, "fill a Draft"
    C->>T: list_build_ups
    T->>S: list Build-up (estimator's API key)
    S-->>C: codes, titles, units
    C->>T: create_estimate, then put_lines(changes)
    T->>T: clean_line: refuse rate, amount, unknown field
    T->>S: GET Estimate; refuse if not Draft
    T->>S: PUT whole lines list (merge_lines)
    S->>V: check_change (role, freeze), then price
    V-->>S: rates, amounts, totals set by the server
    S-->>C: saved Draft with server totals
    C-->>E: "Draft J-...-R0 ready, 1 TBC line"
    Note over E,V: Only the estimator approves (Estimator role). Claude never approves, quotes or sends.
```

**MCP or REST.** Frappe v16 has an MCP server built in, at `/api/v2/mcp`, on by default
([ERPNext study, section 3](../../research/oss-study-erpnext.md#3-frappe-built-in-mcp-server), source F5, checked 10
Dec 2026). It has 13 tools. The four this tool uses are `list_documents`, `get_document`, `create_document` and
`update_document`. They call the same REST v2 code, so the permissions and hooks are the same. The client speaks
both (`--via rest`, the default, or `--via mcp`) and the server applies the same rules to each.

**Two ways for Claude to use it.**
1. Claude runs the client (`python3 -m builders_estimate.app_client ...`). The client refuses money fields before
   anything is sent. This is the way tested here.
2. Claude connects straight to the site's MCP server. The client's checks do not run. The server still prices every
   line and enforces the role and freeze rules. As the assistant user (W2.40) Claude sees 8 tools, not 13: no
   `call_method` or other method tools, and the role refuses delete and other doctypes. Example Claude Code
   `.mcp.json`, placeholders only, with the assistant user's key on the estimator's machine and never in git:

```json
{"mcpServers": {"erpnext": {"type": "http", "url": "https://SITE.example/api/v2/mcp",
  "headers": {"Authorization": "token ${BE_APP_API_KEY}:${BE_APP_API_SECRET}"}}}}
```

**Login.** In W2.37 Claude used the estimator's own API key. Since W2.40 Claude has its own user with only the
Estimate Assistant role and its own API key and secret (User, API Access, Generate Keys); the estimator keeps their
login for the desk ([who can do what](#who-can-do-what-w240)). The client reads the key from `BE_APP_URL`,
`BE_APP_API_KEY` and `BE_APP_API_SECRET`. It never prints or writes them (rule 7). OAuth (scope `mcp`) is advertised
by the site but was not tried (P98).

**Lines are sent whole.** Estimate Line is a child table, so `put_lines` reads the Estimate, merges the changes
(`merge_lines`: keep each row's name, inputs and provisional sum; drop rates and amounts) and saves the whole list.
A row not sent would be deleted, so the merge always sends every row (P97).

### The run (10 Dec 2026)

Local ERPNext v16.63.0 Docker site (frappe 16.65.0, port bound to 127.0.0.1), app and mock job loaded as above.
Two made-up users: an estimator (Estimator and Sales User roles) and a sales user (Sales User only), API keys made
on that site only. The keys lived in a scratch file outside the repo, mode 600, deleted after. Then the containers
and volumes were removed.

Made-up tender `J-W237`, second-floor office fit-out: (1) 70 mm metal stud partitions, 18.4 m run x 3.0 m = 55.2 m2;
(2) MF plasterboard ceiling, 142 m2; (3) 6 nr timber doorsets, ironmongery schedule to follow; (4) fire stopping
at partition heads by others; (5) site supervision, 3 weeks. Acting as Claude, the requests were:

| # | Request (no secrets) | Result |
|---|---|---|
| 1 | `build-ups` over REST and `--via mcp` (`list_documents` Build-up) | `EST-CEIMF`, `EST-PAR70`, `PRE-SUP`, both ways |
| 2 | `new J-W237 --title ...` (POST Estimate) | `J-W237-R0`, Draft, GBP, total 0 |
| 3 | `lines J-W237-R0 lines.json`: 5 lines, no rates | Saved. Server prices below; total £9,107.60 |
| 4 | Client change with `"rate": 1` | Refused by the client, nothing sent |
| 5 | Raw REST PUT: line 1.1 rate 1, cost rate 1, amount 1, grand total 1 | Saved, overwritten: rate 28.14, amount 1,553.33, total 9,107.60 |
| 6 | Raw MCP `update_document`: line 1.1 rate 999, amount 99999 | Saved, overwritten: same as 5 |
| 7 | Client `--via mcp`: line 1.1 qty 60, then back to 55.2 | 1,688.40 (total 9,242.67), then 1,553.33 (total 9,107.60) |
| 8 | Sales user: status Approved, REST and MCP | Refused: "only the Estimator role can move an Estimate from Draft to Approved" (REST HTTP 417; MCP `isError`) |
| 9 | MCP with no login | HTTP 401 |
| 10 | Estimator: status Approved | Approved |
| 11 | Client adds a line to the Approved Estimate | Refused by the client: "Claude writes Draft lines only" |
| 12 | Raw REST PUT on the Approved Estimate: line 1.1 qty 99 | Refused, HTTP 417: "Approved Estimate is frozen" |
| 13 | Estimator: back to Draft; read | Draft, total 9,107.60 |

Lines as the server priced them (rates 3 dp, W2.35). The same lines run through `erpnext_app/be_estimating/pricing.py:price_estimate` locally
gave the same rates, amounts and total.

| Ref | Section | Qty | Build-up | Status | Rate | Amount |
|---|---|---|---|---|---|---|
| 1.1 | Partitions | 55.2 m2 | EST-PAR70 | priced | 28.14 | 1,553.33 |
| 2.1 | Ceilings | 142 m2 | EST-CEIMF | priced | 29.516 | 4,191.27 |
| 3.1 | Doors | 6 nr | none in the library | TBC | 0 | 0 |
| 4.1 | Partitions | 0 | (fire stopping by others) | excluded | 0 | 0 |
| 5.1 | Preliminaries | 3 week | PRE-SUP | priced | 1,121.00 | 3,363.00 |

Claude marked the doorsets TBC with a note ("no doorset Build-up in the library; estimator to price") rather than
guessing a Build-up. The server also filled the materials to order (7 items, from the Build-ups).

**Not shown here.** The tender was read by the session that ran the client: one model, not a blind test of how well
Claude reads tenders (that is the evals' job, `architecture/design/evals.md`). Through a direct MCP connection,
Claude would have had the user's full desk rights, including `delete_document` and `call_method` (P99, closed by
W2.40).

## Who can do what (W2.40)

ADR 0026: Claude gets its own API user with one role, **Estimate Assistant**, and the server enforces it. The
estimator keeps their own login; Claude never uses it.

```mermaid
flowchart LR
    C[Claude<br/>assistant user] -->|REST or MCP| S{Server:<br/>role permissions,<br/>Estimate.validate,<br/>on_trash}
    E[Estimator] -->|desk, REST, MCP| S
    O[Sales User,<br/>Sales Manager] -->|desk| S
    S -->|read| L[Rate Library Item,<br/>Build-up]
    S -->|Draft lines only| D[Estimate: Draft]
    S -->|estimator only| A[Approve, overheads,<br/>profit, Quotation,<br/>new revision]
    S -.->|refused| X[delete, other doctypes,<br/>call_method]
```

| Action | Estimator | Estimate Assistant (Claude) | Sales User, Sales Manager |
|---|---|---|---|
| Read Rate Library Item, Build-up | yes (since W2.40, P96) | yes | as before |
| Create or change a Rate Library Item or Build-up | no | no | as before |
| Read an Estimate | yes | yes | yes |
| New Draft Estimate | yes | yes: job ref, title, revision, date, notes and lines only | yes |
| Add or change Draft lines | yes | yes: qty, unit, build-up, section, ref, description, status, provisional-sum flag, source ref, confidence, note | yes |
| Provisional sum amount | yes | no | yes |
| Overheads %, profit %, markups shown, status | yes | no | Draft only, no status move |
| Change an Approved or Issued Estimate | back to Draft only | no | no |
| Delete an Estimate | Draft only | no | no |
| Make a Quotation, new revision | yes | no | no |
| Any other doctype (Customer, User, Quotation...) | as their other roles | no (only its own User record, as every Frappe user) | as their roles |
| MCP tools | 13 | 8: no `call_method` or other method tools | 13 if they have desk access |

**How each is refused.**
- Role permissions (doctype JSON): Estimate Assistant has read, write and create on Estimate, read on Rate Library
  Item and Build-up, nothing else. Child tables (Estimate Line, Build-up Item) follow their parent. No delete,
  submit, email, print or other doctype.
- `Estimate.validate`: `check_assistant` refuses a change to a header field the estimator sets, a status other than
  Draft, a change to a non-Draft Estimate, and a provisional sum amount. `on_trash` refuses the assistant even on a
  Draft.
- `make_quotation` and `new_revision` check the Estimator role first, before reading the Estimate.
- The role has no desk access, so its user is a Website User. Frappe's MCP server lets such a user in only through
  the System Settings list "Additional Allowed MCP Roles", which the install fills, and then hides the 5 method
  tools.

**Can MCP tools be limited per user?** No setting for it. Seen on 10 Dec 2026 in frappe `version-16`
(in its `mcp` folder, `access.py` and `tools/__init__.py` → `registry`, read on raw.githubusercontent.com) and in the
running frappe 16.65.0: `enable_mcp` turns the whole server on or off; a user with "Desk User" gets all 13 tools;
a user let in only by an extra MCP role gets 8 (no `search_methods`, `get_method_schema`, `list_document_methods`,
`call_method`, `call_document_method`). `delete_document` cannot be turned off; role permissions refuse it.

**Install.** `ensure_setup` makes both roles and sets their desk access on install and migrate: Frappe's doctype
sync makes any role named in a doctype's permissions first, with desk access on (seen live). `allow_assistant_mcp`
adds the role to the MCP list on install only, by inserting the row: a System Settings save fails before the setup
wizard (language and time zone empty, seen live). The firm then makes the assistant user (only the Estimate
Assistant role) and its API key in the desk.

### The run (10 Dec 2026)

Local ERPNext v16.63.0 Docker site (frappe 16.65.0, port bound to 127.0.0.1), app and mock job loaded. Two made-up
users: `assistant@example.com` (Estimate Assistant only: Website User, no Desk User) and `estimator@example.com`
(Estimator only, no Sales User). Keys in a scratch file outside the repo, mode 600, deleted after. 39 checks, all as
expected:

| Who, how | Allowed | Refused (HTTP, message) |
|---|---|---|
| Assistant, REST | list Build-up, Rate Library Item, Estimate; read `MOCK-J01-R0`; add a Draft line; change its qty; new Draft Estimate `MOCK-J02` | overheads %, profit %, status Approved, markups shown, a line's provisional amount, profit % on a new Estimate (417, "the Estimate Assistant role cannot set ..."); delete (403, role permission); `make_quotation`, `new_revision` (403, "Only the Estimator role can ..."); create Build-up, Quotation, Customer; list Customer; read User Administrator (403) |
| Assistant, REST, User | lists only its own record | giving itself System Manager: ignored, Customer still 403 |
| Assistant, MCP | `tools/list`: 8 tools; `get_document` Estimate, `list_documents` Build-up, `update_document` a Draft line qty | `update_document` overheads % or status (`isError`, same messages); `delete_document`, `get_document` User, `create_document` Customer (`isError`, PermissionError); `list_documents` Customer (Insufficient Permission); `call_method` (404, "Unknown MCP tool") |
| Estimator (no Sales User), REST | list Build-up and Rate Library Item; read `EST-PAR70`; set profit % | none; MCP shows 13 tools |

Two install bugs were found and fixed in this run (above). Then, on a second new site (`bench new-site` with
erpnext and be_estimating): Estimate Assistant desk access 0, Estimator 1, the MCP list holds Estimate Assistant,
rounding Commercial. Containers, volumes and images were removed after.

## Why Estimate Line is a child table

Estimate Line is a child of Estimate (`istable`), not its own doctype:

- The lines belong to one revision. A child table is copied, frozen and deleted with its Estimate (W2.36 freezes
  an issued revision), so a line can never point at the wrong revision.
- W2.35's `validate` runs once on the Estimate and recomputes every line and the totals in one save, as
  `engine.py` `price` does for one request. No second hook on a line, no stale total.
- It is how ERPNext holds Quotation Items, so the W2.36 Estimate to Quotation step maps child row to child row.
- Cost: Claude (W2.37) writes lines by saving the Estimate with its whole lines list, not one line at a time, and
  permissions are per Estimate, not per line. Both are fine for a draft one estimator owns.

## The mock job

`erpnext_app/be_estimating/mock/mock_job.json`: 10 rate library items (7 copied from `evals/rates.mock.v1.json`,
3 made up: one with a 3-decimal rate, two prelims resources), 3 build-ups (`EST-PAR70`, `EST-CEIMF` as in the mock
library, `PRE-SUP` a prelims build-up with crew x rate notes), and one Estimate, `MOCK-J01-R0`, with 8 lines: every
line status, a rate-only line, a provisional sum, and four sections. All made up; no real firm, client or price.

It is **not** a Frappe fixture: Frappe loads every file in an app's `fixtures/` folder on install and migrate, so a
real site would get mock data. It loads only by hand, on a test site:

```
bench --site SITE install-app be_estimating
bench --site SITE import-doc apps/be_estimating/be_estimating/mock/mock_job.json
```

Checked on 10 Dec 2026 on a local ERPNext v16.63.0 Docker site (frappe_docker `pwd.yml`, local port only): the app
installed, the mock job loaded (10, 3, 1 records), the rate columns hold 0.125 exactly, and a second Estimate
revision was named `MOCK-J01-R1`. The containers were removed after. The app was put on the bench's Python path by
hand (a `.pth` file), as the container could not fetch `flit_core` for `pip install -e`.

Checked again on 10 Dec 2026 (W2.39), same set-up, mock company and customer: a new site is on "Banker's Rounding
(legacy)"; after `install-app` it is "Commercial Rounding". The setup wizard then set "Banker's Rounding", and the
Quotation came to £15,954.77 against the Estimate's £15,954.78, with the warning and the terms line (the guard
works). With the `setup_wizard_complete` hook added, on a second new site: Commercial Rounding after install and
after the wizard, and the draft Quotation is £15,954.78, the Estimate to the penny, with no warning. Containers,
volumes and images were removed after.

## Not yet (later items)

- W2.38 and on: see `requirements/workplan.md`.

## Where in the code

- App: `erpnext_app/pyproject.toml`, `erpnext_app/be_estimating/hooks.py` (no `fixtures` hook, no scheduler),
  `erpnext_app/be_estimating/modules.txt` (module BE Estimating).
- Doctypes, one folder each under `erpnext_app/be_estimating/be_estimating/doctype/`, a JSON definition and an
  controller: `erpnext_app/be_estimating/be_estimating/doctype/rate_library_item/rate_library_item.py:RateLibraryItem`,
  `erpnext_app/be_estimating/be_estimating/doctype/build_up/build_up.py:Buildup`,
  `erpnext_app/be_estimating/be_estimating/doctype/build_up_item/build_up_item.py:BuildupItem`,
  `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:Estimate`,
  `erpnext_app/be_estimating/be_estimating/doctype/estimate_line/estimate_line.py:EstimateLine`.
  Frappe names a controller class from the doctype with spaces and hyphens taken out, so Build-up is `Buildup`.
- Pricing (pure, no `frappe`): `erpnext_app/be_estimating/pricing.py:price_estimate` (lines and totals),
  `erpnext_app/be_estimating/pricing.py:cost_per_unit`, `erpnext_app/be_estimating/pricing.py:check_build_up`,
  `erpnext_app/be_estimating/pricing.py:materials_text`.
- States and freeze (pure, no `frappe`): `erpnext_app/be_estimating/states.py:check_change` (who may change what),
  `erpnext_app/be_estimating/states.py:rights` and `erpnext_app/be_estimating/states.py:check_assistant` (W2.40,
  what the Estimate Assistant may not change),
  `erpnext_app/be_estimating/states.py:snapshot` (the fields compared), `erpnext_app/be_estimating/states.py:can_delete`,
  `erpnext_app/be_estimating/states.py:next_revision`.
- Quotation (pure, no `frappe`): `erpnext_app/be_estimating/quoting.py:quotation_doc` (items and expected total),
  `erpnext_app/be_estimating/quoting.py:terms_html` (sections, not-priced lines, provisional sums),
  `erpnext_app/be_estimating/quoting.py:section_totals`, `erpnext_app/be_estimating/quoting.py:row_amount` (a row's
  amount with the site's rounding).
- Frappe glue: `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:Estimate` (`validate` calls
  `check_change` before pricing, `on_trash`), `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:make_quotation`,
  `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:new_revision`,
  `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:ensure_line_item`,
  `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:site_rounding`,
  `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:user_rights`,
  `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:require_estimator` (W2.40); the two buttons in
  `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.js`; install and migrate set-up (Estimator and Estimate Assistant roles,
  `Quotation.be_estimate` custom field, 3-decimal Quotation Item rates) in
  `erpnext_app/be_estimating/install.py:ensure_setup`; on install only, also Commercial Rounding:
  `erpnext_app/be_estimating/install.py:after_install`, `erpnext_app/be_estimating/install.py:after_setup_wizard`,
  `erpnext_app/be_estimating/install.py:set_half_up_rounding`, and the assistant's MCP access
  `erpnext_app/be_estimating/install.py:allow_assistant_mcp` (W2.40). Role permissions: each doctype's JSON.
- Thin controllers: `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:Estimate` (`validate`,
  `recompute`), with `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:load_build_ups` and
  `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:load_items`;
  `erpnext_app/be_estimating/be_estimating/doctype/build_up/build_up.py:Buildup` (`validate` fills the rows from the
  items).
- Mock job: `erpnext_app/be_estimating/mock/mock_job.json`.
- Claude's client (W2.37, runs on the estimator's machine, not the server): checks
  `src/builders_estimate/app_client.py:clean_line` (no money or unknown fields) and
  `src/builders_estimate/app_client.py:merge_lines` (the whole lines list); requests
  `src/builders_estimate/app_client.py:rest_request`, `src/builders_estimate/app_client.py:mcp_request`,
  `src/builders_estimate/app_client.py:mcp_result`, `src/builders_estimate/app_client.py:rest_error`; login
  `src/builders_estimate/app_client.py:Site`; calls `src/builders_estimate/app_client.py:list_build_ups`,
  `src/builders_estimate/app_client.py:get_estimate`, `src/builders_estimate/app_client.py:create_estimate`,
  `src/builders_estimate/app_client.py:put_lines`; command line `src/builders_estimate/app_client.py:main`.
- Tests (no Frappe needed): `tests/test_estimating_app.py` checks each doctype's JSON (fields, types, precision,
  options, links and child tables resolve, controllers' class names) and the mock job;
  `tests/test_pricing_cases.py` runs `tests/cases/pricing_cases.json` on `engine.py` and `pricing.py` and checks
  the line status, provisional sum and forged-rate rules; `tests/test_estimate_states.py` checks the freeze and role
  rules, the quotation dict and terms on the mock job, and the controllers' shape; `tests/test_app_client.py`
  checks the client with no network (money fields refused, merge, request shapes, errors, no secret in `repr`).
