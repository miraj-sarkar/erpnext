# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt

"""Tax setup, period lock, audit logging, SOP and UAT checklist for Cheer Health.

	bench --site frontend execute erpnext.setup.pharmacy_demo.controls.setup_controls

Safe to run on every boot: each step checks before it creates.
"""

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

from erpnext.setup.pharmacy_demo.common import COMPANY_ABBR, COMPANY_NAME
from erpnext.setup.pharmacy_demo.verify import account_by_number

LOCK_DATE = "2023-12-31"
SALES_TAX_RATE = 6  # State rate. Add the county surtax once the client confirms the county.

SOP = """<h3>Month-end routine: Cheer Health Inc</h3>
<ol>
<li>Import the Chase &hellip;8905 statement (Bank Statement Import) and run the bank rules.</li>
<li>Check the line count against the statement. Fix anything not matched; unsupported lines go to 2900 Suspense and onto the query list.</li>
<li>Open Bank Reconciliation for 1010. The difference to the statement closing balance must be 0.</li>
<li>Check 1090 Inter-account Transfers Clearing is 0, and review 2210 Payroll Clearing and 2900 Suspense.</li>
<li>Post the month-end ADM allocation journal (ADM costs split to RX, POS, 340B by that month's revenue). ADM must end at 0.</li>
<li>Run Trial Balance and the cost-centre Profit and Loss. The cost-centre P&amp;Ls must sum to the company P&amp;L.</li>
<li>Reviewer approves the reconciliation and journals (up to $10,000). Approver signs off larger ones.</li>
<li>Lock the month. Re-opening needs the Approver.</li>
</ol>
<p>Never delete a posted entry: reverse it and re-post. Attach support to every manual journal.</p>"""

UAT = [
	"Opening trial balance posted at 31 Dec 2021: Dr and Cr both 721,530.86; account 3050 is zero.",
	"Chase 8905 balance on 1 Jan 2022 is 148,921.64.",
	"Chase 8905 matches the statement at 30 Jun 2022 (155,686.20) and 30 Dec 2022 (135,419.41).",
	"Chase 8905 matches the statement at 30 Jun 2023 (86,944.76) and 29 Dec 2023 (87,091.96).",
	"Bank reconciliation difference is 0 for every month of FY2022 and FY2023.",
	"No income or expense line is missing a cost centre.",
	"The four cost-centre P&Ls sum to the company P&L.",
	"ADM has a zero balance after month-end allocation.",
	"Inter-account transfers clearing (1090) is zero at every month end.",
	"Suspense (2900) lines are all on the client query list.",
	"Florida sales tax template is applied to taxable front-store sales; prescription drugs are exempt.",
	"Balance sheet, income statement and trial balance run for FY2022 and FY2023 and tie.",
	"Accounts are frozen to 31 Dec 2023; only Accounts Manager can post before that date.",
	"Changes to the chart of accounts and bank rules appear in the document version history.",
]


def setup_controls():
	frappe.set_user("Administrator")
	if not frappe.db.exists("Company", COMPANY_NAME):
		print("Controls skipped: company is not loaded yet.")
		return
	_sales_tax()
	_contractor_group()
	_audit_logging()
	_lock_period()
	_sop()
	_uat()
	frappe.db.commit()
	print("Controls ready: tax, lock, audit, SOP, UAT")


def _sales_tax():
	account = account_by_number("2310")
	title = f"Florida Sales Tax {SALES_TAX_RATE}%"
	if not frappe.db.exists("Item Tax Template", {"title": title, "company": COMPANY_NAME}):
		frappe.get_doc(
			{
				"doctype": "Item Tax Template",
				"title": title,
				"company": COMPANY_NAME,
				"taxes": [{"tax_type": account, "tax_rate": SALES_TAX_RATE}],
			}
		).insert(ignore_permissions=True)
	if not frappe.db.exists("Sales Taxes and Charges Template", {"title": title, "company": COMPANY_NAME}):
		frappe.get_doc(
			{
				"doctype": "Sales Taxes and Charges Template",
				"title": title,
				"company": COMPANY_NAME,
				"taxes": [
					{
						"charge_type": "On Net Total",
						"account_head": account,
						"description": "Florida sales tax (state rate; add county surtax)",
						"rate": SALES_TAX_RATE,
					}
				],
			}
		).insert(ignore_permissions=True)


def _contractor_group():
	name = "Contractors (1099)"
	if not frappe.db.exists("Supplier Group", name):
		frappe.get_doc(
			{"doctype": "Supplier Group", "supplier_group_name": name, "parent_supplier_group": "All Supplier Groups"}
		).insert(ignore_permissions=True)


def _audit_logging():
	# Account and Journal Entry already track changes; add the bank rules.
	make_property_setter("Bank Transaction Rule", None, "track_changes", 1, "Check", for_doctype=True)


def _lock_period():
	company = frappe.get_doc("Company", COMPANY_NAME)
	company.accounts_frozen_till_date = LOCK_DATE
	if frappe.db.exists("Role", "Accounts Manager"):
		company.role_allowed_for_frozen_entries = "Accounts Manager"
	company.save(ignore_permissions=True)


def _sop():
	title = "Cheer Health month-end SOP"
	if frappe.db.exists("Note", title):
		return
	frappe.get_doc({"doctype": "Note", "title": title, "public": 1, "content": SOP}).insert(
		ignore_permissions=True
	)


def _uat():
	for number, test in enumerate(UAT, start=1):
		prefix = f"UAT {number}."
		if frappe.db.exists("ToDo", {"description": ["like", f"{prefix}%"]}):
			continue
		frappe.get_doc(
			{
				"doctype": "ToDo",
				"description": f"{prefix} {test}",
				"priority": "Medium",
				"status": "Open",
			}
		).insert(ignore_permissions=True)
