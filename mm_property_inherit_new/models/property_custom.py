from num2words import num2words
from .money_to_text_ar import amount_to_text_arabic
import time
import babel
from odoo import models, fields, api, tools, _
from datetime import datetime
from datetime import date, datetime, time
from odoo.exceptions import UserError, ValidationError
from dateutil.relativedelta import relativedelta

# Skip flag for account.analytic.account name translation sync (ar → en) to avoid write recursion.
MM_SKIP_NAME_EN_AR_SYNC = 'mm_skip_name_en_ar_sync'


class AccountMoveInheritNew(models.Model):
    _inherit = "account.move"
    _order = "invoice_date ASC"
    


    user_paid_by_id = fields.Many2one('res.users', string="Paid By")
    paid_date = fields.Date()
    mm_journal_id = fields.Many2one('account.journal')
    tenancy_id = fields.Many2one(
        comodel_name='property.tenancy',
        string='Tenancy',
        help='Tenancy Name.', required=0)
    property_manager_id = fields.Many2one('res.partner', string='Property Manager', related='tenancy_id.property_manager_id', store=True)
    property_id = fields.Many2one('account.asset', string='Property', related='tenancy_id.property_id', store=True)
    # analytic_account_id = fields.Many2one('property.tenancy', 'Analytic Account', related='tenancy_id.analytic_account_id', store=True)
    cheque_detail = fields.Char(string='Cheque Detail',)
    rent_residual = fields.Monetary(string='Pending Amount', currency_field='currency_id',)
    note = fields.Text(string='Notes')
    plan_id = fields.Many2one(
        comodel_name='account.analytic.plan',
        string='Analytic Plan')
    
    state = fields.Selection(selection=[
            ('draft', 'Draft'),
            ('posted', 'Posted'),
            ('cancel', 'Cancelled'),
            ('blocked', 'Blocked'),
    ], string='Status', required=True, readonly=True, copy=False, tracking=True,
        default='draft')
    state_ch = fields.Char()
    run_comp = fields.Boolean('Run Comp')
    multi_properitis = fields.Text(
        string='Properties',
        help="Multiple property.",
        store=True)
    
    properitis = fields.Text(
        string='Properties',
        help="Multiple property.", compute="_compute_properitis",
        store=True)
    # run_comp = fields.Boolean(compute='_compute_analytic_account')
    
    hide_reset_to_draft = fields.Boolean(compute='_compute_hide_reset_to_draft', store=True)

    @api.depends('amount_total', 'amount_residual')
    def _compute_hide_reset_to_draft(self):
        for move in self:
            amount_paid = move.amount_total - move.amount_residual
            move.hide_reset_to_draft = move.amount_total > 0 and amount_paid > 0

    def _compute_payment_reference(self):
        for move in self.filtered(lambda m: (
            m.state == 'posted'
            and m.move_type == 'out_invoice'
            and not m.payment_reference
        )):
            move.payment_reference = ''
        self._inverse_payment_reference()


    @api.depends('multi_properitis', 'property_id')
    def _compute_properitis(self):
        for record in self:
            if record.property_id:
                record.properitis = record.property_id.name
            else:
                record.properitis = record.multi_properitis
    
   

    def action_update_fields(self):
        for rec in self:
            if rec.tenancy_id:
                tenancy_rent = self.env['tenancy.rent.schedule'].search([('tenancy_id', '=', self.tenancy_id.id), ('invoice_id', '=', self.id)])
                if rec.cheque_detail:
                    tenancy_rent.cheque_detail = rec.cheque_detail
                if rec.note:
                    tenancy_rent.note = rec.note
    
                      

    # def _compute_analytic_account(self):
    #     for rec in self:
    #         rec.run_comp = True
    #         if rec.tenancy_id:
    #             for line in rec.invoice_line_ids:
    #                 if line.account_id.user_type_id.id == self.env.ref("account.data_account_type_receivable").id:
    #                     if not line.analytic_distribution:
    #                         line.analytic_distribution = rec.tenancy_id.id
    #                 else:
    #                     line.analytic_distribution = False


class AccountPaymentRegisterInheritNew(models.TransientModel):
    _inherit = "account.payment.register"
    

    
    @api.depends('can_edit_wizard')
    def _compute_communication(self):
        # The communication can't be computed in '_compute_from_lines' because
        # it's a compute editable field and then, should be computed in a separated method.
        for wizard in self:
            pass
            # if wizard.can_edit_wizard:
            #     batches = wizard._get_batches()
            #     wizard.communication = wizard._get_batch_communication(batches[0])
            # else:
            #     wizard.communication = False
    

    
    @api.model
    def default_get(self, fields_list):
        res = super(AccountPaymentRegisterInheritNew, self).default_get(fields_list)
        context = self.env.context
        invoice_obj = self.env['account.move']
        if self._context.get('active_id'):
            invoice_id = invoice_obj.browse(context['active_id'])
            res['tenancy_id'] = invoice_id.tenancy_id.id
        return res
    
 
    # def action_create_payments(self):
    #     active_id = self._context.get('active_ids') or self._context.get('active_id')
    #     account_move = self.env['account.move'].search([('id', '=', active_id)])
    #     tenancy_rent = self.env['tenancy.rent.schedule'].search(
    #         [('tenancy_id', '=', account_move.tenancy_id.id), ('start_date', '<=', account_move.invoice_date)])
    #     if tenancy_rent:
    #         for line in tenancy_rent:
    #             if not line.paid:
    #                 if line.invoice_id.id != account_move.id:
    #                     raise UserError(
    #                         _('You cannot paid this entry please paid this entry first: %s ') % (line.invoice_id.name,))
    #                 else:
    #                     account_move.user_paid_by_id = self.env.user.id
    #                     account_move.mm_journal_id = self.journal_id.id
    #                     account_move.paid_date = self.payment_date

    #                     payments = self._create_payments()

    #                     if self._context.get('dont_redirect_to_payments'):
    #                         return True
    #                     action = {
    #                         'name': _('Payments'),
    #                         'type': 'ir.actions.act_window',
    #                         'res_model': 'account.payment',
    #                         'context': {'create': False},
    #                     }
    #                     if len(payments) == 1:
    #                         action.update({
    #                             'view_mode': 'form',
    #                             'res_id': payments.id,
    #                         })
    #                         # pay = self.env['account.payment'].search([('id', '=', payments.id)])
    #                         # if pay.move_id:
    #                         #     pay.move_id._compute_analytic_account()

    #                     else:
    #                         action.update({
    #                             'view_mode': 'tree,form',
    #                             'domain': [('id', 'in', payments.ids)],
    #                         })
    #                         # pay2 = self.env['account.payment'].search([('id', 'in', payments.ids)])
    #                         # for p in pay2:
    #                         #     if p.move_id:
    #                         #         p.move_id._compute_analytic_account()
    #                     return action
    #     else:
    #         account_move.user_paid_by_id = self.env.user.id
    #         account_move.mm_journal_id = self.journal_id.id
    #         account_move.paid_date = self.payment_date

    #         payments = self._create_payments()

    #         if self._context.get('dont_redirect_to_payments'):
    #             return True

    #         action = {
    #             'name': _('Payments'),
    #             'type': 'ir.actions.act_window',
    #             'res_model': 'account.payment',
    #             'context': {'create': False},
    #         }
    #         if len(payments) == 1:
    #             action.update({
    #                 'view_mode': 'form',
    #                 'res_id': payments.id,
    #             })
    #             # pay = self.env['account.payment'].search([('id', '=', payments.id)])
    #             # if pay.move_id:
    #             #     pay.move_id._compute_analytic_account()

    #         else:
    #             action.update({
    #                 'view_mode': 'tree,form',
    #                 'domain': [('id', 'in', payments.ids)],
    #             })
    #             # pay2 = self.env['account.payment'].search([('id', 'in', payments.ids)])
    #             # for p in pay2:
    #             #     if p.move_id:
    #             #         p.move_id._compute_analytic_account()
    #         return action

    # def _create_payment_vals_from_wizard(self):
    #     active_id = self._context.get('active_ids') or self._context.get('active_id')
    #     account_move = self.env['account.move'].search([('id', '=', active_id)])
    #     res = super()._create_payment_vals_from_wizard()
    #     res.update({'tenancy_id': account_move.tenancy_id.id if account_move.tenancy_id.id else False,})
    #     return res
    
    def _create_payment_vals_from_wizard(self, batch_result):
        payment_vals = super(AccountPaymentRegisterInheritNew, self)._create_payment_vals_from_wizard(batch_result)
        payment_vals['tenancy_id'] = self.tenancy_id.id
        payment_vals['tenancy_id'] = self.tenancy_id.id

        return payment_vals
    


class AccountAssetAssetNew(models.Model):
    _inherit = "account.asset"

    auto_add_no = fields.Char(string='Auto - Address No ')
    plan_id = fields.Many2one(
        comodel_name='account.analytic.plan',
        string='Analytic Plan',
        help='Created for a Property (building). Units inherit the parent plan.',
    )
    analytic_account_id = fields.Many2one(
        comodel_name='account.analytic.account',
        string='Analytic Account',
        copy=False,
        help='Created for a Unit under the parent Property analytic plan.',
    )
    serial_number = fields.Integer('Serial Number')
    service_account_id = fields.Many2one('account.account', string="Service Account")

    def _ensure_analytic_plan(self):
        """Property = Analytic Plan. Create/update plan from the property name."""
        self.ensure_one()
        Plan = self.env['account.analytic.plan']
        if self.plan_id:
            if self.name and self.plan_id.name != self.name:
                self.plan_id.with_context(skip_property_analytic_sync=True).write({'name': self.name})
            return self.plan_id
        plan = Plan.search([('name', '=', self.name)], limit=1)
        if not plan:
            plan = Plan.create({'name': self.name or _('Property')})
        self.with_context(skip_property_analytic_sync=True).write({'plan_id': plan.id})
        return plan

    def _ensure_unit_analytic_account(self):
        """Unit = Analytic Account under the parent Property plan."""
        self.ensure_one()
        if not self.plan_id:
            return self.env['account.analytic.account']
        Analytic = self.env['account.analytic.account']
        if self.analytic_account_id:
            vals = {}
            if self.name and self.analytic_account_id.name != self.name:
                vals['name'] = self.name
            if self.analytic_account_id.plan_id != self.plan_id:
                vals['plan_id'] = self.plan_id.id
            if vals:
                self.analytic_account_id.with_context(skip_property_analytic_sync=True).write(vals)
            return self.analytic_account_id
        account = Analytic.search([
            ('name', '=', self.name),
            ('plan_id', '=', self.plan_id.id),
            ('is_property', '=', False),
        ], limit=1)
        if not account:
            aa_vals = {
                'name': self.name or _('Unit'),
                'plan_id': self.plan_id.id,
                'is_property': False,
            }
            if 'company_id' in self._fields and self.company_id:
                aa_vals['company_id'] = self.company_id.id
            account = Analytic.create(aa_vals)
        self.with_context(skip_property_analytic_sync=True).write({
            'analytic_account_id': account.id,
        })
        return account

    def _sync_property_analytics(self):
        """Keep Property↔Plan and Unit↔Analytic Account aligned."""
        if self.env.context.get('skip_property_analytic_sync'):
            return
        for rec in self.filtered('is_property'):
            if rec.is_unit:
                parent = rec.parent_property_id
                if not parent:
                    continue
                if not parent.plan_id:
                    parent._ensure_analytic_plan()
                plan = parent.plan_id
                if rec.plan_id != plan:
                    rec.with_context(skip_property_analytic_sync=True).write({
                        'plan_id': plan.id,
                    })
                rec._ensure_unit_analytic_account()
            else:
                rec._ensure_analytic_plan()

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._sync_property_analytics()
        return records

    def write(self, vals):
        res = super().write(vals)
        if self.env.context.get('skip_property_analytic_sync'):
            return res
        sync_fields = {'name', 'is_unit', 'parent_property_id', 'plan_id', 'is_property'}
        if sync_fields.intersection(vals):
            self._sync_property_analytics()
        return res

    @api.onchange('parent_property_id')
    def _onchange_parent_property_plan(self):
        if self.parent_property_id:
            self.plan_id = self.parent_property_id.plan_id
        elif not self.is_unit:
            pass
        else:
            self.plan_id = False
            self.analytic_account_id = False

    @api.onchange('is_unit')
    def _onchange_is_unit_analytics(self):
        if not self.is_unit:
            self.analytic_account_id = False
        elif self.parent_property_id:
            self.plan_id = self.parent_property_id.plan_id


class AccountPaymentInhNew(models.Model):
    _inherit = "account.payment"

    date_ch = fields.Char(compute='_compute_get_date')
    mm_invoice_id = fields.Many2one('account.move', string="Invoice")
    
    bank_reference = fields.Char(copy=False)
    cheque_reference = fields.Char(copy=False)
    effective_date = fields.Date('Effective Date',
                                 help='Effective date of PDC', copy=False,
                                 default=False)
    
    
    def _get_deposit_insurance_account(self, tenancy=None):
        """Deposit insurance liability: Property/Unit only."""
        self.ensure_one()
        tenancy = tenancy or self.tenancy_id
        if tenancy:
            return tenancy._get_property_insurance_account()
        return self.env['account.account']

    @api.depends(
        'journal_id', 'partner_id', 'partner_type',
        'is_deposit_receive', 'tenancy_id', 'mm_invoice_id',
    )
    def _compute_destination_account_id(self):
        """Deposit-only counterpart rules; non-deposit payments keep core Odoo accounts.

        Direct deposit receipt (no invoice) → insurance liability.
        Payment of a deposit invoice → that invoice's Deposit Receivable so they reconcile.
        """
        super()._compute_destination_account_id()
        for pay in self:
            if not pay.is_deposit_receive:
                continue
            if pay._property_paying_deposit_receive_invoice():
                receivable = pay._property_get_deposit_invoice_receivable_account()
                if receivable:
                    pay.destination_account_id = receivable
                continue
            insurance = pay._get_deposit_insurance_account()
            if insurance:
                pay.destination_account_id = insurance

    def _get_valid_payment_account_types(self):
        types = super()._get_valid_payment_account_types()
        if not self:
            return types
        # Only direct deposit receipts credit insurance (liability). Invoice-settling
        # deposit payments use receivable, already allowed by core. Non-deposit: unchanged.
        if any(
            pay.is_deposit_receive and not pay._property_paying_deposit_receive_invoice()
            for pay in self
        ):
            return types + ['liability_current', 'liability_non_current']
        return types

    def _prepare_move_line_default_vals(self, write_off_line_vals=None, force_balance=None):
        """Set deposit counterpart account; leave non-deposit payment lines to Odoo."""
        move_line_vals = super()._prepare_move_line_default_vals(
            write_off_line_vals=write_off_line_vals,
            force_balance=force_balance,
        )
        # Determine tenancy for this payment:
        # - Prefer explicit tenancy_id (manual wizard)
        # - Fallback to tenancy on linked invoices (online payments / providers such as MyFatoorah)
        tenancy = self.tenancy_id
        if not tenancy:
            invoices = self.env['account.move']
            tx = self.payment_transaction_id
            if tx:
                # Same invoice resolution as account_payment payment.transaction._create_payment
                if tx.source_transaction_id and tx.operation == tx.source_transaction_id.operation:
                    invoices = tx.source_transaction_id.invoice_ids
                else:
                    invoices = tx.invoice_ids
            elif self.reconciled_invoice_ids:
                invoices = self.reconciled_invoice_ids
            if invoices:
                tenancy = invoices[:1].tenancy_id

        deposit_invoice_receivable = self.env['account.account']
        insurance_account = self.env['account.account']
        if self.is_deposit_receive:
            if self._property_paying_deposit_receive_invoice():
                deposit_invoice_receivable = self._property_get_deposit_invoice_receivable_account()
            else:
                insurance_account = self._get_deposit_insurance_account(tenancy)

        for move_line in move_line_vals:
            amount_currency = move_line.get('amount_currency') or 0.0
            is_counterpart = (
                move_line.get('credit', 0) > 0
                or (self.payment_type == 'inbound' and amount_currency < 0)
            )
            if not is_counterpart:
                continue
            if self.is_deposit_receive and deposit_invoice_receivable:
                move_line['account_id'] = deposit_invoice_receivable.id
            elif self.is_deposit_receive and insurance_account:
                move_line['account_id'] = insurance_account.id
            elif tenancy and not self.is_deposit_receive:
                move_line['tenancy_id'] = tenancy.id
        return move_line_vals

    
    # def _prepare_move_line_default_vals(self, write_off_line_vals=None, force_balance=None):
    #     """Override to add analytic account to journal items during payment"""
    #     move_line_vals = super(AccountPaymentInhNew, self)._prepare_move_line_default_vals(write_off_line_vals)
    #     # Apply the analytic account to all move lines generated by this payment
    #     for move_line in move_line_vals:
    #         if self.is_deposit_receive == True:
    #             if move_line.get('credit') > 0:
    #                 move_line.update({
    #                         'account_id': self.partner_id.tenancy_insurance_id.id
    #                 })
    #         if move_line['credit'] > 0:
    #             if self.tenancy_id and self.is_deposit_receive != True:
    #             # if self.tenancy_id:
    #                 move_line['analytic_account_id'] = self.tenancy_id.id

    #     return move_line_vals


    def _compute_get_date(self):
        for rec in self:
            for line in rec.reconciled_invoice_ids:
                rec.mm_invoice_id = line.id
            if rec.date:
                invoice_date = fields.Date.from_string(rec.invoice_date) or fields.Date.from_string(rec.date)
                ttyme = datetime.combine(invoice_date, time.min)
                locale = self.env.context.get('lang', 'en_US')
                sheet_name = str(babel.dates.format_date(date=ttyme, format='MMMM-y', locale=locale))
                rec.date_ch = sheet_name


class TenantPartnerNew(models.Model):
    _inherit = "tenant.partner"

    civil_number = fields.Char(string='Civil Number')
    passport_number = fields.Char(string='Passport Number')
    country_id = fields.Many2one('res.country', 'Nationality')

    name2 = fields.Char(string='Represented In Name')
    civil_number2 = fields.Char(string='Represented Civil Number')
    passport_number2 = fields.Char(string='Represented Passport Number')
    country_id2 = fields.Many2one('res.country', 'Represented Nationality')
    notes2 = fields.Text('Represented Notes')

    name3 = fields.Char(string="Partner's Name ")
    civil_number3 = fields.Char(string='Partner Civil Number')
    passport_number3 = fields.Char(string='Partner Passport Number')
    country_id3 = fields.Many2one('res.country', 'Partner Nationality')
    notes3 = fields.Text('Partner Notes')

    work_address = fields.Char(string='Work Address')
    


class TenancyRentScheduleNew(models.Model):
    _inherit = "tenancy.rent.schedule"

    is_blocked = fields.Boolean()
    is_created = fields.Boolean()
    # discount_fixed = fields.Float(string="Discount Fixed")
    discount_amount = fields.Float(string="Discount Amount")
    service_amount = fields.Float(string="Service Amount", store=True, compute="compute_service_amount")
    
    @api.depends('tenancy_id.service_schedule_ids.amount')
    def compute_service_amount(self):
        for rec in self:
            if not rec.move_check:
                rec.service_amount = sum(
                    line.amount for line in rec.tenancy_id.service_schedule_ids if line.amount
                )
                
    @api.onchange('cheque_detail', 'note')
    def _onchange_cheque_detail_notes(self):
        for rec in self:
            if rec.invoice_id:
                if rec.cheque_detail:
                    rec.invoice_id.cheque_detail = rec.cheque_detail
                if rec.note:
                    rec.invoice_id.note = rec.note

    def print_invoice_report(self):
        return self.env.ref('pyment_report.mm_multi_invoice_report_action').report_action(self.invoice_id.id)
    
    def get_invoice_lines(self):
        """Generate invoice lines for rent and related services."""
        invoice_lines = []
        
        for rec in self:
            leased = rec.tenancy_id._get_tenancy_property()
            distribution = rec.tenancy_id._get_unit_analytic_distribution()
            tenancy = rec.tenancy_id

            if tenancy.multi_prop and tenancy.prop_ids:
                # Only tenancy Properties-tab lines (ignore invoice snapshots on move_id).
                prop_lines = tenancy.prop_ids.filtered(
                    lambda line: line.property_id and not line.move_id
                )
                for prop_line in prop_lines:
                    unit = prop_line.property_id
                    unit_dist = tenancy._get_analytic_distribution_for_asset(unit)
                    rent_line = {
                        'name': _('Tenancy(Rent) Cost'),
                        'price_unit': prop_line.ground or 0.0,
                        'quantity': 1,
                        'account_id': unit.income_acc_id.id if unit.income_acc_id else False,
                        'tenancy_id': tenancy.id or False,
                        'property_id': unit.id,
                    }
                    if unit_dist:
                        rent_line['analytic_distribution'] = unit_dist
                    invoice_lines.append((0, 0, rent_line))
            else:
                rent_line = {
                    'name': _('Tenancy(Rent) Cost'),
                    'price_unit': rec.amount or 0.00,
                    'quantity': 1,
                    'account_id': leased.income_acc_id.id if leased and leased.income_acc_id else False,
                    'tenancy_id': tenancy.id or False,
                }
                if distribution:
                    rent_line['analytic_distribution'] = distribution
                invoice_lines.append((0, 0, rent_line))

            if rec.discount_amount > 0.00:
                discount_line = {
                'name': _('Tenancy(Discount) Cost'),
                'price_unit': -rec.discount_amount or 0.00,
                'quantity': 1,
                'account_id': (
                    leased.discount_account_id.id
                    if leased and leased.discount_account_id else False
                ),
                }
                if distribution:
                    discount_line['analytic_distribution'] = distribution
                # Multiple Property: last property in Properties tab with a Discount Account
                if rec.tenancy_id.multi_prop:
                    for data in rec.tenancy_id.prop_ids:
                        if data.property_id and data.property_id.discount_account_id:
                            discount_line.update({'account_id': data.property_id.discount_account_id.id})
                invoice_lines.append((0, 0, discount_line))

            for service in rec.tenancy_id.service_schedule_ids:            
                service_line = {
                    'name': _('Service: %s') % (service.service_type_id.name or 'Unknown Service'),
                    'price_unit': service.amount or 0.00,
                    'quantity': 1,
                    'account_id': (
                        leased.service_account_id.id
                        if leased and leased.service_account_id
                        else service.service_type_id.service_account_id.id
                    ),
                    'tenancy_id': rec.tenancy_id.id or False,
                }
                if distribution:
                    service_line['analytic_distribution'] = distribution
                # Update account_id for multi-property tenancies
                if rec.tenancy_id.multi_prop:
                    for data in rec.tenancy_id.prop_ids:
                        if data.property_id and data.property_id.service_account_id:
                            service_line.update({'account_id': data.property_id.service_account_id.id})
                
                invoice_lines.append((0, 0, service_line))
        
        return invoice_lines

    # def get_invloice_lines(self):
    #     """TO GET THE INVOICE LINES"""
    #     inv_line = {}
    #     for rec in self:
    #         inv_line = {
    #             # 'origin': 'tenancy.rent.schedule',
    #             'name': _('Tenancy(Rent) Cost'),
    #             'price_unit': rec.amount or 0.00,
    #             'quantity': 1,
    #             'account_id': rec.tenancy_id.property_id.income_acc_id.id or False,
    #             # 'analytic_distribution': rec.tenancy_id.id or False,
    #             'analytic_account_id': rec.tenancy_id.id,
    #             'analytic_distribution': {rec.tenancy_id.id : 100} if rec.tenancy_id else {},
    #             'discount_fixed': rec.discount_amount,
    #             # 'discount_fixed': rec.discount_fixed,

    #         }
    #         if self.tenancy_id.multi_prop:
    #             for data in self.tenancy_id.prop_ids:
    #                 if data.property_id and data.property_id.income_acc_id:
    #                     for account in data.property_id.income_acc_id:
    #                         account_id = account.id
    #                     inv_line.update({'account_id': account_id})
                        
    #     return [(0, 0, inv_line)]

    def create_invoice(self):
        """
        Create invoice for Rent Schedule.
        @param self: The object pointer
        """
        inv_obj = self.env['account.move']
        for rec in self:
            prop_lines = []
            for rent_line in rec.tenancy_id.prop_ids:
                prop_lines.append((0, 0, {
                    'property_id': rent_line.property_id.id,
                    'ground': rent_line.ground or 0.0,
                }))
            
            inv_line_values = rec.get_invoice_lines()
            leased = rec.tenancy_id._get_tenancy_property()
            inv_values = {
                'partner_id': rec.tenancy_id.tenant_id.parent_id.id or False,
                'move_type': 'out_invoice',
                'property_id': leased.id if leased else False,
                'tenancy_id': rec.tenancy_id.id or False,
                'invoice_date': rec.start_date or False,
                'invoice_date_due': rec.start_date or False,
                'invoice_payment_term_id': False,
                'cheque_detail': rec.cheque_detail or False,
                'rent_residual': rec.rent_residual or False,
                'note': rec.note or False,
                'multi_properitis': rec.tenancy_id.multi_properitis or False,
                'invoice_line_ids': inv_line_values,
                'new_tenancy_id': rec.tenancy_id.id,
                'auto_post': 'at_date',
                'prop_ids': prop_lines,
                'plan_id': rec.tenancy_id.plan_id.id,
                'company_id': rec.tenancy_id.company_id.id,

            }
            invoice_id = inv_obj.with_company(rec.company_id.id).with_context(
                property_rent_schedule_invoice=True,
            ).create(inv_values)
            # for line in invoice_id.invoice_line_ids:
            #     if line.discount_fixed:
            #         # Explicitly compute the percentage discount
            #         line.discount = line._get_discount_from_fixed_discount()

            line_ctx = {
                'skip_invoice_sync': True,
                'check_move_validity': False,
                'mm_skip_deposit_line_sync': True,
            }
            for line in invoice_id.line_ids:
                if line.account_id.account_type == 'asset_receivable':
                    line.with_context(**line_ctx).tenancy_id = rec.tenancy_id.id
                else:
                    line.with_context(**line_ctx).tenancy_id = False

            invoice_id._property_apply_tenancy_receivable_account()
            invoice_id._property_unlink_zero_receivable_lines()
            rec.write({'invoice_id': invoice_id.id, 'has_created': True, 'is_created': True})
        inv_form_id = self.env.ref('account.view_move_form').id
        

        return {
            'view_type': 'form',
            'view_id': inv_form_id,
            'view_mode': 'form',
            'res_model': 'account.move',
            'res_id': self.invoice_id.id,
            'type': 'ir.actions.act_window',
            'target': 'current',
        }


class TenancyCloseWizard(models.TransientModel):
    _name = 'tenancy.close.wizard'
    _description = 'Tenancy Close Wizard'

    tenancy_id = fields.Many2one(
        'property.tenancy',
        string='Tenancy',
        required=True,
        readonly=True,
    )
    close_date = fields.Date(
        string='Close Date',
        required=True,
    )
    
    def action_confirm_close(self):
        """Confirm closing tenancy but only block if an un-invoiced schedule exists
        in the same month and year as the close date.
        """
        self.ensure_one()
        tenancy = self.tenancy_id

        if not self.close_date:
            raise UserError(_("Please select a close date."))

        # Get the close month and year
        close_month = self.close_date.month
        close_year = self.close_date.year

        # Find rent schedules in the same month/year
        same_month_schedules = tenancy.rent_schedule_ids.filtered(
            lambda r: r.start_date
            and r.start_date.month == close_month
            and r.start_date.year == close_year
        )

        # If there is any schedule in this month that is not invoiced
        unposted_schedules = same_month_schedules.filtered(lambda r: not r.move_check)
        if unposted_schedules:
            raise UserError(_(
                "You cannot close this tenancy.\n"
                "Please create an invoice for the rent schedule(s) in %s %s before closing."
            ) % (self.close_date.strftime('%B'), self.close_date.year))
        
         # Find rent schedules after the close date
        future_schedules = tenancy.rent_schedule_ids.filtered(
            lambda r: r.start_date and r.start_date > self.close_date
        )

        # Check if any of them are already posted (move_check=True)
        posted_schedules = future_schedules.filtered(lambda r: r.move_check)
        if posted_schedules:
            raise UserError("You cannot close this tenancy because some future rent schedules are already invoiced/posted.")

        # Optionally delete any unposted schedules before close date (your rule)
        to_unlink = tenancy.rent_schedule_ids.filtered(
            lambda r: not r.move_check and r.start_date and r.start_date < self.close_date
        )
        to_unlink.unlink()

        # Close tenancy
        tenancy.close_with_date(self.close_date)

        return {'type': 'ir.actions.act_window_close'}
    
 
    
 

class AccountAnalyticAccountNew(models.Model):
    _inherit = "property.tenancy"
    _order = 'unit_serial_number, code, id'

    @api.model
    def action_open_renewal_reminder(self):
        """Sync Renewal/Expired states, then open the renewal reminder list."""
        self._sync_renewal_reminder_states()
        return self.env.ref(
            'mm_property_inherit_new.action_tenancy_expiration_reminder',
        ).read()[0]

    unit_serial_number = fields.Integer(
        string='Serial Number',
        related='unit_id.serial_number',
        store=True,
        index=True,
    )
    tenancy_location_display = fields.Char(
        string='Property / Floor / Unit',
        compute='_compute_tenancy_location_display',
        store=True,
    )

    @api.depends(
        'property_id',
        'property_id.name',
        'unit_id',
        'unit_id.name',
        'unit_id.floor',
        'unit_id.parent_property_id',
        'unit_id.parent_property_id.name',
    )
    def _compute_tenancy_location_display(self):
        for rec in self:
            building = rec.property_id or rec.unit_id.parent_property_id
            unit = rec.unit_id
            parts = []
            if building:
                parts.append((building.display_name or building.name or '').strip())
            if unit:
                floor_txt = (unit.floor or '').strip()
                if floor_txt:
                    parts.append(floor_txt)
                parts.append((unit.display_name or unit.name or '').strip())
            elif building:
                floor_txt = (building.floor or '').strip()
                if floor_txt:
                    parts.append(floor_txt)
            rec.tenancy_location_display = ' / '.join(p for p in parts if p)

    legal_type_id = fields.Many2one('legal.type', string='Legal Type', )
    legal = fields.Boolean(string='Legal', )
    legal_case = fields.Boolean(string='Legal Case', )
    legal_date = fields.Date(string='Legal Date')
    legal_attachment = fields.Many2many('ir.attachment', 'id_attachment_rel', 'id_ref', 'attach_ref',
                                        string="Legal Attachment")
    property_ids = fields.Many2many('account.asset', 'property_ids0', 'property_ids00', 'property_ids000',
                                    string='Units')

    contract_count = fields.Integer(compute='get_mm_contract_count')
    # Keep translate=True like core analytic account; omitting it breaks EN/AR on create.
    name = fields.Char('Description', required=False, translate=True)
    run_comp = fields.Boolean(compute='_compute_run_func')
    plan_id = fields.Many2one(
        comodel_name='account.analytic.plan',
        string='Analytic Plan')
    
    discount_ids = fields.One2many('discount.rent', 'tenancy_id', string='Discount')
    service_ids = fields.One2many('service.rent', 'tenancy_id', string='Services')
    service_schedule_ids = fields.One2many('service.schedule', 'tenancy_id', string='Services Schedule')
    
    show_renew_button = fields.Boolean(
        string='Show Renew Button',
        compute='_compute_show_renew_button',
        store=False,
        readonly=True
    )
    
    def _compute_show_renew_button(self):
        for record in self:
            today = date.today()
            one_month_later = today + relativedelta(months=1)
            
            # Expiring Soon (Next Month)
            expiring_soon = record.date and today <= record.date <= one_month_later
            
            # Past expiry while still In Progress
            expired_open = record.date and record.date < today and record.state == 'open'
            expired_status = record.state == 'expired'

            record.show_renew_button = expiring_soon or expired_open or expired_status
    
    # def button_close(self):
    #     """
    #     Change Tenancy state to close and delete rent_schedule_ids 
    #     that are not move_check = True.
    #     """
    #     for rec in self:
    #         # Find rent schedules that are not confirmed
    #         rent_schedules = rec.rent_schedule_ids.filtered(lambda r: not r.move_check)
    #         # Unlink them (delete from DB)
    #         rent_schedules.unlink()

    #         # Then close tenancy
    #         rec.write({'state': 'close'})
    #         rec.close_date = fields.Date.today()

    
    def button_close(self):
        """Open the tenancy close wizard."""
        self.ensure_one()
        return {
            'name': 'Close Tenancy',
            'type': 'ir.actions.act_window',
            'res_model': 'tenancy.close.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_tenancy_id': self.id},
        }

    def close_with_date(self, close_date):
        """
        Close the tenancy — remove rent schedules after close date and update tenancy state/date.
        """
        for rec in self:
            # Find and delete future rent schedules
            future_schedules = rec.rent_schedule_ids.filtered(lambda r: r.start_date and r.start_date > close_date)
            future_schedules.unlink()

            # Update tenancy info
            rec.write({
                'state': 'close',
                'close_date': close_date,
            })
    
    
    def link_invoices_to_rent_schedules(self):
        """Link each rent schedule to the matching invoice based on date and tenancy."""
        for tenancy in self:
            # Get all invoices for this tenancy once
            invoices = self.env['account.move'].search([
                ('new_tenancy_id', '=', tenancy.id),
                ('move_type', '=', 'out_invoice'),
                ('state', '!=', 'cancel'),
            ])
            
            for rent_schedule in tenancy.rent_schedule_ids:
                # Only process if no invoice is linked yet
                if not rent_schedule.invoice_id and rent_schedule.start_date:
                    # Find invoice matching by date
                    invoice = invoices.filtered(lambda inv: inv.invoice_date == rent_schedule.start_date)
                    
                    if invoice:
                        rent_schedule.invoice_id = invoice[0].id
                        rent_schedule.has_created = True
                        if 'is_created' in rent_schedule._fields:
                            rent_schedule.is_created = True

                        tenancy.message_post(
                            body=(
                                f"Invoice <b>{invoice[0].name or invoice[0].ref}</b> "
                                f"has been linked to rent schedule dated <b>{rent_schedule.start_date}</b>."
                            ),
                            message_type="comment",
                            subtype_xmlid="mail.mt_note",
                        )


    
    @api.depends('partner_id')
    def _compute_display_name(self):
        for analytic in self:
            name = analytic.name
            # pass
            # if analytic.code:
            #     name = f'[{analytic.code}] {name}'
            # if analytic.partner_id.commercial_partner_id.name:
            #     name = f'{name} - {analytic.partner_id.commercial_partner_id.name}'
            analytic.display_name = name
    

    def _compute_run_func(self):
        for rec in self:
            rec.run_comp = True
            rec._compute_total_rent()
            
    @api.depends('rent_schedule_ids', 'rent', 'rent_type_id')
    def _compute_total_rent(self):
        """
        Calculate the Total Rent based on the type of tenancy (Monthly, Yearly, Weekly).
        """
        for tenancy_brw in self:
            tenancy_brw.total_rent = 0
            rt = tenancy_brw.rent_type_id
            if rt and rt.renttype == 'Days':
                days = tenancy_brw.duration or 0
                tenancy_brw.total_rent = (tenancy_brw.rent / 30.0) * days if days else 0.0
            elif rt and rt.name.isdigit():
                rent_duration = int(rt.name)
                if rt.renttype == 'Monthly':
                    tenancy_brw.total_rent = tenancy_brw.rent * rent_duration
                elif rt.renttype == 'Yearly':
                    tenancy_brw.total_rent = tenancy_brw.rent * (rent_duration * 12)
                elif rt.renttype == 'Weekly':
                    tenancy_brw.total_rent = tenancy_brw.rent * (rent_duration / 4)
        

    # @api.depends('rent_schedule_ids', 'rent', 'rent_type_id')
    # def _compute_total_rent(self):
    #     """
    #     This method is used to calculate Total Rent of current Tenancy.
    #     @param self: The object pointer
    #     @return: Calculated Total Rent.
    #     """
    #     for tenancy_brw in self:
    #         tenancy_brw.total_rent = 0
    #         if tenancy_brw.rent_type_id.renttype == 'Monthly':
    #             tenancy_brw.total_rent = tenancy_brw.rent * int(tenancy_brw.rent_type_id.name)
    #         if tenancy_brw.rent_type_id.renttype == 'Yearly':
    #             tenancy_brw.total_rent = tenancy_brw.rent * (int(tenancy_brw.rent_type_id.name) * 12)
    #         if tenancy_brw.rent_type_id.renttype == 'Weekly':
    #             tenancy_brw.total_rent = tenancy_brw.rent * (int(tenancy_brw.rent_type_id.name) / 4)

    def name_get(self):
        res = []
        for analytic in self:
            name = analytic.name
            if analytic.code:
                name = analytic.code
            res.append((analytic.id, name))
        return res
    
 

    # def button_close(self):
    #     """
    #     This button method is used to Change Tenancy state to close.
    #     @param self: The object pointer
    #     """
    #     for rec in self:
    #         rec.write({'state': 'close'})
    #         rec.close_date = fields.Date.today()

    @api.onchange('code')
    def _onchange_mm_code(self):
        for rec in self:
            if rec.code:
                rec.name = str(rec.code)

    def _mm_sync_name_en_from_arabic(self):
        """When users create/edit in Arabic, EN `name` can stay as '/' or empty. Mirror Arabic into en_US."""
        lang_ar = 'ar_001'
        lang_en = 'en_US'
        active_langs = {code for code, _name in self.env['res.lang'].get_installed()}
        if lang_ar not in active_langs or lang_en not in active_langs:
            return
        bad_en_placeholders = {'', '/'}
        for rec in self:
            name_ar = (rec.with_context(lang=lang_ar).name or '').strip()
            name_en = (rec.with_context(lang=lang_en).name or '').strip()
            if not name_ar:
                continue
            if name_en and name_en not in bad_en_placeholders:
                continue
            rec.with_context(lang=lang_en, **{MM_SKIP_NAME_EN_AR_SYNC: True}).write({
                'name': rec.with_context(lang=lang_ar).name,
            })

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec in records:
            if rec.code:
                rec.write({'name': str(rec.code)})
        records._mm_sync_name_en_from_arabic()
        return records

    def write(self, vals):
        res = super().write(vals)
        if self.env.context.get(MM_SKIP_NAME_EN_AR_SYNC):
            return res
        if any(k in vals for k in ('name', 'code')):
            self._mm_sync_name_en_from_arabic()
        return res

    def open_mm_contract(self):
        return {
            'name': _('Contract'),
            'domain': [('tenancy_id', '=', self.id)],
            'view_type': 'form',
            'res_model': 'property.contract.template',
            'view_id': False,
            'view_mode': 'list,form',
            'type': 'ir.actions.act_window',
            'context': {
                'default_tenancy_id': self.id,
            }
        }

    def get_mm_contract_count(self):
        count = self.env['property.contract.template'].search_count([('tenancy_id', '=', self.id)])
        self.contract_count = count

    def _get_tenancy_property(self):
        """Leased asset: Unit when set, otherwise Property."""
        self.ensure_one()
        return self.unit_id or self.property_id

    def _get_unit_analytic_distribution(self):
        """Analytic distribution from the Unit analytic account (old analytic distribution)."""
        self.ensure_one()
        return self._get_analytic_distribution_for_asset(self._get_tenancy_property())

    def _get_analytic_distribution_for_asset(self, asset):
        """Analytic distribution for one property/unit (multi-property rent invoice lines)."""
        self.ensure_one()
        if not asset:
            return {}
        if asset.is_unit and not asset.analytic_account_id:
            asset._sync_property_analytics()
        aa = asset.analytic_account_id
        return {str(aa.id): 100} if aa else {}

    def _get_insurance_account_for_asset(self, asset):
        """Insurance liability account for one unit (multi-property deposit invoice lines)."""
        if not asset:
            return self.env['account.account']
        if asset.insurance_account_id:
            return asset.insurance_account_id
        parent = asset.parent_property_id
        if parent and parent.insurance_account_id:
            return parent.insurance_account_id
        return self.env['account.account']

    def _prepare_deposit_receive_invoice_lines(self):
        """One deposit/insurance line per unit when Multiple Property is enabled."""
        self.ensure_one()
        if self.multi_prop and self.prop_ids:
            lines = []
            for prop_line in self.prop_ids:
                unit = prop_line.property_id
                if not unit:
                    continue
                insurance = self._get_insurance_account_for_asset(unit)
                if not insurance:
                    raise ValidationError(_(
                        'Please configure the Insurance Account on unit %s or its parent property.',
                        unit.display_name,
                    ))
                line_vals = {
                    'name': _('Deposit Received') or '',
                    'quantity': 1,
                    'price_unit': prop_line.deposit or 0.0,
                    'account_id': insurance.id,
                    'property_id': unit.id,
                }
                unit_dist = self._get_analytic_distribution_for_asset(unit)
                if unit_dist:
                    line_vals['analytic_distribution'] = unit_dist
                lines.append((0, 0, line_vals))
            if not lines:
                raise ValidationError(_(
                    'Add at least one unit with a deposit amount on the Properties tab.'
                ))
            return lines
        return super()._prepare_deposit_receive_invoice_lines()

    def _deposit_receive_invoice_extra_values(self):
        self.ensure_one()
        values = super()._deposit_receive_invoice_extra_values()
        if not self.multi_prop or not self.prop_ids:
            return values
        prop_lines = []
        for rent_line in self.prop_ids:
            prop_lines.append((0, 0, {
                'property_id': rent_line.property_id.id,
                'ground': rent_line.ground or 0.0,
                'deposit': rent_line.deposit or 0.0,
            }))
        values.update({
            'prop_ids': prop_lines,
            'multi_properitis': self.multi_properitis or False,
            'plan_id': self.plan_id.id,
        })
        return values

    @api.onchange('property_id')
    def _onchange_property_id001(self):
        for rec in self:
            prop = rec.property_id
            if not prop:
                rec.plan_id = False
                rec.unit_id = False
                continue
            # If user picked a unit in Property, move it to Unit and keep parent as Property.
            if prop.is_unit:
                parent = prop.parent_property_id
                rec.unit_id = prop
                rec.plan_id = prop.plan_id or (parent.plan_id if parent else False)
                rec.property_id = parent
                if prop.ground_rent:
                    rec.rent = prop.ground_rent
                if prop.rent_type_id:
                    rec.rent_type_id = prop.rent_type_id
            else:
                rec.plan_id = prop.plan_id
                if rec.unit_id and rec.unit_id.parent_property_id != prop:
                    rec.unit_id = False

    @api.onchange('unit_id')
    def _onchange_unit_id(self):
        for rec in self:
            unit = rec.unit_id
            if not unit:
                continue
            if unit.parent_property_id and rec.property_id != unit.parent_property_id:
                rec.property_id = unit.parent_property_id
            rec.plan_id = unit.plan_id or (
                unit.parent_property_id.plan_id if unit.parent_property_id else False
            )
            if unit.ground_rent:
                rec.rent = unit.ground_rent
            if unit.rent_type_id:
                rec.rent_type_id = unit.rent_type_id

    @api.onchange('property_manager_id')
    def domain_property_id(self):
        self.property_id = False
        self.unit_id = False
        self.plan_id = False
        return {
            'domain': {
                'property_id': [
                    ('property_manager', '=', self.property_manager_id.id),
                    ('property_state', '=', 'draft'),
                    ('property_sale_rent', '=', 'rent'),
                    ('is_unit', '=', False),
                ],
                'unit_id': [
                    ('property_manager', '=', self.property_manager_id.id),
                    ('property_state', '=', 'draft'),
                    ('property_sale_rent', '=', 'rent'),
                    ('is_unit', '=', True),
                    ('parent_property_id', '=', self.property_id.id if self.property_id else False),
                ],
            }
        }

    def write(self, vals):
        res = super().write(vals)
        if vals.get('state') in ('open', 'close'):
            for rec in self.filtered(lambda r: r.resident_type == 'tenant_tenancy'):
                leased = rec._get_tenancy_property()
                if not leased:
                    continue
                if vals['state'] == 'open':
                    leased.write({
                        'current_tenant_id': rec.tenant_id.id if rec.tenant_id else False,
                        'property_state': 'normal',
                    })
                else:
                    leased.write({
                        'property_state': 'draft',
                        'current_tenant_id': False,
                    })
                # If Unit is set, do not leave the parent Property marked as leased.
                if rec.unit_id and rec.property_id and rec.property_id != rec.unit_id and not rec.property_id.is_unit:
                    if rec.property_id.property_state in ('book', 'normal'):
                        rec.property_id.write({
                            'property_state': 'draft',
                            'current_tenant_id': False,
                        })
        return res

    def compute_amount_in_word_en(self, amount):
        if self.env.user.lang == 'en_US':
            num_word = str(self.currency_id.amount_to_text(amount)) + ' only'
            return num_word
        elif self.env.user.lang == 'ar_001':
            num_word = num2words(amount, to='currency', lang=self.env.user.lang)
            num_word = str(num_word) + ' فقط'
            return num_word

    def amount_text_arabic(self, amount):
        return amount_to_text_arabic(amount, self.company_id.currency_id.name)

    def _cron_run_action(self):
        analytic = self.env['property.tenancy'].sudo().search([('state', '=', 'open')])
        for rec in analytic:
            for line in rec.rent_schedule_ids:
                if not line.is_created:
                    if line.start_date == fields.Date.today():
                        line.create_invoice()
                        line.is_created = True

    # def _cron_run_action(self):
    #     company = self.env['res.company'].search([])
    #     for com in company:
    #         analytic = self.env['account.analytic.account'].sudo().search([('state', '=', 'open'),('company_id', '=', com.id)])
    #         for rec in analytic:
    #             for line in rec.rent_schedule_ids:
    #                 if not line.is_created:
    #                     if line.start_date == fields.Date.today():
    #                         inv_obj = self.env['account.move']
    #                         lines = [(5, 0, 0)]
    #                         vals = {
    #                             # 'origin': 'tenancy.rent.schedule',
    #                             'name': _('Tenancy(Rent) Cost'),
    #                             'price_unit': line.amount or 0.00,
    #                             'quantity': 1,
    #                             'account_id': line.tenancy_id.property_id.income_acc_id.id or False,
    #                             'analytic_account_id': line.tenancy_id.id or False,
    #                         }
    #                         lines.append((0, 0, vals))
    #                         inv_line_values = lines
    #                         inv_values = {
    #                             'partner_id': line.tenancy_id.tenant_id.parent_id.id or False,
    #                             'move_type': 'out_invoice',
    #                             'property_id': line.tenancy_id.property_id.id or False,
    #                             'tenancy_id': line.tenancy_id.id or False,
    #                             'invoice_date': line.start_date or False,
    #                             'cheque_detail': line.cheque_detail or False,
    #                             'rent_residual': line.rent_residual or False,
    #                             'note': line.note or False,
    #                             'invoice_line_ids': inv_line_values,
    #                             'new_tenancy_id': line.tenancy_id.id,
    #                             'company_id': line.company_id.id,
    #                             'auto_post': True
    #                         }
    #                         print("inv_values", inv_values)
    #                         invoice_id = inv_obj.create(inv_values)
    #                         line.write({'invoice_id': invoice_id.id, 'is_invoiced': True, 'is_created': True})
    #                         line.is_created = True

    def _cron_old_invoice_run_action(self):
        active_id = self._context.get('active_ids') or self._context.get('active_id')
        analytic = self.env['property.tenancy'].sudo().search([('state', '=', 'open'), ('id', '=', active_id)])
        for rec in analytic:
            for line in rec.rent_schedule_ids:
                if not line.is_created:
                    if line.start_date <= fields.Date.today():
                        line.create_invoice()
                        line.is_created = True
                        
                        
    def automatic_close_action(self):
        """Automatically close tenancy if all checks pass."""
        self.ensure_one()

        if not self.close_date:
            raise UserError(_("Please select a close date."))

        close_month = self.close_date.month
        close_year = self.close_date.year

        # Rent schedules in same month/year
        same_month_schedules = self.rent_schedule_ids.filtered(
            lambda r: r.start_date
            and r.start_date.month == close_month
            and r.start_date.year == close_year
        )

        # Block if any schedule not invoiced
        unposted_schedules = same_month_schedules.filtered(lambda r: not r.move_check)
        if unposted_schedules:
            raise UserError(_(
                "You cannot close this tenancy.\n"
                "Please create an invoice for the rent schedule(s) in %s %s before closing."
            ) % (self.close_date.strftime('%B'), self.close_date.year))

        # Block if any future rent schedules are invoiced
        future_schedules = self.rent_schedule_ids.filtered(
            lambda r: r.start_date and r.start_date > self.close_date
        )
        posted_schedules = future_schedules.filtered(lambda r: r.move_check)
        if posted_schedules:
            raise UserError(
                "You cannot close this tenancy because some future rent schedules are already invoiced/posted."
            )
        
        future_schedules = self.rent_schedule_ids.filtered(lambda r: r.start_date and r.start_date > self.close_date)
        future_schedules.unlink()
        # Delete any unposted schedules before close date
        # to_unlink = self.rent_schedule_ids.filtered(
        #     lambda r: not r.move_check and r.start_date and r.start_date < self.close_date
        # )
        # to_unlink.unlink()
        
        # Close the analytic account
        self.write({
            'state': 'close',
            'close_date': self.close_date,
        })

        # Post success message to chatter
        self.message_post(
            body=_("Tenancy automatically closed on %s.") % (self.close_date)
        )

        return True

    @api.model
    def _cron_automatic_close_action(self):
        """Cron job to automatically close tenancies on the close date."""
        today = fields.Date.today()
        analytic_accounts = self.sudo().search([
            ('close_date', '=', today),
            ('state', '!=', 'close'),
            ('state', '=', 'open'),
        ])
        for rec in analytic_accounts:
            try:
                rec.automatic_close_action()
                rec.message_post(
                    body=_(" Tenancy automatically closed successfully on %s.") % (today)
                )
            except Exception as e:
                # Post error message to chatter instead of _logger.error
                rec.message_post(
                    body=_(" Automatic closing failed: %s") % str(e)
                )
        return True
    
    # def _cron_automatic_close_action(self):
    #     analytic = self.env['account.analytic.account'].sudo().search([])
    #     for rec in analytic:
    #         if rec.close_date:
    #             if rec.close_date == fields.Date.today():
    #                 rec.button_close()
    #                 # rec.state = 'close'
