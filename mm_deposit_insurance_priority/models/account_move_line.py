# -*- coding: utf-8 -*-
from odoo import models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    def _mm_resolve_deposit_insurance_account(self, move):
        """Property/Unit first, then tenant — for deposit invoice product lines."""
        tenancy = move.tenancy_id or move.new_tenancy_id
        if tenancy:
            account = tenancy._get_property_insurance_account()
            if account:
                return account
            account = tenancy._get_tenant_insurance_account()
            if account:
                return account
        asset = move.property_id
        if asset:
            if asset.insurance_account_id:
                return asset.insurance_account_id
            if asset.parent_property_id and asset.parent_property_id.insurance_account_id:
                return asset.parent_property_id.insurance_account_id
        partner = move.partner_id
        return partner.tenancy_insurance_id if partner else self.env['account.account']
