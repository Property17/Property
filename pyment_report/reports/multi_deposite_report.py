# -*- coding: utf-8 -*-
from odoo import api, models


class DepositeReportView(models.AbstractModel):
    _name = "report.pyment_report.mm_multi_deposite_report"
    _inherit = "pyment_report.receipt.mixin"
    _description = "Deposit Receipt"

    @api.model
    def _get_report_values(self, docids, data=None):
        return self._receipt_report_values(docids, is_deposit=True)
