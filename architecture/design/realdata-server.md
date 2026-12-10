# Real-data server (W2.38, ADR 0027)

One small AWS server, only for real rates and real jobs: ERPNext v16 and our app `be_estimating`, nothing else
([ADR 0027](../../decisions/0027-real-data-runs-on-its-own-small-aws-server.md)). The shared trial server keeps mock
data only. Part 1 (this doc, 10 Dec 2026): plan, price and script. **Nothing is launched until Florin OKs the price.**

```mermaid
flowchart LR
    you["estimator, Florin<br/>own logins"] -->|HTTPS 443| caddy["Caddy<br/>Let's Encrypt"]
    claude["Claude on the estimator's machine<br/>Estimate Assistant API user"] -->|HTTPS 443| caddy
    subgraph ec2["EC2 t3a.large, eu-west-2, tag builders-estimate-realdata<br/>firewall: 80 and 443 only, no SSH, IMDSv2, encrypted disk"]
        caddy -->|127.0.0.1:8080| erp["ERPNext v16.63.0<br/>+ be_estimating at a pinned commit"]
        erp --- db[("MariaDB")]
        cron["cron 02:17 UTC<br/>be-backup"] -->|bench backup --with-files| erp
    end
    ps[("Parameter Store<br/>/builders-lab/realdata/")] -->|admin password, backup key,<br/>bucket name| ec2
    cron -->|AES-256 file + SSE-S3| s3[("private jobs bucket<br/>realdata-backups/")]
    script["deploy/realdata_aws.py<br/>plan, launch, status, backup,<br/>restore-check, teardown"] -->|EC2 API, SSM Run Command| ec2
```

## Why a new folder

`deploy/realdata_aws.py`, not `trial/`: `trial/` is mock data only by rule, and this server holds real data. The
script is modelled on `trial/erpnext_aws.py` (same Caddy and sslip.io pattern, same pinned `pwd.yml` fixes) but has
its own tag, names, Parameter Store path and security set-up, so a trial command can never touch it.

## Size

- **t3a.large**: 2 vCPU, 8 GiB, plus 4 GB swap. ERPNext's Docker set-up runs about ten containers (MariaDB, two
  Redis, web, two workers, scheduler, socket.io, nginx). The trial ran it well on 8 GB (with two more apps).
  1-3 users is light; the burstable CPU's 30% baseline covers it.
- t3a (AMD) over t3 (Intel): same x86 images, 10% cheaper. Not t4g (ARM, cheaper): arm64 images for
  `frappe/erpnext:v16.63.0` not confirmed and not tested here.
- t3a.medium (4 GiB) would halve the server price; memory is tight for ERPNext plus a restore check, so it is a
  fallback, not the plan.
- Disk: 40 GB gp3, encrypted (ERPNext images about 3 GB, the database small, three local backups).

## Price (eu-west-2, USD, 730 hours a month)

Rates read 10 Dec 2026 from AWS's public price lists (publication 9 Dec 2026). The price list API
(`pricing:*`) is not allowed for our AWS user, so the public files were read instead:

- [1] EC2 on-demand: `b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/USD/current/ec2-ondemand-without-sec-sel/EU (London)/Linux/index.json`
- [2] EC2 reserved, 1 year, no upfront, standard: `.../ec2/USD/current/ec2-reservedinstance/1 year/No Upfront/EU (London)/Linux/Shared/index.json`
- [3] EBS gp3 and T3a CPU credits: `pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/eu-west-2/index.csv`
- [4] Public IPv4 (an Elastic IP in use is charged as one): `.../offers/v1.0/aws/AmazonVPC/current/eu-west-2/index.csv`
- [5] S3 Standard: `.../offers/v1.0/aws/AmazonS3/current/eu-west-2/index.json`
- [6] Data out: `.../offers/v1.0/aws/AWSDataTransfer/current/eu-west-2/index.csv` ($0.09/GB after the global free tier)
- [7] Exchange rate: ECB reference rates for 9 Dec 2026, USD 1.0880 and GBP 0.83390 per euro, so $1.3047 = £1.

| Item | Rate | t3a.large on-demand | t3a.large 1-year reserved | t3a.medium on-demand |
|---|---|---|---|---|
| Server | $0.085/h [1]; $0.0535/h reserved [2]; medium $0.0425/h [1] | $62.05 | $39.06 | $31.03 |
| Disk, 40 GB gp3 | $0.0928/GB-month [3] | $3.71 | $3.71 | $3.71 |
| Fixed IP (public IPv4) | $0.005/h [4] | $3.65 | $3.65 | $3.65 |
| Backups, S3, about 1.5 GB (guess: 30 x 50 MB) | $0.024/GB-month [5], PUTs $0.0053 per 1,000 | $0.04 | $0.04 | $0.04 |
| Data out, a few GB (guess) | inside the free 100 GB a month [6] | $0.00 | $0.00 | $0.00 |
| **Total a month** | | **$69.45 = £53.23** | **$46.46 = £35.61** | **$38.43 = £29.46** |

- Recommendation: **on-demand first** (no commitment while W2.38 runs one past job). If the firm keeps it, a
  1-year reserved instance (or an EC2 Instance Savings Plan) saves about $23 (£18) a month. Savings Plan rates were
  not read (the page needs a browser); that they match the reserved rate is not confirmed.
- Risk: T3a is "unlimited" by default. Running flat out above the 30% baseline costs $0.05 per vCPU-hour [3]
  (worst case about $51 a month more). Not expected at 1-3 users; proposed: an AWS Budgets alert at $80.
- Parameter Store standard parameters are free; SSM Run Command on EC2 has no charge (not re-checked today).
- The trial server (P9, about £55-70 a month) is a separate bill; tearing it down is Florin's call.

## Security set-up

- **Network**: security group opens 80 and 443 only (80 only for the Let's Encrypt check and the redirect to
  HTTPS). No SSH key, no port 22. ERPNext listens on 127.0.0.1:8080; Caddy ends HTTPS with a
  `Strict-Transport-Security` header and refuses Frappe's self sign-up path; the site's own sign-up is turned off.
- **Shell**: none by SSH. The `backup` and `restore-check` commands use SSM Run Command, which needs the
  instance's IAM role (below).
- **Disk** encrypted (EBS, AWS managed key). Termination protection on; `teardown --yes` turns it off after a
  last backup.
- **Instance metadata**: IMDSv2 only, hop limit 1, so Docker containers (the ERPNext code) cannot reach the
  instance role's keys; only the host's backup script can.
- **Secrets**: none in the user-data, git, chat or logs. `launch` makes two SecureString parameters if missing,
  from random bytes on this machine, never printed: `/builders-lab/realdata/admin-password` and
  `/builders-lab/realdata/backup-key`. The server reads them at boot or backup time with its role. The database
  root password is made on the server and stays there (`/opt/erpnext/.dbroot`, root only). API keys for the
  estimator and Claude's Estimate Assistant user go under `/builders-lab/realdata/api-keys/` (part 2). The setup
  script prints step names only, no `set -x`.
- **Backups**: daily at 02:17 UTC and once at the end of set-up: `bench backup --with-files`, tar, AES-256
  (`openssl enc -pbkdf2`, key from Parameter Store), uploaded with SSE-S3 to the private jobs bucket under
  `realdata-backups/`. The bucket name is not in git: it is read from the parameter
  `/builders-lab/realdata/backup-bucket`. The backup holds `site_config` (database password, encryption key), so the
  file encryption matters. Three newest encrypted copies stay on the server. `restore-check` restores the newest
  backup into a throwaway site on the same server, prints record counts only, then drops it.
- **App**: cloned from this public repo at a pinned commit (`APP_COMMIT`), checked after checkout, mounted
  read-only into the ERPNext containers; `pwd.yml` pinned to a `frappe_docker` commit and its sha256. `install-app`
  runs `be_estimating.install.after_install`: Estimator and Estimate Assistant roles, Commercial Rounding, the
  assistant's MCP role. The setup wizard (company name typed by hand, never in git) sets Commercial Rounding again
  through the `setup_wizard_complete` hook. The set-up prints the rounding method and both roles as CHECK lines.
- **Patching**: Ubuntu 24.04's unattended security upgrades stay on. ERPNext upgrades are a new pinned `pwd.yml`.
- **No model on the server** (rule 6): no AI keys, Frappe Flow not installed.

### Needs from an account admin before launch (Florin)

Our AWS user cannot make IAM roles (as P10; here P103). Before `launch`:

1. An IAM role and instance profile `builders-estimate-realdata` with: `AmazonSSMManagedInstanceCore`;
   `ssm:GetParameter` on `parameter/builders-lab/realdata/*`; `s3:PutObject`, `s3:GetObject` on
   `<jobs bucket>/realdata-backups/*` and `s3:ListBucket` on the bucket with prefix `realdata-backups/`.
2. For our user: `iam:PassRole` on that role; `ssm:SendCommand` (document `AWS-RunShellScript`, instances tagged
   `Project=builders-estimate-realdata`) and `ssm:GetCommandInvocation`; `s3:ListBucket` on that prefix (for
   `status`).
3. The parameter `/builders-lab/realdata/backup-bucket` (String) holding the jobs bucket's name. Optional:
   `/builders-lab/realdata/hostname` (below).
4. Proposed, not set: a lifecycle rule on `realdata-backups/` (keep 90 days), and an AWS Budgets alert at $80.

### Proposed, not applied: extra limits (P104)

- **Own domain, not sslip.io.** sslip.io is a free third-party DNS service. For real data, a name under the firm's
  own domain (one A record to the fixed IP) removes that service from the trust chain. The script uses it if
  `/builders-lab/realdata/hostname` is set.
- **Per-user IP limit** in Frappe (User, "Restrict IP") for Administrator and the estimator: their office or home
  IP. A firewall-wide IP limit is not proposed: Let's Encrypt needs port 80 from anywhere, and a claude.ai connector
  calls from Anthropic's addresses. Claude on the estimator's machine comes from the estimator's IP, so the
  assistant user can be limited the same way.
- **Two-factor login** (Frappe System Settings) for Administrator and the estimator.

## Commands

```
python3 deploy/realdata_aws.py plan                 # what launch makes, and the monthly price; no AWS calls
# (tests: tests/test_realdata_aws.py, no network)
python3 deploy/realdata_aws.py launch               # after Florin's OK and the admin's role: params, group, IP, server
python3 deploy/realdata_aws.py status               # server state, site ping, newest backup's age
python3 deploy/realdata_aws.py backup               # run the backup now (SSM); prints BACKUP lines only
python3 deploy/realdata_aws.py restore-check        # newest backup into a throwaway site; counts only
python3 deploy/realdata_aws.py teardown --yes       # last backup, then server, IP, group; parameters kept
```

`teardown` keeps the Parameter Store values: the backup key is needed to read old backups.

## Not yet (part 2, after Florin's OK)

- Launch, run the setup wizard by hand, make the estimator and assistant users and their API keys, run
  `restore-check`, then one past job end to end (W2.38).
- Not tried on AWS yet: the app on the bench by `PYTHONPATH` and a read-only mount (the local W2.34 check used a
  `.pth` file); `bench backup --backup-path` and the restore into a throwaway site (P102).

## Where in the code

`deploy/realdata_aws.py:plan`, `deploy/realdata_aws.py:monthly`, `deploy/realdata_aws.py:user_data`,
`deploy/realdata_aws.py:caddyfile`, `deploy/realdata_aws.py:compose_override`,
`deploy/realdata_aws.py:backup_script`, `deploy/realdata_aws.py:restore_check_script`,
`deploy/realdata_aws.py:sg_rules`, `deploy/realdata_aws.py:launch_spec`, `deploy/realdata_aws.py:launch`,
`deploy/realdata_aws.py:status`, `deploy/realdata_aws.py:backup`, `deploy/realdata_aws.py:restore_check`,
`deploy/realdata_aws.py:teardown`, `deploy/realdata_aws.py:markers`. Tests: `tests/test_realdata_aws.py`.
