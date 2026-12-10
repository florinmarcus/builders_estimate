// Estimate form buttons (W2.36). The server decides everything (estimate.py, states.py); these only call it.
// Make draft Quotation: Approved, Estimator role. New revision: Issued. Nothing is ever sent from here.
const METHOD = "be_estimating.be_estimating.doctype.estimate.estimate.";

frappe.ui.form.on("Estimate", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Approved" && frappe.user.has_role("Estimator")) {
			frm.add_custom_button(__("Make draft Quotation"), () =>
				frappe.call({ method: METHOD + "make_quotation", args: { name: frm.doc.name }, freeze: true })
					.then((r) => { frm.reload_doc(); if (r.message) frappe.set_route("Form", "Quotation", r.message); }));
		}
		if (frm.doc.status === "Issued") {
			frm.disable_form();
			frm.add_custom_button(__("New revision"), () =>
				frappe.call({ method: METHOD + "new_revision", args: { name: frm.doc.name }, freeze: true })
					.then((r) => { if (r.message) frappe.set_route("Form", "Estimate", r.message); }));
		}
	},
});
