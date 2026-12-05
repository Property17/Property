# -*- coding: utf-8 -*-
from odoo import models


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    def _get_deposit_insurance_account(self, tenancy=None):
        """Deposit insurance: Property/Unit first, then Tenant."""
        self.ensure_one()
        tenancy = tenancy or self.tenancy_id
        if tenancy:
            account = tenancy._get_property_insurance_account()
            if account:
                return account
            account = tenancy._get_tenant_insurance_account()
            if account:
                return account
        # Fallback when payment has no tenancy linked yet
        return self.partner_id.tenancy_insurance_id or self.env['account.account']
