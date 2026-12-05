# See LICENSE file for full copyright and licensing details

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = "account.move"
    _description = "Account Entry"

    # asset_id = fields.Many2one(
    #     comodel_name='account.asset',
    #     help='Asset')
    property_id = fields.Many2one(
        comodel_name='account.asset',
        string='Property',
        help='Property Name.')
    new_tenancy_id = fields.Many2one(
        comodel_name='property.tenancy',
        string='Tenancy ')
    schedule_date = fields.Date(
        string='Schedule Date',
        help='Rent Schedule Date.')
    source = fields.Char(
        string='Account Source',
        help='Source from where account move created.')
    payment_journal_id = fields.Many2one('account.journal', string="Payment Journal")
    payment_method_line_id = fields.Many2one('account.payment.method.line', string="Payment Method")
    tenancy_id = fields.Many2one(
        comodel_name='property.tenancy',
        string='Tenancy',
        help='Tenancy Name.'
    )
    is_deposit_receive = fields.Boolean(
        string='Is Deposit Receive',
        help='Deposit received via customer invoice; uses insurance account and no tenancy analytic.',
    )

    def _property_is_deposit_receive_invoice(self):
        """Customer deposit invoice (not a payment journal entry)."""
        self.ensure_one()
        return (
            self.is_deposit_receive
            and self.move_type == 'out_invoice'
            and not self.origin_payment_id
        )

    @api.depends('partner_id', 'is_deposit_receive', 'move_type')
    def _compute_invoice_payment_term_id(self):
        """Deposit / rent-schedule invoices are one receivable, not payment-term installments.

        Regular Accounting invoices keep core Odoo payment terms.
        """
        deposit_invoices = self.filtered(lambda m: m._property_is_deposit_receive_invoice())
        rent_invoices = self.env['account.move']
        if self.env.context.get('property_rent_schedule_invoice'):
            rent_invoices = (self - deposit_invoices).filtered(
                lambda m: m.tenancy_id or m.new_tenancy_id
            )
        skip = deposit_invoices | rent_invoices
        super(AccountMove, self - skip)._compute_invoice_payment_term_id()
        skip.invoice_payment_term_id = False

    def _property_apply_tenancy_receivable_account(self):
        """Rent/other tenancy invoices: AR from Unit → Property → Tenant."""
        skip_ctx = {
            'check_company': False,
            'skip_invoice_sync': True,
            'mm_skip_deposit_line_sync': True,
            'check_move_validity': False,
        }
        for invoice in self:
            if getattr(invoice, 'is_deposit_receive', False):
                continue
            tenancy = invoice.tenancy_id or invoice.new_tenancy_id
            if not tenancy:
                continue
            account = tenancy._get_tenancy_receivable_account()
            if not account:
                continue
            lines = invoice.line_ids.filtered(
                lambda l: l.display_type == 'payment_term'
                or (l.account_id and l.account_id.account_type == 'asset_receivable')
            )
            if lines:
                lines.with_context(**skip_ctx).write({'account_id': account.id})
        return self

    def _property_unlink_zero_receivable_lines(self):
        """Drop leftover zero payment-term receivable lines (installment #2 at 0.00)."""
        for invoice in self:
            if not invoice.is_invoice(include_receipts=True):
                continue

            def _is_receivable_line(line):
                return line.display_type == 'payment_term' or (
                    line.account_id and line.account_id.account_type == 'asset_receivable'
                )

            valued = invoice.line_ids.filtered(
                lambda l: _is_receivable_line(l) and not invoice.currency_id.is_zero(l.balance)
            )
            leftover = invoice.line_ids.filtered(
                lambda l: _is_receivable_line(l)
                and invoice.currency_id.is_zero(l.balance)
                and invoice.currency_id.is_zero(l.amount_currency)
            )
            if leftover and valued:
                leftover.with_context(
                    dynamic_unlink=True,
                    skip_invoice_sync=True,
                    check_move_validity=False,
                    mm_skip_deposit_line_sync=True,
                ).unlink()

    def _property_deposit_receive_tenancies(self):
        """Tenancies whose deposit receive invoice is one of these moves."""
        Tenancy = self.env['property.tenancy']
        if 'acc_inv_dep_rec_id' not in Tenancy._fields:
            return Tenancy
        return Tenancy.search([('acc_inv_dep_rec_id', 'in', self.ids)])

    def _property_sync_deposit_received_from_invoices(self):
        """Set deposit_received when the linked deposit invoice is paid or in payment."""
        paid_moves = self.filtered(
            lambda m: m.move_type == 'out_invoice'
            and m.payment_state in ('paid', 'in_payment')
        )
        if not paid_moves:
            return
        tenancies = paid_moves._property_deposit_receive_tenancies()
        if not tenancies:
            for move in paid_moves:
                tenancy = move.tenancy_id or move.new_tenancy_id
                is_deposit = getattr(move, 'is_deposit_receive', False)
                if tenancy and is_deposit:
                    tenancies |= tenancy
        if tenancies:
            tenancies.write({'deposit_received': True})

    def _invoice_paid_hook(self):
        super()._invoice_paid_hook()
        self._property_sync_deposit_received_from_invoices()

    def write(self, vals):
        res = super().write(vals)
        if vals.get('payment_state'):
            self._property_sync_deposit_received_from_invoices()
        return res

    def button_draft(self):
        deposit_moves = self.filtered(lambda m: m.move_type == 'out_invoice')
        tenancies = deposit_moves._property_deposit_receive_tenancies()
        res = super().button_draft()
        if tenancies:
            tenancies.write({'deposit_received': False})
        return res

    def _property_rent_schedules_for_invoices(self):
        invoices = self.filtered(lambda m: m.is_invoice(include_receipts=True))
        if not invoices:
            return self.env['tenancy.rent.schedule']
        return self.env['tenancy.rent.schedule'].sudo().search([
            ('invoice_id', 'in', invoices.ids),
        ])

    def _property_service_rents_for_invoices(self):
        if 'service.rent' not in self.env:
            return self.env['tenancy.rent.schedule'].browse()
        invoices = self.filtered(lambda m: m.is_invoice(include_receipts=True))
        ServiceRent = self.env['service.rent']
        if not invoices:
            return ServiceRent
        return ServiceRent.sudo().search([
            ('move_id', 'in', invoices.ids),
        ])

    def button_cancel(self):
        schedules = self._property_rent_schedules_for_invoices()
        service_rents = self._property_service_rents_for_invoices()
        res = super().button_cancel()
        if schedules:
            schedules._reset_invoice_create_flags()
        if service_rents:
            service_rents.write({'is_created': False})
        return res

    def unlink(self):
        schedules = self._property_rent_schedules_for_invoices()
        service_rents = self._property_service_rents_for_invoices()
        res = super().unlink()
        if schedules:
            schedules._reset_invoice_create_flags()
        if service_rents:
            service_rents.write({'is_created': False})
        return res

    def assert_balanced(self):
        prec = self.env['decimal.precision'].precision_get('Account')
        if self.ids:
            self._cr.execute("""
                SELECT move_id FROM account_move_line WHERE move_id in %s
                GROUP BY move_id HAVING abs(sum(debit) - sum(credit)) > %s
                """, (tuple(self.ids), 10 ** (-max(5, prec))))
            if self._cr.fetchall():
                raise UserError(_("Cannot create unbalanced journal entry."))
        return True
    
    # @api.model
    # def create(self, vals):
    #     move = super(AccountMove, self).create(vals)
    #     move._set_analytic_account_on_counterpart_lines()
    #     return move

    # def write(self, vals):
    #     res = super(AccountMove, self).write(vals)
    #     self._set_analytic_account_on_counterpart_lines()
    #     return res

    # def _set_analytic_account_on_counterpart_lines(self):
    #     """
    #     Ensure `analytic_account_id` is set on both debit and credit lines within the same move.
    #     """
    #     for move in self:
    #         debit_lines = move.line_ids.filtered(lambda line: line.debit > 0 and line.analytic_account_id)
    #         print("**************************************debit_lines", debit_lines)
    #         for debit_line in debit_lines:
    #             print("**************************************debit_lines", debit_lines)
    #             # Find corresponding credit lines without an `analytic_account_id`
    #             credit_lines = move.line_ids.filtered(lambda line: line.credit > 0 and not line.analytic_account_id)
    #             print("**************************************credit_lines", credit_lines)

    #             for credit_line in credit_lines:
    #                 credit_line.analytic_account_id = debit_line.analytic_account_id
    #                 print("**************************************credit_line", credit_line)


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    property_id = fields.Many2one(
        comodel_name='account.asset',
        string='Property', 
        help='Property Name.')
    
    tenancy_id = fields.Many2one(
        comodel_name='property.tenancy',
        string='Tenancy',
        help='Tenancy Name.')

    def _compute_account_id(self):
        """Create deposit invoice receivable lines on Property/Unit AR, not partner AR."""
        super()._compute_account_id()
        for line in self:
            move = line.move_id
            if not move or not move._property_is_deposit_receive_invoice():
                continue
            if not (
                line.display_type == 'payment_term'
                or (line.account_id and line.account_id.account_type == 'asset_receivable')
            ):
                continue
            deposit_account = self.env['account.account']
            tenancy = move.tenancy_id or getattr(move, 'new_tenancy_id', False)
            if tenancy:
                deposit_account = tenancy._get_deposit_receivable_account()
            if not deposit_account:
                deposit_account = self.env['res.config.settings']._get_deposit_receivable_account()
            if deposit_account:
                line.account_id = deposit_account

    # invoice_id = fields.Many2one('account.move', related='move_id.invoice_id', string="Invoice")
    
    
    
    # def action_register_payment(self):
    #     ''' Open the account.payment.register wizard to pay the selected journal items.
    #     :return: An action opening the account.payment.register wizard.
    #     '''
    #     return {
    #         'name': _('Register Payment'),
    #         'res_model': 'account.payment.register',
    #         'view_mode': 'form',
    #         'views': [[False, 'form']],
    #         'context': {
    #             'active_model': 'account.move.line',
    #             'active_ids': self.ids,
    #             # 'default_tenancy_id': self.tenancy_id.id,
    #             # 'default_property_id': self.property_id.id,
    #             # 'default_invoice_id': self.move_id.id,
    #         },
    #         'target': 'new',
    #         'type': 'ir.actions.act_window',
    #     }

    
    # def action_register_payment(self):
    #     ''' Open the account.payment.register wizard to pay the selected journal items.
    #     :return: An action opening the account.payment.register wizard.
    #     '''
    #     return {
    #         'name': _('Register Payment'),
    #         'res_model': 'account.payment.register',
    #         'view_mode': 'form',
    #         'views': [[False, 'form']],
    #         'context': {
    #             'active_model': 'account.move.line',
    #             'active_ids': self.ids,
    #         },
    #         'target': 'new',
    #         'type': 'ir.actions.act_window',
    #     }
        
    def action_register_payment(self):
        ''' Open the account.payment.register wizard to pay the selected journal items.
        :return: An action opening the account.payment.register wizard.
        '''
        # Ensure that the method can handle multiple records
        tenancy_ids = self.mapped('move_id.tenancy_id.id')
        property_ids = self.mapped('move_id.property_id.id')
        invoice_ids = self.mapped('move_id.id')

        # If there are conflicting values, you need to decide how to handle them.
        # For simplicity, we can raise an error if the selected records belong to different tenancies or properties.
        # if len(set(tenancy_ids)) > 1:
        #     raise UserError("Selected records are associated with different tenancies. Please select records with the same tenancy.")
        # if len(set(property_ids)) > 1:
        #     raise UserError("Selected records are associated with different properties. Please select records with the same property.")

        # Use the first tenancy and property for the default values
        default_tenancy_id = tenancy_ids[0] if tenancy_ids else False
        default_property_id = property_ids[0] if property_ids else False
        default_invoice_id = invoice_ids[0] if invoice_ids else False
        
        # for record in self:
        #     if record.invoice_id:
        #         # Update payment_journal_id with the journal_id
        #         record.move_id.invoice_id.payment_journal_id = record.journal_id.id
        #         # Update paid_date with the date
        #         record.move_id.invoice_id.paid_date = record.payment_date
        #         record.move_id.invoice_id.payment_method_line_id = record.payment_method_line_id.id

        return {
            'name': _('Register Payment'),
            'res_model': 'account.payment.register',
            'view_mode': 'form',
            'views': [[False, 'form']],
            'context': {
                'active_model': 'account.move.line',
                'active_ids': self.ids,
                'default_tenancy_id': default_tenancy_id,
                # 'default_property_id': default_property_id,
                # 'default_invoice_id': default_invoice_id,
            },
            'target': 'new',
            'type': 'ir.actions.act_window',
        }
        


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    tenancy_id = fields.Many2one(
        comodel_name='property.tenancy',
        string='Tenancy',
        help='Tenancy Name.')
    property_id = fields.Many2one(
        comodel_name='account.asset',
        string='Property',
        help='Property Name.')
    invoice_id = fields.Many2one('account.move',string="Invoice")

    
    @api.model
    def default_get(self, fields_list):
        res = super(AccountPaymentRegister, self).default_get(fields_list)
        context = self.env.context
        invoice_obj = self.env['account.move']
        invoice = invoice_obj.browse()
        if context.get('active_model') == 'account.move':
            if context.get('active_id'):
                invoice = invoice_obj.browse(context['active_id'])
            elif context.get('active_ids'):
                invoice = invoice_obj.browse(context['active_ids'][:1])
        elif context.get('active_model') == 'account.move.line' and context.get('active_ids'):
            invoice = self.env['account.move.line'].browse(context['active_ids']).mapped('move_id')[:1]
        if invoice:
            res['property_id'] = invoice.property_id.id
            res['invoice_id'] = invoice.id
            if invoice.tenancy_id:
                res['tenancy_id'] = invoice.tenancy_id.id
        return res

    def _property_deposit_receive_invoice_from_wizard(self, batch_result=None):
        """Deposit receive invoice for this register-payment wizard, if any."""
        self.ensure_one()
        if self.invoice_id and self.invoice_id.is_deposit_receive:
            return self.invoice_id
        moves = self.env['account.move']
        if batch_result:
            moves |= batch_result['lines'].mapped('move_id')
        if self.line_ids:
            moves |= self.line_ids.mapped('move_id')
        return moves.filtered('is_deposit_receive')[:1]

    def _property_deposit_invoice_receivable_account(self, invoice):
        """Receivable (debit) account on the deposit invoice — from settings, not partner AR."""
        receivable_lines = invoice.line_ids.filtered(
            lambda l: l.account_id.account_type == 'asset_receivable' and l.debit
        )
        return receivable_lines[:1].account_id if receivable_lines else self.env['account.account']

    def _property_update_payment_vals_from_invoice(self, payment_vals, batch_result=None):
        """Copy deposit flag and related invoice/tenancy from a deposit receive invoice."""
        invoice = self._property_deposit_receive_invoice_from_wizard(batch_result)
        if not invoice:
            return payment_vals
        tenancy = invoice.tenancy_id or invoice.new_tenancy_id
        receivable_account = self._property_deposit_invoice_receivable_account(invoice)
        payment_vals.update({
            'is_deposit_receive': True,
            'mm_invoice_id': invoice.id,
            'property_id': invoice.property_id.id or payment_vals.get('property_id'),
        })
        if receivable_account:
            payment_vals['destination_account_id'] = receivable_account.id
        if tenancy:
            payment_vals['tenancy_id'] = tenancy.id
        return payment_vals

    def _create_payment_vals_from_batch(self, batch_result):
        batch_values = self._get_wizard_values_from_batch(batch_result)

        if batch_values['payment_type'] == 'inbound':
            partner_bank_id = self.journal_id.bank_account_id.id
        else:
            partner_bank_id = batch_result['payment_values']['partner_bank_id']

        payment_method_line = self.payment_method_line_id

        if batch_values['payment_type'] != payment_method_line.payment_type:
            payment_method_line = self.journal_id._get_available_payment_method_lines(batch_values['payment_type'])[:1]

        payment_vals = {
            'date': self.payment_date,
            'amount': batch_values['source_amount_currency'],
            'payment_type': batch_values['payment_type'],
            'partner_type': batch_values['partner_type'],
            'memo': self.communication,
            'journal_id': self.journal_id.id,
            'company_id': self.company_id.id,
            'currency_id': batch_values['source_currency_id'],
            'partner_id': batch_values['partner_id'],
            'partner_bank_id': partner_bank_id,
            'payment_method_line_id': payment_method_line.id,
            'destination_account_id': batch_result['lines'][0].account_id.id,
            'write_off_line_vals': [],
        }

        total_amount, mode = self._get_total_amount_using_same_currency(batch_result)
        currency = self.env['res.currency'].browse(batch_values['source_currency_id'])
        if mode == 'early_payment':
            payment_vals['amount'] = total_amount

            epd_aml_values_list = []
            for aml in batch_result['lines']:
                if aml.move_id._is_eligible_for_early_payment_discount(currency, self.payment_date):
                    epd_aml_values_list.append({
                        'aml': aml,
                        'amount_currency': -aml.amount_residual_currency,
                        'balance': currency._convert(-aml.amount_residual_currency, aml.company_currency_id, self.company_id, self.payment_date),
                    })

            open_amount_currency = (batch_values['source_amount_currency'] - total_amount) * (-1 if batch_values['payment_type'] == 'outbound' else 1)
            open_balance = currency._convert(
                open_amount_currency, self.company_id.currency_id, self.company_id, self.payment_date)
            early_payment_values = self.env['account.move']\
                ._get_invoice_counterpart_amls_for_early_payment_discount(epd_aml_values_list, open_balance)
            for aml_values_list in early_payment_values.values():
                payment_vals['write_off_line_vals'] += aml_values_list

        return self._property_update_payment_vals_from_invoice(payment_vals, batch_result)
    
    
    def _create_payments(self):
        """After posting and reconciliation, sync invoice fields from payments.

        Register-payment wizard used to update only ``invoice_id`` on the wizard; online
        payments (e.g. payment providers) never run ``_onchange_mm_move_id`` on the payment
        form, so ``payment_reference`` / ``paid_date`` stayed empty on the invoice.
        """
        result = super(AccountPaymentRegister, self)._create_payments()
        result._property_sync_customer_invoices_from_payment()
        return result
     
        

    # @api.model
    # def default_get(self, fields_list):
    #     # OVERRIDE
    #     res = super().default_get(fields_list)
    #     context = dict(self._context) or {}
    #     active_id = self.env[context.get('active_model')].browse(
    #         context.get('active_id'))
    #     if active_id:
    #         res['property_id'] = active_id.property_id.id or False
    #         # res['tenancy_id'] = active_id.new_tenancy_id.id or False
    #     return res

    # def _create_payment_vals_from_wizard(self):
    #     res = super()._create_payment_vals_from_wizard()
    #     res.update({'property_id': self.property_id.id})
    #     return res
    
    def _create_payment_vals_from_wizard(self, batch_result):
        payment_vals = super(AccountPaymentRegister, self)._create_payment_vals_from_wizard(batch_result)
        if self.property_id:
            payment_vals['property_id'] = self.property_id.id
        if self.invoice_id:
            payment_vals['mm_invoice_id'] = self.invoice_id.id
        if self.tenancy_id:
            payment_vals['tenancy_id'] = self.tenancy_id.id
        return self._property_update_payment_vals_from_invoice(payment_vals, batch_result)


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    # tenancy_id = fields.Many2one(
    #     comodel_name='account.analytic.account',
    #     string='Tenancy', related='mm_move_id.tenancy_id', store=True,
    #     help='Tenancy Name.')
    # property_id = fields.Many2one(
    #     comodel_name='account.asset', store=True,
    #     string='Property',  related='mm_move_id.property_id',
    #     help='Property Name.')
    
    tenancy_id = fields.Many2one(
        comodel_name='property.tenancy',
        string='Tenancy', store=True,
        help='Tenancy Name.')
    property_id = fields.Many2one(
        comodel_name='account.asset', store=True,
        string='Property',
        help='Property Name.')
    
    
    amount_due = fields.Monetary(
        related='partner_id.credit',
        readonly=True,
        help='Display Due amount of Customer')
    user_id = fields.Many2one('res.users', default=lambda self: self.env.user)
   
    properitis = fields.Text(
        string='Properties',
        help="Multiple property.", compute="_compute_properitis",
        store=True)
    
    mm_move_id = fields.Many2one(
        comodel_name='account.move',
        string='Invoice2',
        help='Select the related invoice.',
        compute="compute_mm_move_id"
    )
    mm_invoice_id = fields.Many2one('account.move', string="Invoice")
    is_deposit_receive = fields.Boolean(
        string='Is Deposit Receive',
        help='Marks deposit-receive payments for tenancy deposit_received tracking.',
    )

    def _property_get_linked_deposit_invoices(self):
        """Deposit receive customer invoices this payment is settling (wizard, reconcile, or provider)."""
        self.ensure_one()
        invoices = self.mm_invoice_id | self.reconciled_invoice_ids
        tx = self.payment_transaction_id
        if tx:
            if tx.source_transaction_id and tx.operation == tx.source_transaction_id.operation:
                invoices |= tx.source_transaction_id.invoice_ids
            else:
                invoices |= tx.invoice_ids
        return invoices.filtered(
            lambda m: getattr(m, 'is_deposit_receive', False) and m.move_type == 'out_invoice'
        )

    def _property_paying_deposit_receive_invoice(self):
        """True when this payment settles a deposit receive customer invoice."""
        self.ensure_one()
        return bool(self._property_get_linked_deposit_invoices())

    def _property_get_deposit_invoice_receivable_account(self):
        """Invoice receivable (Deposit Receivable), not partner AR and not insurance."""
        self.ensure_one()
        invoice = self._property_get_linked_deposit_invoices()[:1]
        if not invoice:
            return self.env['account.account']
        receivable_lines = invoice.line_ids.filtered(
            lambda l: l.account_id.account_type == 'asset_receivable' and l.debit
        )
        if receivable_lines:
            return receivable_lines[:1].account_id
        return self.env['res.config.settings']._get_deposit_receivable_account()

    @api.depends('mm_invoice_id')
    def compute_mm_move_id(self):
        for rec in self:
            if rec.mm_invoice_id:
                rec.mm_move_id = rec.mm_invoice_id.id
                rec._onchange_mm_move_id()
            else:
                rec.mm_move_id = False
                
    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.compute_mm_move_id()
        return records
                
    # @api.onchange('mm_invoice_id')
    # def _onchange_mm_invoice_id(self):
    #     for rec in self:
    #         if rec.mm_invoice_id:
    #             rec.mm_move_id = rec.mm_invoice_id.id
    #             rec._onchange_mm_move_id()
    #         else:
    #             rec.mm_move_id = False
            
    def update_mm_move_id(self):
        for rec in self:
            if rec.mm_invoice_id and not rec.mm_move_id:
                rec.mm_move_id = rec.mm_invoice_id.id
            else:
                rec.mm_move_id = False
    
    
    # @api.depends('mm_invoice_id')
    # def update_mm_move_id(self):
    #     if self.mm_invoice_id and not self.mm_move_id:
    #         self.mm_move_id = self.mm_invoice_id.id
    #     else:
    #         self.mm_move_id  = False
    
    def _property_sync_customer_invoices_from_payment(self):
        """Copy payment display fields onto reconciled customer invoices (UI onchange only did this)."""
        for pay in self:
            if pay.payment_type != 'inbound':
                continue
            pay.invalidate_recordset(['reconciled_invoice_ids'])
            invoices = pay.reconciled_invoice_ids.filtered(
                lambda m: m.is_invoice(include_receipts=True) and m.move_type in ('out_invoice', 'out_refund')
            )
            if not invoices:
                continue
            ref = (pay.payment_transaction_id.provider_reference if pay.payment_transaction_id.provider_reference else pay.memo or pay.name or '').strip()
            collector = getattr(pay, 'user_id', False) or pay.create_uid
            for inv in invoices:
                vals = {}
                if ref and not (inv.payment_reference or '').strip():
                    vals['payment_reference'] = ref
                    if collector:
                        vals['invoice_user_id'] = collector.id
                if pay.date and not inv.paid_date:
                    vals['paid_date'] = pay.date
                if pay.payment_method_line_id and not inv.payment_method_line_id:
                    vals['payment_method_line_id'] = pay.payment_method_line_id.id
                if pay.journal_id and not inv.payment_journal_id:
                    vals['payment_journal_id'] = pay.journal_id.id
                if collector and not inv.invoice_user_id and 'invoice_user_id' not in vals:
                    vals['invoice_user_id'] = collector.id
                if vals:
                    inv.write(vals)

    @api.onchange('mm_move_id')
    def _onchange_mm_move_id(self):
        """
        Automatically set tenancy_id and property_id based on the selected mm_move_id (invoice).
        """
        if self.mm_move_id:
            self.tenancy_id = self.mm_move_id.tenancy_id
            self.property_id = self.mm_move_id.property_id
            self.mm_move_id.paid_date = self.date
            self.mm_move_id.payment_method_line_id = self.payment_method_line_id.id
            self.mm_move_id.payment_journal_id = self.journal_id.id
            self.mm_move_id.invoice_user_id = self.user_id.id
            self.mm_move_id.payment_reference = self.memo
        else:
            self.tenancy_id = False
            self.property_id = False

    # @api.onchange('mm_move_id')
    # def _onchange_mm_move_id(self):
    #     print("**************************88", self.tenancy_id)
    #     if self.mm_move_id:
    #         # _logger.info(f"Setting tenancy_id: {self.mm_move_id.tenancy_id}, property_id: {self.mm_move_id.property_id}")
    #         self.tenancy_id = self.mm_move_id.tenancy_id
    #         self.property_id = self.mm_move_id.property_id
    #         print("**************************88", self.tenancy_id)
    #     else:
    #         # _logger.info("Resetting tenancy_id and property_id to False.")
    #         self.tenancy_id = False
    #         self.property_id = False
    
    # @api.onchange('mm_move_id')
    # def _onchange_mm_move_id(self):
    #     """
    #     Automatically set tenancy_id and property_id based on the selected mm_move_id (invoice).
    #     """
    #     if self.mm_move_id:
    #         self.tenancy_id = self.mm_move_id.tenancy_id or False
    #         self.property_id = self.mm_move_id.property_id or False
    #     else:
    #         pass
            # self.tenancy_id = False
            # self.property_id = False
    
    # @api.model
    # def create(self, vals):
    #     # Check if tenancy_id or property_id are missing
    #     if not vals.get('tenancy_id') or not vals.get('property_id'):
    #         if vals.get('mm_move_id'):  
    #             invoice = self.env['account.move'].browse(vals['mm_move_id'])
    #             if not vals.get('tenancy_id') and invoice.tenancy_id:
    #                 vals['tenancy_id'] = invoice.tenancy_id.id
    #             if not vals.get('property_id') and invoice.property_id:
    #                 vals['property_id'] = invoice.property_id.id
        
    #     return super(AccountPayment, self).create(vals)
    
    @api.depends('tenancy_id.multi_properitis')
    def _compute_properitis(self):
        for record in self:
            if record.tenancy_id:
                record.properitis = record.tenancy_id.multi_properitis
            else:
                record.properitis = False
    
    @api.onchange('tenancy_id')
    def _onchange_tenancy_id(self):
        """
        Automatically set the property_id based on the selected tenancy_id.
        """
        if self.tenancy_id:
            self.property_id = self.tenancy_id.property_id
        else:
            self.property_id = False

    
    def action_draft(self):
        res = super(AccountPayment, self).action_draft()
        for rec in self:
            if rec.tenancy_id and rec.is_deposit_receive:
                rec.tenancy_id.deposit_received = False
        return res

    def action_post(self):
        res = super(AccountPayment, self).action_post()
        invoice_obj = self.env['account.move']
        context = dict(self._context or {})
        for rec in self:
            if context.get('return'):
                invoice_browse = invoice_obj.browse(
                    context.get('active_id')).new_tenancy_id
                invoice_browse.write({'amount_return': rec.amount})
            if context.get('deposite_received'):
                tenancy_active_id = \
                    self.env['property.tenancy'].browse(
                        context.get('active_id'))
                tenancy_active_id.write({'amount_return': rec.amount})
            if rec.tenancy_id and rec.is_deposit_receive:
                rec.tenancy_id.deposit_received = True
        return res

    # @api.model
    # def create(self, vals):
    #     res = super(AccountPayment, self).create(vals)
    #     if res and res.id and res.tenancy_id and res.tenancy_id.id:
    #         if res.payment_type == 'inbound':
    #             res.tenancy_id.write({'acc_pay_dep_rec_id': res.id})
    #         if res.payment_type == 'outbound':
    #             res.tenancy_id.write({'acc_pay_dep_ret_id': res.id})
    #     return res
    
    def _prepare_move_line_default_vals(self, write_off_line_vals=None, force_balance=None, **kwargs):
        """Override to add analytic account to journal items during payment."""
        # False must not be used as default: Odoo treats force_balance is not None
        # as "force this balance", and abs(False) == 0, so debit/credit become 0.
        result = super()._prepare_move_line_default_vals(
            write_off_line_vals=write_off_line_vals,
            force_balance=force_balance,
            **kwargs
        )
        # Handle context-specific properties (like 'property_id')
        context = dict(self._context or {})
        if context.get('account_deposit_received'):
            for line in result:
                if line.get('debit') > 0 and self.tenancy_id.id:
                    if self.payment_type in ('inbound', 'outbound'):
                        line.update({
                            'property_id': self.property_id.id
                        })

        # Return the final result
        return result

    
    # def _prepare_move_line_default_vals(self, write_off_line_vals=None):
    #     result = super()._prepare_move_line_default_vals(write_off_line_vals)
    #     context = dict(self._context or {})
    #     print("contextcontextcontextcontext", context)
    #     for line in result:
    #         if not self.move_id.property_id:
    #             self.move_id.property_id = self.property_id.id or False
    #         if context.get('account_deposit_received') and line.get('debit') > 0 and self.tenancy_id.id:
    #             if self.payment_type in ('inbound', 'outbound'):
    #                 line.update({
    #                     'property_id': self.property_id.id
    #                 })
    #                 print("contextcontextcontextcontextlineline", line)
    #     return result


    # def _prepare_move_line_default_vals(self, write_off_line_vals):
    #     result = super()._prepare_move_line_default_vals(write_off_line_vals)
    #     context = dict(self._context) or {}
    #     for line in result:
    #         if not self.move_id.property_id:
    #             self.move_id.property_id = self.property_id.id or False
    #         if context.get('account_deposit_received') and line.get('debit') > 0 and self.tenancy_id.id:
    #             if self.payment_type in ('inbound', 'outbound'):
    #                 line.update({
    #                     # 'analytic_account_id': self.tenancy_id.id,
    #                     'property_id': self.property_id.id
    #                     })
    #     return result
    

    def _seek_for_lines(self):
        rec = super(AccountPayment, self)._seek_for_lines()
        if rec and rec[0] and self.tenancy_id and self.tenancy_id.id:
            if self.payment_type in ('inbound', 'outbound'):
                rec[0].update({'property_id': self.property_id.id})
                # rec[0].update({'analytic_account_id': self.tenancy_id.id, 'property_id': self.property_id.id})
        return rec

    
    # @api.model_create_multi
    # def create(self, vals_list):
    #     records = super().create(vals_list)
    #     for rec in records:
    #         print("*************************************************")
    #         # Run your custom update_mm_move_id logic
    #         rec.update_mm_move_id()
    #         # Instead of calling onchange, set fields directly
    #         if rec.mm_move_id:
    #             rec.tenancy_id = rec.mm_move_id.tenancy_id.id
    #             rec.property_id = rec.mm_move_id.property_id.id
    #         else:
    #             rec.tenancy_id = False
    #             rec.property_id = False

    #     return records

 