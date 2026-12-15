# -*- coding: utf-8 -*-
from odoo import api, models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    def _mm_is_deposit_receive_customer_invoice(self, move):
        """Deposit receive logic applies to deposit invoices only, never payment journal entries."""
        return (
            move
            and getattr(move, 'is_deposit_receive', False)
            and move.move_type == 'out_invoice'
            and not move.origin_payment_id
        )

    @api.model_create_multi
    def create(self, vals_list):
        Move = self.env['account.move']
        for vals in vals_list:
            move = Move.browse(vals.get('move_id')) if vals.get('move_id') else Move
            if not move:
                continue
            # Deposit payment: never carry tenancy on journal items.
            payment = move.origin_payment_id
            if payment and getattr(payment, 'is_deposit_receive', False):
                vals.pop('tenancy_id', None)
                continue
            if not self._mm_is_deposit_receive_customer_invoice(move):
                continue
            display_type = vals.get('display_type') or 'product'
            if display_type in ('line_section', 'line_note', 'payment_term'):
                continue
            vals.pop('tenancy_id', None)
            asset = (
                self.env['account.asset'].browse(vals['property_id'])
                if vals.get('property_id') else self.env['account.asset']
            )
            insurance = (
                self._mm_insurance_account_for_asset(asset)
                if asset
                else self._mm_resolve_deposit_insurance_account(move)
            )
            if insurance and not vals.get('account_id'):
                vals['account_id'] = insurance.id
        lines = super().create(vals_list)
        lines._mm_apply_payment_tenancy()
        lines._mm_apply_deposit_receive_invoice_lines()
        return lines

    def write(self, vals):
        if self.env.context.get('mm_skip_deposit_line_sync'):
            return super().write(vals)
        res = super().write(vals)
        if vals.get('move_id') or vals.get('account_id') or vals.get('tenancy_id'):
            self.with_context(mm_skip_deposit_line_sync=True)._mm_apply_deposit_receive_invoice_lines()
        return res

    def _mm_insurance_account_for_asset(self, asset):
        if not asset:
            return self.env['account.account']
        if asset.insurance_account_id:
            return asset.insurance_account_id
        parent = asset.parent_property_id
        if parent and parent.insurance_account_id:
            return parent.insurance_account_id
        return self.env['account.account']

    def _mm_resolve_deposit_insurance_account(self, move):
        """Insurance liability from Property/Unit only (for deposit invoice product lines)."""
        tenancy = move.tenancy_id or getattr(move, 'new_tenancy_id', False)
        if tenancy:
            account = tenancy._get_property_insurance_account()
            if account:
                return account
        asset = move.property_id
        if asset:
            if asset.insurance_account_id:
                return asset.insurance_account_id
            if asset.parent_property_id and asset.parent_property_id.insurance_account_id:
                return asset.parent_property_id.insurance_account_id
        return self.env['account.account']

    def _mm_deposit_receive_product_line(self, line):
        """Only invoice product lines get the insurance account (not receivable/payable terms)."""
        if line.display_type in ('line_section', 'line_note', 'payment_term'):
            return False
        if line.account_id.account_type in ('asset_receivable', 'liability_payable'):
            return False
        return True

    def _mm_apply_deposit_receive_invoice_lines(self):
        """Deposit receive invoice: Property/Unit insurance first, then tenant; no tenancy on lines."""
        for line in self:
            move = line.move_id
            if not self._mm_is_deposit_receive_customer_invoice(move):
                continue
            if not self._mm_deposit_receive_product_line(line):
                continue
            updates = {}
            insurance = (
                self._mm_insurance_account_for_asset(line.property_id)
                if line.property_id
                else self._mm_resolve_deposit_insurance_account(move)
            )
            if insurance:
                updates['account_id'] = insurance.id
            if line.tenancy_id:
                updates['tenancy_id'] = False
            if updates:
                line.with_context(mm_skip_deposit_line_sync=True).write(updates)

    def _mm_payment_is_deposit_receive(self, payment):
        """Any deposit receive payment — no tenancy on journal items."""
        return getattr(payment, 'is_deposit_receive', False)

    def _mm_payment_credit_line(self, line):
        return bool(line.credit)

    def _mm_payment_debit_line(self, line):
        return bool(line.debit)

    def _mm_clear_line_tenancy(self, line):
        if line.tenancy_id:
            line.with_context(mm_skip_deposit_line_sync=True).write({'tenancy_id': False})

    def _mm_apply_payment_tenancy(self):
        """Payment moves: tenancy on credit line only (never on bank/debit)."""
        for line in self:
            payment = getattr(line, 'payment_id', False) or line.move_id.origin_payment_id
            if not payment:
                continue
            tenancy = getattr(payment, 'tenancy_id', False)
            if not tenancy:
                continue
            if self._mm_payment_is_deposit_receive(payment):
                self._mm_clear_line_tenancy(line)
                continue
            if self._mm_payment_debit_line(line):
                self._mm_clear_line_tenancy(line)
                continue
            if not self._mm_payment_credit_line(line):
                continue
            if not line.tenancy_id:
                line.with_context(mm_skip_deposit_line_sync=True).write({'tenancy_id': tenancy.id})


class AccountMove(models.Model):
    _inherit = 'account.move'

    def write(self, vals):
        res = super().write(vals)
        if vals.get('origin_payment_id') or vals.get('line_ids'):
            self.filtered(
                lambda m: m.origin_payment_id and getattr(m.origin_payment_id, 'tenancy_id', False)
            )._mm_propagate_payment_tenancy_to_lines()
        return res

    def _mm_propagate_payment_tenancy_to_lines(self):
        Line = self.env['account.move.line']
        for move in self:
            payment = move.origin_payment_id
            if not payment or not payment.tenancy_id:
                continue
            is_deposit_receive = Line._mm_payment_is_deposit_receive(payment)
            for line in move.line_ids:
                if is_deposit_receive:
                    Line._mm_clear_line_tenancy(line)
                    continue
                if Line._mm_payment_debit_line(line):
                    Line._mm_clear_line_tenancy(line)
                    continue
                if not Line._mm_payment_credit_line(line):
                    continue
                if not line.tenancy_id:
                    line.with_context(mm_skip_deposit_line_sync=True).write({
                        'tenancy_id': payment.tenancy_id.id,
                    })
