# -*- coding: utf-8 -*-
from odoo import api, fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    show_tenancy_invoice_report_btn = fields.Boolean(
        compute='_compute_show_tenancy_report_buttons',
    )
    show_tenancy_deposit_report_btn = fields.Boolean(
        compute='_compute_show_tenancy_report_buttons',
    )

    @api.depends(
        'state', 'move_type', 'is_deposit_receive',
        'tenancy_id', 'new_tenancy_id',
    )
    def _compute_show_tenancy_report_buttons(self):
        for move in self:
            customer_posted = (
                move.move_type == 'out_invoice'
                and move.state == 'posted'
            )
            is_deposit = bool(getattr(move, 'is_deposit_receive', False))
            has_tenancy = bool(
                move.tenancy_id or getattr(move, 'new_tenancy_id', False)
            )
            move.show_tenancy_deposit_report_btn = customer_posted and is_deposit
            move.show_tenancy_invoice_report_btn = (
                customer_posted and not is_deposit and has_tenancy
            )

    def action_print_tenancy_invoice_report(self):
        self.ensure_one()
        return self.env.ref(
            'pyment_report.mm_multi_invoice_report_action',
        ).report_action(self.id)

    def action_print_tenancy_deposit_report(self):
        self.ensure_one()
        return self.env.ref(
            'pyment_report.mm_multi_deposite_report_action',
        ).report_action(self.id)