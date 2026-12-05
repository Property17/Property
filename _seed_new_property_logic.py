# -*- coding: utf-8 -*-
"""Seed sample property data into new_property_logic. Run via odoo-bin shell."""
from datetime import date
from dateutil.relativedelta import relativedelta

print("=== Seeding new_property_logic ===")

Company = env.company
Partner = env["res.partner"]
Asset = env["account.asset"]
Tenant = env["tenant.partner"]
Tenancy = env["property.tenancy"]
Account = env["account.account"]
PropertyType = env["property.type"]
RentType = env["rent.type"]
Plan = env["account.analytic.plan"]
RentSchedule = env["tenancy.rent.schedule"]

# --- masters ---
ptype_map = {}
for name in ["Apartment", "Villa", "Office", "Shop"]:
    rec = PropertyType.search([("name", "=", name)], limit=1)
    if not rec:
        rec = PropertyType.create({"name": name})
    ptype_map[name] = rec

rent_types = []
for vals in [
    {"name": "1", "renttype": "Monthly", "sequence_in_view": 1},
    {"name": "3", "renttype": "Monthly", "sequence_in_view": 2},
    {"name": "6", "renttype": "Monthly", "sequence_in_view": 3},
    {"name": "1", "renttype": "Yearly", "sequence_in_view": 4},
]:
    rec = RentType.search(
        [("name", "=", vals["name"]), ("renttype", "=", vals["renttype"])], limit=1
    )
    if not rec:
        rec = RentType.create(vals)
    rent_types.append(rec)
rent_monthly = rent_types[0]

income = Account.search([("account_type", "=", "income")], limit=1)
expense = Account.search([("account_type", "=", "expense")], limit=1)
insurance = Account.search([("account_type", "=", "liability_current")], limit=1)
if not income or not expense:
    raise Exception("Missing income/expense accounts in chart of accounts")

plan = Plan.search([], limit=1)

# Property manager partner
manager = Partner.search([("name", "=", "Demo Property Manager")], limit=1)
if not manager:
    manager = Partner.create(
        {
            "name": "Demo Property Manager",
            "email": "manager.demo@property.local",
            "is_manager": True if "is_manager" in Partner._fields else False,
            "company_id": Company.id,
        }
    )
# mark as manager when field exists
if "is_manager" in Partner._fields and not manager.is_manager:
    manager.is_manager = True

# --- tenants ---
tenant_specs = [
    ("Ahmed Al-Rashid", "ahmed.tenant@property.local"),
    ("Sara Hassan", "sara.tenant@property.local"),
    ("Omar Trading LLC", "omar.tenant@property.local"),
]
tenants = []
for name, email in tenant_specs:
    existing = Tenant.search([("email", "=", email)], limit=1)
    if existing:
        tenants.append(existing)
        continue
    tenants.append(
        Tenant.with_context(tenant=True).create(
            {
                "name": name,
                "email": email,
                "tenant": True,
                "customer_rank": 1,
                "tenancy_insurance_id": insurance.id if insurance else False,
                "company_id": Company.id,
            }
        )
    )

# --- properties + units ---
def ensure_property(name, ptype, state, street, city, rent, units):
    prop = Asset.search(
        [("name", "=", name), ("is_property", "=", True), ("is_unit", "=", False)],
        limit=1,
    )
    vals = {
        "name": name,
        "is_property": True,
        "is_unit": False,
        "property_state": state,
        "street": street,
        "city": city,
        "type_id": ptype.id,
        "property_manager": manager.id,
        "income_acc_id": income.id,
        "expense_account_id": expense.id,
        "insurance_account_id": insurance.id if insurance else False,
        "rent_type_id": rent_monthly.id,
        "ground_rent": rent,
        "bedroom": "3",
        "bathroom": "2",
        "furnished": "full_furnished",
        "facing": "east",
        "company_id": Company.id,
        "original_value": rent * 100,
    }
    if not prop:
        prop = Asset.create(vals)
    else:
        prop.write({k: v for k, v in vals.items() if k != "name"})

    unit_recs = []
    for uname, urent in units:
        unit = Asset.search(
            [
                ("name", "=", uname),
                ("parent_property_id", "=", prop.id),
                ("is_unit", "=", True),
            ],
            limit=1,
        )
        uvals = {
            "name": uname,
            "is_property": True,
            "is_unit": True,
            "parent_property_id": prop.id,
            "property_state": "draft",
            "street": street,
            "city": city,
            "type_id": ptype.id,
            "property_manager": manager.id,
            "income_acc_id": income.id,
            "expense_account_id": expense.id,
            "insurance_account_id": insurance.id if insurance else False,
            "rent_type_id": rent_monthly.id,
            "ground_rent": urent,
            "bedroom": "2",
            "bathroom": "1",
            "furnished": "semi_furnished",
            "facing": "west",
            "company_id": Company.id,
            "original_value": urent * 80,
        }
        if not unit:
            unit = Asset.create(uvals)
        else:
            unit.write({k: v for k, v in uvals.items() if k != "name"})
        unit_recs.append(unit)
    return prop, unit_recs


prop1, units1 = ensure_property(
    "Palm Residences",
    ptype_map["Apartment"],
    "draft",
    "King Fahd Road",
    "Riyadh",
    12000,
    [("Palm Residences - Unit 101", 4500), ("Palm Residences - Unit 102", 4800)],
)
prop2, units2 = ensure_property(
    "Oasis Tower",
    ptype_map["Office"],
    "draft",
    "Olaya Street",
    "Riyadh",
    20000,
    [("Oasis Tower - Office 5A", 7500), ("Oasis Tower - Office 5B", 8200)],
)
prop3, units3 = ensure_property(
    "Garden Villa",
    ptype_map["Villa"],
    "draft",
    "Diplomatic Quarter",
    "Riyadh",
    18000,
    [("Garden Villa - Main House", 18000)],
)

# --- tenancies ---
today = date.today()


def ensure_tenancy(name, property_id, unit, tenant, rent, deposit, state="open"):
    rec = Tenancy.search([("name", "=", name)], limit=1)
    vals = {
        "name": name,
        "property_id": property_id.id,
        "unit_id": unit.id if unit else False,
        "tenant_id": tenant.id,
        "partner_id": tenant.parent_id.id,
        "property_manager_id": manager.id,
        "rent_type_id": rent_monthly.id,
        "date_start": today,
        "duration": 1,
        "rent": rent,
        "deposit": deposit,
        "state": state,
        "resident_type": "tenant_tenancy",
        "is_property": True,
        "company_id": Company.id,
        "plan_id": plan.id if plan else False,
        "schedule_start_from": "start_date",
    }
    if not rec:
        rec = Tenancy.create(vals)
    else:
        rec.write(vals)

    # rent schedules if empty
    if not rec.rent_schedule_ids:
        for i in range(6):
            RentSchedule.create(
                {
                    "tenancy_id": rec.id,
                    "start_date": today + relativedelta(months=i),
                    "amount": rent,
                    "currency_id": Company.currency_id.id,
                }
            )
    return rec


t1 = ensure_tenancy(
    "Tenancy - Palm 101 / Ahmed",
    prop1,
    units1[0],
    tenants[0],
    4500,
    4500,
    "open",
)
t2 = ensure_tenancy(
    "Tenancy - Oasis 5A / Sara",
    prop2,
    units2[0],
    tenants[1],
    7500,
    7500,
    "open",
)
t3 = ensure_tenancy(
    "Tenancy - Garden Villa / Omar",
    prop3,
    units3[0],
    tenants[2],
    18000,
    18000,
    "draft",
)

# mark leased units occupied-ish
for unit in (units1[0], units2[0], units3[0]):
    if unit.property_state == "draft":
        unit.property_state = "open"

env.cr.commit()

print(
    "OK:",
    "properties=%s" % Asset.search_count([("is_property", "=", True), ("is_unit", "=", False)]),
    "units=%s" % Asset.search_count([("is_unit", "=", True)]),
    "tenants=%s" % Tenant.search_count([]),
    "tenancies=%s" % Tenancy.search_count([]),
    "rent_types=%s" % RentType.search_count([]),
    "property_types=%s" % PropertyType.search_count([]),
)
print("Sample tenancies:", Tenancy.search([]).mapped("name"))
