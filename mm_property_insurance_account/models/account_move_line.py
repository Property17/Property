# -*- coding: utf-8 -*-
from odoo import api, models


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
        # Fallback from move property/unit asset
        asset = move.property_id
        if asset:
            if asset.insurance_account_id:
                return asset.insurance_account_id
            if asset.parent_property_id and asset.parent_property_id.insurance_account_id:
                return asset.parent_property_id.insurance_account_id
        partner = move.partner_id
        return partner.tenancy_insurance_id if partner else self.env['account.account']

    @api.model_create_multi
    def create(self, vals_list):
        Move = self.env['account.move']
        for vals in vals_list:
            move = Move.browse(vals.get('move_id')) if vals.get('move_id') else Move
            if not move or not self._mm_is_deposit_receive_customer_invoice(move):
                continue
            display_type = vals.get('display_type') or 'product'
            if display_type in ('line_section', 'line_note', 'payment_term'):
                continue
            insurance = self._mm_resolve_deposit_insurance_account(move)
            if insurance:
                vals['account_id'] = insurance.id
        return super().create(vals_list)

    def _mm_apply_deposit_receive_invoice_lines(self):
        """Deposit receive invoice: Property/Unit insurance first, then tenant."""
        for line in self:
            move = line.move_id
            if not self._mm_is_deposit_receive_customer_invoice(move):
                continue
            if not self._mm_deposit_receive_product_line(line):
                continue
            updates = {}
            insurance = self._mm_resolve_deposit_insurance_account(move)
            if insurance:
                updates['account_id'] = insurance.id
            if line.tenancy_id:
                updates['tenancy_id'] = False
            if updates:
                line.with_context(mm_skip_deposit_line_sync=True).write(updates)
