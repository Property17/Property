# -*- coding: utf-8 -*-
from odoo import api, fields, models


class AccountAsset(models.Model):
    _inherit = 'account.asset'

    insurance_account_id = fields.Many2one(
        comodel_name='account.account',
        string='Insurance Account',
        domain="[('account_type', '=', 'liability_current')]",
        help='Deposit / insurance liability account for this property or unit.',
    )

    @api.onchange('parent_property_id')
    def parent_property_onchange(self):
        res = super().parent_property_onchange()
        parent = self.parent_property_id
        if parent and parent.insurance_account_id and not self.insurance_account_id:
            self.insurance_account_id = parent.insurance_account_id
        return res
