"""Demo data for the Real Estate app: two projects (a residential compound in New Cairo and a chalet resort on the North Coast) with phases, buildings,
unit types, a launch price list applied to the units, payment plans, brokers, buyers from Egypt, Saudi Arabia and the UAE, a reservation with deposit,
sale contracts with installment schedules and broker commissions, post-dated cheques, a handover, rental contracts billed by the engine, and
maintenance requests (one under warranty, one invoiced to a tenant).

    bench --site mysite.localhost execute ledgerx_realestate.demo.run

Run ledgerx.demo.foundation first (company, cost centers, employees). Take a backup first.
Idempotent: every record is looked up by its natural key before it is created. Every step commits on its own and reports its result;
failures are logged in Error Log under titles starting 'Demo real estate'. Real Estate Settings holds a single company, so everything is invoiced in the
settings company (LedgerX Egypt unless another is already chosen). Invoices, payments, commissions and rent invoices are made by the app's own methods.
"""
import frappe
from frappe.utils import add_days, add_months, flt, getdate, nowdate

from ledgerx.shared import run_each
from ledgerx_realestate.engine import accounting, logic

EGYPT = "LedgerX Egypt"
NG, SB = "Nile Gardens Residence", "Sahel Bay Chalets"
# project, type, cost center, city, location, land m2, sales target, description
PROJECTS = [
	(NG, "Residential", "Cairo - LXE", "New Cairo", "Fifth Settlement, near the 90th Street", 42000, 650000000, "Gated compound of apartments, duplexes and a retail podium"),
	(SB, "Resort", "Alexandria - LXE", "North Coast", "Km 120 Alexandria-Matrouh road", 68000, 420000000, "Beachfront chalets with private gardens and a marina club"),
]
# phase, project, delivery offset in days
PHASES = [("Phase 1", NG, 540), ("Phase 1", SB, 700)]
# building, project, phase, floors, progress
BUILDINGS = [("Tower A", NG, 8, 62), ("Tower B", NG, 8, 48), ("Retail Podium", NG, 2, 70), ("Chalet Cluster 1", SB, 2, 35)]
# type, category, built m2, garden m2, bedrooms, bathrooms
UNIT_TYPES = [
	("2BR Apartment 120", "Apartment", 120, 0, 2, 2), ("3BR Apartment 165", "Apartment", 165, 0, 3, 3), ("Duplex 220 with Garden", "Duplex", 220, 60, 4, 4),
	("Retail Shop", "Shop", 70, 0, 0, 1), ("Chalet 90 with Garden", "Chalet", 90, 25, 2, 2),
]
# unit, project, building, floor, type, finishing, view, premium %
UNITS = [
	("A-101", NG, "Tower A", 1, "2BR Apartment 120", "Fully Finished", "Garden", 0), ("A-202", NG, "Tower A", 2, "2BR Apartment 120", "Fully Finished", "Garden", 2),
	("A-304", NG, "Tower A", 3, "3BR Apartment 165", "Semi Finished", "Lagoon", 3), ("A-405", NG, "Tower A", 4, "3BR Apartment 165", "Semi Finished", "Lagoon", 4),
	("B-102", NG, "Tower B", 1, "2BR Apartment 120", "Fully Finished", "Street", 0), ("B-201", NG, "Tower B", 2, "2BR Apartment 120", "Core and Shell", "Garden", 1),
	("B-302", NG, "Tower B", 3, "3BR Apartment 165", "Semi Finished", "Garden", 2), ("D-01", NG, "Tower A", 8, "Duplex 220 with Garden", "Fully Finished", "Panoramic", 6),
	("S-01", NG, "Retail Podium", 0, "Retail Shop", "Core and Shell", "Main road", 8), ("S-02", NG, "Retail Podium", 0, "Retail Shop", "Core and Shell", "Main road", 5),
	("C-01", SB, "Chalet Cluster 1", 1, "Chalet 90 with Garden", "Fully Finished", "Sea", 10), ("C-02", SB, "Chalet Cluster 1", 1, "Chalet 90 with Garden", "Fully Finished", "Sea", 8),
	("C-03", SB, "Chalet Cluster 1", 1, "Chalet 90 with Garden", "Fully Finished", "Lagoon", 4), ("C-04", SB, "Chalet Cluster 1", 2, "Chalet 90 with Garden", "Fully Finished", "Sea", 6),
]
PRICE_LISTS = {  # project -> unit type -> (per m2 built, per m2 garden)
	NG: {"2BR Apartment 120": (45000, 0), "3BR Apartment 165": (45000, 0), "Duplex 220 with Garden": (50000, 12000), "Retail Shop": (85000, 0)},
	SB: {"Chalet 90 with Garden": (55000, 15000)},
}
# plan, down %, delivery %, markup %, installments, interval months, first after months, deposit %, extras [(months, percent)]
PLANS = [
	("Five Years Quarterly", 10, 10, 12, 20, 3, 3, 5, [(12, 5)]),
	("Cash 100 Percent", 100, 0, 0, 1, 1, 1, 0, []),
]
# broker, type, phone, email, commission %
BROKERS = [
	("Capital Property Brokers", "Company", "+20 2 2418 7700", "sales@capitalbrokers.example", 2.0),
	("Hesham Adly", "Individual", "+20 100 765 4321", "hesham.adly@example.com", 1.5),
]
# key -> name, territory
CUSTOMERS = {
	"tamer": ("Tamer Hassan Elwan", "Egypt"), "rania": ("Rania Mahmoud Shawky", "Egypt"), "fahad": ("Fahad Nasser Al-Rashid", "Saudi Arabia"),
	"mansour": ("Mansour Saeed Al-Dhaheri", "United Arab Emirates"), "ghada": ("Ghada Samy Fawzy", "Egypt"), "omar": ("Omar Tarek Hamdy", "Egypt"),
}
# key, unit, customer, days of deposit validity, deposit
RESERVATIONS = [("r1", "A-101", "tamer", 10, 100000), ("r2", "C-03", "mansour", 10, 50000)]
# key, unit, customer, reservation key, contract date offset, plan, broker, discount, payment mode: ("down", share) | ("full",)
CONTRACTS = [
	("c1", "A-101", "tamer", "r1", 0, "Five Years Quarterly", "Capital Property Brokers", 100000, ("down", 1.0)),
	("c2", "A-304", "rania", None, -40, "Five Years Quarterly", "Hesham Adly", 0, ("down", 0.6)),
	("c3", "D-01", "fahad", None, -25, "Cash 100 Percent", None, 150000, ("full",)),
]
# contract key, cheque number, bank, installment index
CHEQUES = [("c1", "EG-4412-0001", "Banque Misr", 0, "clear"), ("c1", "EG-4412-0002", "Banque Misr", 1, "hold")]
# key, unit, tenant, monthly rent, increase %, deposit, start (months back), length in months
LEASES = [("l1", "S-01", "ghada", 18000, 5, 36000, 3, 12), ("l2", "B-102", "omar", 22000, 5, 44000, 1, 12)]
HANDOVER_CHECKS = ["Doors and windows", "Electrical points and switches", "Plumbing and sanitary", "Walls and paint", "Floors and tiles", "Kitchen", "Air conditioning", "Meters"]
# key, unit, customer key (None = unit owner), category, priority, status, description, cost, charge
MAINTENANCE = [
	("m1", "D-01", None, "Plumbing", "High", "Assigned", "Slow leak under the kitchen sink, found during the first week after handover", 0, 0),
	("m2", "S-01", "ghada", "Air Conditioning", "Normal", "Done", "Shop air conditioner not cooling; gas refill and fan motor replaced by the tenant's request", 1200, 1500),
]


def _say(msg):
	print(msg)


def _insert(doc):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def _company():
	return frappe.db.get_single_value("Real Estate Settings", "company")


def _mode(company):
	"""'Cash' when it has an account for the company, else a demo mode created with the company's default cash account."""
	if frappe.db.exists("Mode of Payment Account", {"parent": "Cash", "company": company}):
		return "Cash"
	acct = frappe.db.get_value("Company", company, "default_cash_account")
	if not acct:
		frappe.throw(f"Company {company} has no default cash account")
	if not frappe.db.exists("Mode of Payment", "Demo Cash"):
		_insert({"doctype": "Mode of Payment", "mode_of_payment": "Demo Cash", "type": "Cash", "enabled": 1})
	mode = frappe.get_doc("Mode of Payment", "Demo Cash")
	if not any(r.company == company for r in mode.accounts):
		mode.append("accounts", {"company": company, "default_account": acct})
		mode.save(ignore_permissions=True)
	return "Demo Cash"


def _employees():
	return frappe.get_all("Employee", filters={"company": _company(), "status": "Active"}, pluck="name", order_by="name", limit_page_length=12)


def _salesman():
	return frappe.db.get_value("Employee", {"company": _company(), "status": "Active", "designation": "Sales Executive"}, "name") or (_employees() or [None])[0]


def _cost_center(cc):
	return cc if frappe.db.exists("Cost Center", cc) else frappe.db.get_value("Cost Center", {"company": _company(), "is_group": 0}, "name")


def _account(company, name, parent_name, account_type=None):
	abbr = frappe.db.get_value("Company", company, "abbr")
	full = f"{name} - {abbr}"
	if frappe.db.exists("Account", full):
		return full
	parent = frappe.db.get_value("Account", {"company": company, "account_name": parent_name, "is_group": 1}, "name")
	if not parent:
		frappe.throw(f"Account group {parent_name} not found for {company}")
	_insert({"doctype": "Account", "account_name": name, "company": company, "parent_account": parent, "is_group": 0, "account_type": account_type})
	return full


# ------------------------------------------------------------------ settings and masters
def _settings(_x):
	"""Fill Real Estate Settings only where empty (percentages count as empty at 0)."""
	s = frappe.get_doc("Real Estate Settings")
	if not s.company and frappe.db.exists("Company", EGYPT):
		s.company = EGYPT
	if not s.company:
		frappe.throw("Set a Company in Real Estate Settings first")
	income = frappe.db.get_value("Company", s.company, "default_income_account")
	for f in ("sales_income_account", "rental_income_account", "service_income_account", "maintenance_income_account", "late_fee_income_account"):
		if not s.get(f):
			s.set(f, income)
	if not s.deposit_account:
		s.deposit_account = _account(s.company, "Maintenance Deposits Held", "Current Liabilities")
	if not s.commission_expense_account:
		s.commission_expense_account = _account(s.company, "Broker Commissions", "Indirect Expenses")
	if flt(s.vat_rate) and not s.vat_account:
		s.vat_account = _account(s.company, "Real Estate VAT Payable", "Duties and Taxes", "Tax")
	if not s.salary_component and frappe.db.exists("Salary Component", "Real Estate Commission"):
		s.salary_component = "Real Estate Commission"
	for field, v in (("commission_pct", 2), ("salesman_commission_pct", 0.25), ("commission_due_pct", 10), ("late_fee_pct", 1), ("grace_days", 10), ("warranty_months", 12), ("reservation_days", 7)):
		if not flt(s.get(field)):
			s.set(field, v)
	s.flags.ignore_mandatory = True
	s.save(ignore_permissions=True)
	frappe.clear_document_cache("Real Estate Settings", "Real Estate Settings")
	frappe.clear_cache(doctype="Real Estate Settings")


def _broker(name):
	_n, kind, phone, email, pct = next(b for b in BROKERS if b[0] == name)
	if not frappe.db.exists("Supplier", name):
		group = "Distributor" if frappe.db.exists("Supplier Group", "Distributor") else frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")
		_insert({"doctype": "Supplier", "supplier_name": name, "supplier_group": group, "supplier_type": kind})
	if not frappe.db.exists("Real Estate Broker", name):
		_insert({"doctype": "Real Estate Broker", "broker_name": name, "broker_type": kind, "phone": phone, "email": email, "commission_pct": pct, "active": 1, "supplier": name})


def _customer(key):
	name, territory = CUSTOMERS[key]
	if not frappe.db.exists("Customer", name):
		group = "Individual" if frappe.db.exists("Customer Group", "Individual") else frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
		_insert({"doctype": "Customer", "customer_name": name, "customer_type": "Individual", "customer_group": group, "territory": territory})


def _project(name):
	_n, kind, cc, city, location, land, target, desc = next(p for p in PROJECTS if p[0] == name)
	if frappe.db.exists("Real Estate Project", name):
		return
	_insert({"doctype": "Real Estate Project", "project_name": name, "project_type": kind, "status": "Selling", "cost_center": _cost_center(cc), "manager": (_employees() or [None])[0],
		"start_date": add_days(nowdate(), -300), "expected_end_date": add_days(nowdate(), 700), "sales_target": target, "city": city, "location": location,
		"land_area": land, "description": desc})


def _phase_id(project):
	return f"{project}-Phase 1"


def _phase(i):
	name, project, days = PHASES[int(i)]
	if not frappe.db.exists("Project Phase", _phase_id(project)):
		_insert({"doctype": "Project Phase", "phase_name": name, "project": project, "status": "Under Construction", "start_date": add_days(nowdate(), -300),
			"delivery_date": add_days(nowdate(), days)})


def _building_id(project, name):
	return f"{project}-{name}"


def _building(i):
	name, project, floors, progress = BUILDINGS[int(i)]
	if not frappe.db.exists("Building", _building_id(project, name)):
		_insert({"doctype": "Building", "building_name": name, "project": project, "phase": _phase_id(project), "floors": floors, "status": "Under Construction", "progress_pct": progress})


def _unit_type(name):
	_n, cat, built, garden, beds, baths = next(t for t in UNIT_TYPES if t[0] == name)
	if not frappe.db.exists("Unit Type", name):
		_insert({"doctype": "Unit Type", "type_name": name, "category": cat, "area_built": built, "area_garden": garden, "bedrooms": beds, "bathrooms": baths})


def _unit_id(number):
	project = next(u[1] for u in UNITS if u[0] == number)
	return f"{project}-{number}"


def _unit(number):
	_n, project, building, floor, utype, finishing, view, premium = next(u for u in UNITS if u[0] == number)
	if frappe.db.exists("Property Unit", _unit_id(number)):
		return
	t = next(x for x in UNIT_TYPES if x[0] == utype)
	_insert({"doctype": "Property Unit", "unit_number": number, "project": project, "status": "Available", "phase": _phase_id(project), "building": _building_id(project, building),
		"floor": floor, "unit_type": utype, "category": t[1], "finishing": finishing, "view": view, "area_built": t[2], "area_garden": t[3], "bedrooms": t[4], "bathrooms": t[5],
		"premium_pct": premium})


def _price_list(project):
	name = f"{project}-Launch 2026"
	if not frappe.db.exists("Unit Price List", name):
		_insert({"doctype": "Unit Price List", "title": "Launch 2026", "project": project, "effective_from": add_days(nowdate(), -120), "active": 1,
			"rows": [{"unit_type": t, "per_m2": p[0], "garden_per_m2": p[1]} for t, p in PRICE_LISTS[project].items()]})
	if any(not flt(p) for p in frappe.get_all("Property Unit", filters={"project": project, "status": "Available"}, pluck="list_price")):
		frappe.get_doc("Unit Price List", name).apply()


def _plan(name):
	_n, down, delivery, markup, count, interval, first, deposit, extras = next(p for p in PLANS if p[0] == name)
	if not frappe.db.exists("Payment Plan", name):
		_insert({"doctype": "Payment Plan", "plan_name": name, "active": 1, "down_payment_pct": down, "delivery_pct": delivery, "markup_pct": markup, "installments": count,
			"interval_months": interval, "first_after_months": first, "maintenance_deposit_pct": deposit, "extras": [{"months": m, "percent": p} for m, p in extras]})


# ------------------------------------------------------------------ sales
def _reservation_id(key):
	_k, unit, cust, _d, _a = next(r for r in RESERVATIONS if r[0] == key)
	return frappe.db.get_value("Unit Reservation", {"unit": _unit_id(unit), "customer": CUSTOMERS[cust][0], "status": ["in", ["Active", "Converted"]]}, "name")


def _reservation(key):
	_k, unit, cust, days, deposit = next(r for r in RESERVATIONS if r[0] == key)
	name = _reservation_id(key)
	if not name:
		name = _insert({"doctype": "Unit Reservation", "naming_series": "RES-.YYYY.-.#####", "unit": _unit_id(unit), "customer": CUSTOMERS[cust][0], "status": "Active",
			"valid_until": add_days(nowdate(), days), "notes": "Demo reservation"}).name
	res = frappe.get_doc("Unit Reservation", name)
	if not res.deposit_entry and res.status == "Active":
		res.receive_deposit(_mode(_company()), deposit, reference=f"DEMO-DEP-{key}")


def _contract_id(key):
	_k, unit, cust, *_r = next(c for c in CONTRACTS if c[0] == key)
	return frappe.db.get_value("Unit Contract", {"unit": _unit_id(unit), "customer": CUSTOMERS[cust][0], "status": ["!=", "Cancelled"]}, "name")


def _pay_once(contract, ref, amount):
	if amount > 0.005 and not frappe.db.exists("Payment Entry", {"reference_no": ref, "docstatus": 1}):
		contract.receive_payment(_mode(_company()), amount, reference=ref)


def _contract(key):
	_k, unit, cust, rkey, offset, plan, broker, discount, pay = next(c for c in CONTRACTS if c[0] == key)
	name = _contract_id(key)
	if not name:
		doc = {"doctype": "Unit Contract", "naming_series": "CON-.YYYY.-.#####", "unit": _unit_id(unit), "customer": CUSTOMERS[cust][0], "status": "Draft",
			"contract_date": add_days(nowdate(), offset), "payment_plan": plan, "discount": discount, "salesman": _salesman(), "broker": broker,
			"delivery_date": frappe.db.get_value("Project Phase", _phase_id(next(u[1] for u in UNITS if u[0] == unit)), "delivery_date")}
		if rkey:
			doc["reservation"] = _reservation_id(rkey)
		name = _insert(doc).name
	c = frappe.get_doc("Unit Contract", name)
	if c.status == "Draft":
		c.confirm()
		c.reload()
	if c.status not in ("Active", "Delivered"):
		return
	deposit = flt(frappe.db.get_value("Unit Reservation", c.reservation, "deposit")) if c.reservation else 0
	if pay[0] == "down":
		first = c.schedule[0].amount
		out = flt(frappe.db.get_value("Sales Invoice", c.sales_invoice, "outstanding_amount"))
		_pay_once(c, f"DEMO-{key}-DOWN", min(round(flt(first) * pay[1] - deposit, 2), out))
	else:
		_pay_once(c, f"DEMO-{key}-FULL", flt(frappe.db.get_value("Sales Invoice", c.sales_invoice, "outstanding_amount")))


def _cheque(i):
	ckey, number, bank, idx, action = CHEQUES[int(i)]
	if frappe.db.exists("Post Dated Cheque", {"cheque_number": number}):
		return
	c = frappe.get_doc("Unit Contract", _contract_id(ckey))
	rows = [r for r in c.schedule if flt(r.amount) and r.idx > 1]  # after the down payment, in date order: the first installments
	row = rows[idx]
	chq = _insert({"doctype": "Post Dated Cheque", "contract": c.name, "customer": c.customer, "cheque_number": number, "bank": bank, "due_date": row.due_date,
		"amount": row.amount, "status": "Received", "notes": "Demo post-dated cheque"})
	if action == "clear":
		chq.deposit()
		chq.clear(_mode(_company()))


def _commissions(key):
	"""Brokers are paid once the customer has paid the share set in the settings: mark the commission due when it is, and pay it (a purchase invoice to the broker)."""
	name = _contract_id(key)
	c = frappe.get_doc("Unit Contract", name)
	if not c.broker:
		return
	pct = flt(accounting.settings().commission_due_pct)
	for com in frappe.get_all("Sales Commission", filters={"contract": name, "party_type": "Broker", "status": ["in", ["Pending", "Due"]]}, pluck="name"):
		if logic.commission_due(accounting.collected_pct(c.sales_invoice), 100, pct):
			doc = frappe.get_doc("Sales Commission", com)
			if doc.status == "Pending":
				doc.db_set("status", "Due")
			doc.pay()


def _handover(key):
	c = frappe.get_doc("Unit Contract", _contract_id(key))
	if frappe.db.exists("Unit Handover", {"contract": c.name, "status": ["!=", "Cancelled"]}):
		return
	h = _insert({"doctype": "Unit Handover", "naming_series": "HND-.YYYY.-.#####", "contract": c.name, "unit": c.unit, "customer": c.customer, "status": "Scheduled",
		"handover_date": nowdate(), "received_by": CUSTOMERS["fahad"][0], "keys": 3, "electricity_reading": 125, "water_reading": 9,
		"checklist": [{"item": it, "ok": 1} for it in HANDOVER_CHECKS],
		"defects": [{"description": "Small scratch on a kitchen cabinet door", "severity": "Minor", "fixed": 0}]})
	h.complete()


# ------------------------------------------------------------------ rentals and maintenance
def _lease(key):
	_k, unit, tenant, rent, increase, deposit, back, months = next(x for x in LEASES if x[0] == key)
	t = getdate(add_months(nowdate(), -back))
	start = t.replace(day=1)
	uid, cust = _unit_id(unit), CUSTOMERS[tenant][0]
	name = frappe.db.get_value("Property Rental Contract", {"unit": uid, "tenant": cust, "status": ["!=", "Cancelled"]}, "name")
	if not name:
		name = _insert({"doctype": "Property Rental Contract", "naming_series": "RNT-.YYYY.-.####", "unit": uid, "tenant": cust, "status": "Draft", "start_date": start,
			"end_date": add_days(add_months(start, months), -1), "monthly_rent": rent, "annual_increase_pct": increase, "security_deposit": deposit}).name
	lease = frappe.get_doc("Property Rental Contract", name)
	if lease.status == "Draft":
		lease.activate()
	if lease.status == "Active":
		if not lease.deposit_entry:
			lease.receive_deposit(_mode(_company()), reference=f"DEMO-LEASE-{key}")
		lease.reload()
		lease.bill_due()


def _maintenance(key):
	_k, unit, cust, cat, prio, status, desc, cost, charge = next(m for m in MAINTENANCE if m[0] == key)
	if frappe.db.exists("Property Maintenance Request", {"unit": _unit_id(unit), "description": desc}):
		return
	doc = {"doctype": "Property Maintenance Request", "naming_series": "MNT-.YYYY.-.#####", "unit": _unit_id(unit), "category": cat, "priority": prio, "status": status,
		"reported_on": add_days(nowdate(), -3), "description": desc, "assigned_employee": (_employees() or [None])[-1], "cost": cost, "charge": charge}
	if cust:
		doc["customer"] = CUSTOMERS[cust][0]
	if status == "Done":
		doc["resolution"] = "Repaired and tested with the tenant present"
	req = _insert(doc)
	if charge:
		req.invoice_owner()


def _idx(seq):
	return [str(i) for i in range(len(seq))]


STEPS = [
	("Settings and accounts", _settings, [1]),
	("Brokers", _broker, [b[0] for b in BROKERS]),
	("Buyers and tenants", _customer, list(CUSTOMERS)),
	("Projects", _project, [p[0] for p in PROJECTS]),
	("Phases", _phase, _idx(PHASES)),
	("Buildings", _building, _idx(BUILDINGS)),
	("Unit types", _unit_type, [t[0] for t in UNIT_TYPES]),
	("Units", _unit, [u[0] for u in UNITS]),
	("Price lists (applied to units)", _price_list, [NG, SB]),
	("Payment plans", _plan, [p[0] for p in PLANS]),
	("Reservations and deposits", _reservation, [r[0] for r in RESERVATIONS]),
	("Sale contracts and payments", _contract, [c[0] for c in CONTRACTS]),
	("Post-dated cheques", _cheque, _idx(CHEQUES)),
	("Broker commissions", _commissions, ["c1", "c2"]),
	("Handover", _handover, ["c3"]),
	("Rental contracts and rent invoices", _lease, [x[0] for x in LEASES]),
	("Maintenance requests", _maintenance, [m[0] for m in MAINTENANCE]),
]


def run():
	_say("Real estate demo data")
	failed_any = False
	for label, fn, items in STEPS:
		done, failed = run_each(items, fn, f"Demo real estate: {label}")
		failed_any = failed_any or bool(failed)
		_say(f"  {label}: {len(done)} ok, {len(failed)} failed")
	if failed_any:
		_say("Some steps failed. Open Error Log (titles start with 'Demo real estate') and send me the errors.")
	else:
		_say("Done. Open the Real Estate workspace: unit inventory, contracts and collection, installments due and the collection forecast are filled.")
