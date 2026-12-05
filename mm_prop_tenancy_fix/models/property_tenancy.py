# -*- coding: utf-8 -*-
from odoo import fields, models


class PropertyTenancy(models.Model):
    _inherit = 'property.tenancy'

    # Use res.partner until property_management reload maps tenant.partner
    tenant_id = fields.Many2one('res.partner', string='Tenant')
    ten_date = fields.Date(string='Date', default=fields.Date.context_today, index=True)
    contact_id = fields.Many2one('res.partner', string='Contact')
    manager_id = fields.Many2one('res.users', string='Account Manager')
    rent_type_id = fields.Many2one('res.partner', string='Rent Type (temp)')
    duration = fields.Integer(string='Duration')
    schedule_start_from = fields.Selection([
        ('start_date', 'Start Date'),
        ('chosen_date', 'Chosen Date'),
    ], default='start_date')
    chosen_date = fields.Date(string='Chosen Date')
    deposit_received = fields.Boolean(default=False, copy=False)
    deposit_return = fields.Boolean(default=False, copy=False)
    amount_return = fields.Monetary(currency_field='currency_id', default=0.0)
    total_rent = fields.Monetary(currency_field='currency_id')
    total_debit_amt = fields.Monetary(currency_field='currency_id')
    total_credit_amt = fields.Monetary(currency_field='currency_id')
    total_deb_cre_amt = fields.Monetary(currency_field='currency_id')
    description = fields.Text()
    duration_cover = fields.Text()
    multi_prop = fields.Boolean()
    multi_properitis = fields.Text()
    contract_attachment = fields.Binary()
    doc_name = fields.Char()
    amount_fee_paid = fields.Integer()
    main_cost = fields.Float()
    penalty_a = fields.Boolean()
    recurring = fields.Boolean()
    tenancy_cancelled = fields.Boolean()
    rent_entry_chck = fields.Boolean()
    deposit_scheme_type = fields.Selection([('insurance', 'Insurance-based')])
    acc_pay_dep_rec_id = fields.Many2one('account.payment', copy=False)
    acc_inv_dep_rec_id = fields.Many2one('account.move', copy=False)
    acc_pay_dep_ret_id = fields.Many2one('account.payment', copy=False)
    invoice_id = fields.Many2one('account.move', copy=False)
