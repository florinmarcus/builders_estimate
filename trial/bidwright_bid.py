"""Mock rate library and one mock bid on the Bidwright trial site (W1.12). Mock data only; made-up rates.

  python3 trial/bidwright_bid.py          # make what is missing; re-runs make nothing new
  python3 trial/bidwright_bid.py --plan   # print the planned bid and its sums, no network

Run after `trial/bidwright_users.py`. Logs in as the mock estimator. Nothing is sent to anyone.
"""
import json
import sys

import bidwright_users as users

JOB = "J-002 Mock office fit-out"
CLIENT = "Mock Main Contractor Ltd"
LOCATION = "Mock Street, London (mock)"
WORKSHEET = "Fit-out"
TIER = "Regular"

MATERIALS = "Mock drylining materials"  # catalog: code -> (name, unit, cost)
MATERIAL_ITEMS = {
    "MAT-STUD70": ("C stud 70 mm", "m", 1.85),
    "MAT-TRACK72": ("U track 72 mm", "m", 1.60),
    "MAT-PB125": ("Plasterboard 12.5 mm", "m2", 3.20),
    "MAT-INS50": ("Acoustic insulation 50 mm", "m2", 2.90),
    "MAT-MFGRID": ("MF ceiling grid and board", "m2", 9.80),
    "MAT-PAINT": ("Mist coat and two coats emulsion, materials", "m2", 1.10),
}
LABOUR = "Mock labour"  # catalog of trades; their hourly rates live in the ratebook
LABOUR_ITEMS = {"LAB-DRY": ("Dryliner", "hr", 28.00), "LAB-DEC": ("Decorator", "hr", 24.00)}
RATEBOOK = "Mock labour rates 2026"
UNITS_LIBRARY = "Mock fit-out labour units"  # code -> (name, output unit, hours per unit)
LABOUR_UNITS = {
    "LU-PART70": ("Metal stud partition 70 mm, boarded both sides", "m2", 0.55),
    "LU-MFCEIL": ("MF suspended plasterboard ceiling", "m2", 0.60),
    "LU-DECOR": ("Mist coat and two coats emulsion", "m2", 0.12),
}
ASSEMBLY = "Metal stud partition 70 mm, 1 x 12.5 mm board each side"
HEIGHT = 3.0  # m, the assembly's one parameter
ASSEMBLY_COMPONENTS = [  # (material code, Bidwright formula per m2 of partition, the same sum in Python)
    ("MAT-STUD70", "2.0", lambda h: 2.0),
    ("MAT-TRACK72", "2 / height", lambda h: 2 / h),
    ("MAT-PB125", "2 * 1.05", lambda h: 2 * 1.05),
    ("MAT-INS50", "1", lambda h: 1.0),
]
# Lines: (kind, name, qty, unit, cost per unit or labour unit code, catalog code)
LINES = [
    ("assembly", ASSEMBLY, 240, "m2", None, None),
    ("labour", "Partition labour", 240, "m2", "LU-PART70", "LAB-DRY"),
    ("material", "MF ceiling grid and board", 180, "m2", 9.80, "MAT-MFGRID"),
    ("labour", "MF ceiling labour", 180, "m2", "LU-MFCEIL", "LAB-DRY"),
    ("material", "Decoration materials", 570, "m2", 1.10, "MAT-PAINT"),
    ("labour", "Decoration labour", 570, "m2", "LU-DECOR", "LAB-DEC"),
    ("subcontract", "Door set FD30, supply and fit", 8, "nr", 340.00, None),
    ("other", "Preliminaries", 1, "item", 6000.00, None),
]
ADJUSTMENTS = [("Overheads", 0.08), ("Profit", 0.06)]  # each on the running total, in this order


def labour_rate(code: str) -> float:
    return LABOUR_ITEMS[code][2]


def assembly_rate(height: float = HEIGHT) -> float:
    """Material cost per m2 of partition from the assembly (no labour; that is its own line)."""
    return round(sum(qty(height) * MATERIAL_ITEMS[code][2] for code, _, qty in ASSEMBLY_COMPONENTS), 4)


def line_cost(line: tuple) -> float:
    kind, _, qty, _, rate, trade = line
    if kind == "assembly":
        return round(qty * assembly_rate(), 2)
    if kind == "labour":
        return round(qty * LABOUR_UNITS[rate][2] * labour_rate(trade), 2)
    return round(qty * rate, 2)


def totals() -> dict:
    direct = round(sum(line_cost(x) for x in LINES), 2)
    running, adds = direct, {}
    for name, pct in ADJUSTMENTS:
        adds[name] = round(running * pct, 2)
        running = round(running + adds[name], 2)
    return {"lines": {x[1]: line_cost(x) for x in LINES}, "direct": direct, **adds, "total": running}


class Bid:
    """Idempotent set-up through the API, as the mock estimator."""

    def __init__(self, api: users.Api):
        self.api = api

    def catalog(self, name: str, kind: str, items: dict) -> dict:
        cats = [c for c in self.api.call("GET", "/catalogs") if c["name"] == name]
        cat = cats[0] if cats else self.api.call("POST", "/catalogs", {"name": name, "kind": kind,
                                                                       "description": "Mock data, made-up costs"})
        have = {i["code"]: i for i in self.api.call("GET", f"/catalogs/{cat['id']}/items")}
        out = {}
        for code, (iname, unit, cost) in items.items():
            out[code] = have.get(code) or self.api.call("POST", f"/catalogs/{cat['id']}/items", {
                "code": code, "name": iname, "unit": unit, "unitCost": cost, "unitPrice": cost})
        return out

    def ratebook(self, labour: dict) -> tuple:
        books = [b for b in self.api.call("GET", "/api/rate-schedules") if b["name"] == RATEBOOK]
        book = books[0] if books else self.api.call("POST", "/api/rate-schedules", {
            "name": RATEBOOK, "category": "Labour", "description": "Mock hourly rates", "metadata": {"currency": "GBP"}})
        book = self.api.call("GET", f"/api/rate-schedules/{book['id']}")
        tier = next((t for t in book.get("tiers", []) if t["name"] == TIER), None)
        if not tier:
            tier = self.api.call("POST", f"/api/rate-schedules/{book['id']}/tiers", {"name": TIER, "multiplier": 1})
        have = {i.get("catalogItemId") for i in book.get("items", [])}
        for code, item in labour.items():
            if item["id"] not in have:
                self.api.call("POST", f"/api/rate-schedules/{book['id']}/items", {
                    "catalogItemId": item["id"], "rates": {tier["id"]: labour_rate(code)}})
        return book, tier

    def labour_units(self) -> dict:
        libs = [x for x in self.api.call("GET", "/api/labor-units/libraries") if x["name"] == UNITS_LIBRARY]
        lib = libs[0] if libs else self.api.call("POST", "/api/labor-units/libraries", {
            "name": UNITS_LIBRARY, "description": "Mock hours per unit", "discipline": "Interiors", "source": "manual"})
        have = {u.get("code"): u for u in self.api.call(
            "GET", f"/api/labor-units/units?libraryId={lib['id']}&limit=500")["units"]}
        out = {}
        for code, (name, uom, hours) in LABOUR_UNITS.items():
            out[code] = have.get(code) or self.api.call("POST", f"/api/labor-units/libraries/{lib['id']}/units", {
                "code": code, "name": name, "outputUom": uom, "hoursNormal": hours, "discipline": "Interiors",
                "entityCategoryType": "Labour"})
        return out

    def assembly(self, materials: dict) -> dict:
        found = [a for a in self.api.call("GET", "/api/assemblies") if a["name"] == ASSEMBLY]
        if found:
            return found[0]
        asm = self.api.call("POST", "/api/assemblies", {"name": ASSEMBLY, "code": "ASM-PART70", "unit": "m2",
                                                         "category": "Partitions",
                                                         "description": "Mock rate build-up per m2"})
        self.api.call("POST", f"/api/assemblies/{asm['id']}/parameters", {
            "key": "height", "label": "Partition height", "paramType": "number", "defaultValue": "3", "unit": "m"})
        for n, (code, expr, _) in enumerate(ASSEMBLY_COMPONENTS):
            self.api.call("POST", f"/api/assemblies/{asm['id']}/components", {
                "componentType": "catalog_item", "catalogItemId": materials[code]["id"], "quantityExpr": expr,
                "category": "Material", "sortOrder": n})
        return asm

    def workspace(self, pid: str) -> dict:
        return self.api.call("GET", f"/projects/{pid}/workspace")["workspace"]

    def project(self) -> dict:
        found = [p for p in self.api.call("GET", "/projects")["projects"] if p.get("name") == JOB]
        if found:
            return found[0]
        out = self.api.call("POST", "/projects", {"name": JOB, "clientName": CLIENT, "location": LOCATION,
                                                  "scope": "Mock interior fit-out: partitions, ceilings, decoration",
                                                  "creationMode": "manual"})
        return out.get("project", out)

    def run(self) -> dict:
        materials = self.catalog(MATERIALS, "material", MATERIAL_ITEMS)
        labour = self.catalog(LABOUR, "labor", LABOUR_ITEMS)
        book, tier = self.ratebook(labour)
        units = self.labour_units()
        asm = self.assembly(materials)
        proj = self.project()
        pid = proj["id"]
        # library rows made by API are not in the worksheet "Add" search until the index is rebuilt
        self.api.call("POST", f"/projects/{pid}/line-item-search/rebuild", {})
        ws = self.workspace(pid)
        sheet = next((w for w in ws["worksheets"] if w["name"] == WORKSHEET), None)
        if sheet and sheet["items"]:
            return {"project": pid, "made": False}
        if not ws.get("rateSchedules"):
            self.api.call("POST", f"/projects/{pid}/rate-schedules/import", {"scheduleId": book["id"]})
        if not sheet:
            self.api.call("POST", f"/projects/{pid}/worksheets", {"name": WORKSHEET})
            sheet = next(w for w in self.workspace(pid)["worksheets"] if w["name"] == WORKSHEET)
        sid = sheet["id"]
        # markups are the Overheads and Profit lines below, not a percentage on each line
        self.api.call("PATCH", f"/projects/{pid}/revisions/{ws['currentRevision']['id']}", {"defaultMarkup": 0})
        imported = self.api.call("GET", f"/projects/{pid}/rate-schedules")
        imported = imported.get("rateSchedules", imported) if isinstance(imported, dict) else imported
        rate_items = {i.get("catalogItemId") or i.get("code"): i for rs in imported for i in rs.get("items", [])}
        rev_tier = next(t for rs in imported for t in rs.get("tiers", []) if t["name"] == TIER)
        for n, (kind, name, qty, uom, rate, trade) in enumerate(LINES):
            if kind == "assembly":
                self.api.call("POST", f"/projects/{pid}/worksheets/{sid}/assemblies/insert", {
                    "assemblyId": asm["id"], "quantity": qty, "parameterValues": {"height": HEIGHT}})
                continue
            item = {"description": "", "quantity": qty, "uom": uom, "entityName": name, "markup": 0,
                    "sourceNotes": "Mock data, made-up rate", "lineOrder": n}
            if kind == "labour":
                ri = rate_items.get(labour[trade]["id"]) or rate_items.get(trade)
                item.update(category="Labour", entityType="Labour", rateScheduleItemId=ri["id"],
                            laborUnitId=units[rate]["id"], tierUnits={rev_tier["id"]: LABOUR_UNITS[rate][2]})
            elif kind == "material":
                item.update(category="Material", entityType="Material", cost=rate)
            elif kind == "subcontract":
                item.update(category="Subcontractor", entityType="Subcontractor", cost=rate)
            else:
                # "Other Charges" lines carry no cost (price only), which overstates margin; use a manual category
                item.update(category="Vendor Services", entityType="VendorService", cost=rate)
            self.api.call("POST", f"/projects/{pid}/worksheets/{sid}/items?response=delta", item)
        for n, (name, pct) in enumerate(ADJUSTMENTS):
            self.api.call("POST", f"/projects/{pid}/adjustments", {
                "name": name, "kind": "modifier", "pricingMode": "modifier", "financialCategory": name.lower(),
                "calculationBase": "cumulative", "percentage": pct, "show": "No", "order": n})
        return {"project": pid, "made": True}


def main() -> None:
    if "--plan" in sys.argv:
        print(json.dumps(totals(), indent=1))
        return
    ssm = users.erpnext_aws._ssm()
    stored = users.load_passwords(ssm)
    api = users.Api(users.api_url())
    api.login(users.email("estimator"), stored[users.email("estimator")])
    print(json.dumps(Bid(api).run()))


if __name__ == "__main__":
    main()
