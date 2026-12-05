# Bidwright trial site

Bidwright is an open-source estimating app for trade contractors (worksheets, assemblies, labour units, ratebooks,
proposal PDF; AI features need keys we do not put on the server). Trial copy on our shared EC2, mock data only:
firm "Mock Interiors Ltd", bid "J-002 Mock office fit-out".

- Web: https://bidwright.18-169-224-89.sslip.io (login broken in a normal browser until the Caddy `/api/*` fix; see the guide)
- API: https://bidwright-api.18-169-224-89.sslip.io (`/health`)
- Source: github.com/braedonsaunders/bidwright, commit `9cc8dfc15601f8470160db7efe3bd434fca9a401`. Licence AGPL-3.0-only: learn from it, never copy its code here.
- Users: 8 mock users `<key>@example.com`; passwords as one SecureString JSON (email -> password) in SSM `/builders-lab/bidwright-trial/users`. Never print them.
- Set-up: `python3 trial/bidwright_users.py`, then `python3 trial/bidwright_bid.py` (both re-runnable).
- [Role guide and click paths](guide.md), [code study](../../research/oss-study-estimating.md), [glossary](../glossary.md).
