# -*- coding: utf-8 -*-
from odoo import api, models


class InvReportView(models.AbstractModel):
    _name = "report.pyment_report.mm_multi_invoice_report"
    _inherit = "pyment_report.receipt.mixin"
    _description = "Rent Receipt"

    @api.model
    def _get_report_values(self, docids, data=None):
        return self._receipt_report_values(docids, is_deposit=False)
