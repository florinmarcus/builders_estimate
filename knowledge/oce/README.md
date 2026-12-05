# OpenConstructionERP (OCE) trial

- **What:** a large open-source construction ERP (estimating, bill of quantities, take-off, tendering, site). We run
  v20.7.1 from its published image, for trials only. Mock data only.
- **URL:** https://oce.18-169-224-89.sslip.io (health: `/api/health`, API docs: `/docs`). Same trial EC2 as ERPNext
  and Bidwright (`trial/erpnext_aws.py`).
- **Licence:** AGPL-3.0 (a paid commercial licence exists; price not confirmed). Learn from it; do not copy its code.
- **Users:** one admin plus one mock user per commercial role, made by `trial/oce_users.py`. Emails are
  `<key>@example.com`. Passwords live only in AWS Parameter Store, SecureString `/builders-lab/oce-trial/users`
  (JSON, email -> password). Never in git, chat or logs.
- **Mock job:** "J-002 Mock office fit-out", bill "Tender bill (mock)", made by the same script.
- **Read next:** [guide.md](guide.md) (click paths per role, checked live), [our code study](../../research/oss-study-estimating.md),
  [glossary](../glossary.md).
