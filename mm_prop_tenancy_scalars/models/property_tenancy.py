# -*- coding: utf-8 -*-
from odoo import api, fields, models
from dateutil.relativedelta import relativedelta

class PropertyTenancy(models.Model):
    _inherit = "property.tenancy"

    plan_id = fields.Many2one(
        comodel_name='account.analytic.plan',
        string='Analytic Plan')

    contract_attachment = fields.Binary(
        string='Tenancy Contract',
        help='Contract document attachment for selected property')

    is_property = fields.Boolean(
        string='Is Property?')

    resident_type = fields.Selection(
        [('tenant_tenancy', 'Tenant Tenancy')], string="Resident Type")

    rent_entry_chck = fields.Boolean(
        string='Rent Entries Check',
        default=False)

    deposit_received = fields.Boolean(
        string='Deposit Received',
        default=False,
        readonly=False,
        copy=False,
        tracking=True,
        help="True if deposit amount received for current Tenancy.")

    deposit_return = fields.Boolean(
        string='Deposit Returned',
        default=False,
        type='boolean',
        compute='compute_amount_return',
        copy=False,
         tracking=True,
        help="True if deposit amount returned for current Tenancy.")

    code = fields.Char(
        string='Reference',
        default="/",  tracking=True,)

    doc_name = fields.Char(
        string='Filename')

    date = fields.Date(
        string='Expiration Date',
        index=True,
        compute="_compute_date",
        store=True,
        help="Tenancy contract end date.")

    date_start = fields.Date(
        string='Start Date',
         tracking=True,
        default=fields.Date.context_today,
        help="Tenancy contract start date .")

    duration = fields.Integer(
        string="Duration",
         tracking=True,
        help="Duration in days.",
    )

    ten_date = fields.Date(
        string='Date',
        default=fields.Date.context_today,
        index=True,
        help="Tenancy contract creation date.")

    amount_fee_paid = fields.Integer(
        string='Amount of Fee Paid')

    manager_id = fields.Many2one(
        comodel_name='res.users',
        string='Account Manager',
        help="Manager of Tenancy.")

    tenant_id = fields.Many2one(
        comodel_name='res.partner',
         tracking=True,
        string='Tenant',
        domain="[('tenant', '=', True)]",
        help="Tenant Name of Tenancy.")

    contact_id = fields.Many2one(
        comodel_name='res.partner',
        string='Contact',
        help="Contact person name.")

    rent = fields.Monetary(
        string='Tenancy Rent',
         tracking=True,
        currency_field='currency_id',
        help="Tenancy rent for selected property per Month.")

    deposit = fields.Monetary(
        string='Deposit',
        default=0.0,
        currency_field='currency_id',
        copy=False,
        help="Deposit amount for tenancy.")

    total_rent = fields.Monetary(
        string='Total Rent',
        store=True,
        readonly=True,
        currency_field='currency_id',
        compute='_compute_total_rent',
        help='Total rent of this Tenancy.')

    amount_return = fields.Monetary(
        string='Amount Deposit Returned',
        default=0.0,
        currency_field='currency_id',
        copy=False,
        help="Deposit Returned amount for Tenancy.")

    total_debit_amt = fields.Monetary(
        string='Total Debit Amount',
        default=0.0,
        compute='_compute_total_debit_amt',
        currency_field='currency_id')

    total_credit_amt = fields.Monetary(
        string='Total Credit Amount',
        default=0.0,
        compute='_compute_total_credit_amt',
        currency_field='currency_id')

    total_deb_cre_amt = fields.Monetary(
        string='Total Expenditure',
        default=0.0,
        compute='_compute_total_deb_cre_amt',
        currency_field='currency_id')

    description = fields.Text(
        string='Description',
        help='Additional Terms and Conditions')

    duration_cover = fields.Text(
        string='Duration of Cover',
        help='Additional Notes')

    acc_pay_dep_rec_id = fields.Many2one(
        comodel_name='account.payment',
        string='Account Payment',
        copy=False,
        help="Deposit received via customer payment.")

    acc_inv_dep_rec_id = fields.Many2one(
        comodel_name='account.move',
        string='Deposit Receive Invoice',
        copy=False,
        help="Customer invoice created to receive tenancy deposit.")

    acc_pay_dep_ret_id = fields.Many2one(
        comodel_name='account.payment',
        string='Tenancy Manager',
        copy=False,
        help="Manager of Tenancy.")

    rent_type_id = fields.Many2one(
        comodel_name='res.partner',
        string='Rent Type')

    deposit_scheme_type = fields.Selection(
        [('insurance', 'Insurance-based')],
        'Type of Scheme')

    state = fields.Selection(
        [('template', 'Template'),
         ('draft', 'New'),
         ('book', 'Booked'),
         ('open', 'In Progress'),
         ('pending', 'To Renew'),
         ('close', 'Closed'),
         ('blocked', 'Blocked'),
         ('cancelled', 'Cancelled')],
        string='Status',
        required=True,
        copy=False,
        tracking=True,
        default='draft')

    invoice_id = fields.Many2one(
        comodel_name='account.move',
        copy=False,
        string='Invoice')

    multi_prop = fields.Boolean(
        string='Multiple Property',
        help="Check this box Multiple property.")

    penalty_a = fields.Boolean(
        'Penalty')

    recurring = fields.Boolean(
        'Recurring')

    main_cost = fields.Float(
        string='Maintenance Cost',
        default=0.0,
        help="Insert maintenance cost")

    tenancy_cancelled = fields.Boolean(
        string='Tanency Cancelled',
        default=False)

    property_id = fields.Many2one(
        comodel_name='account.asset',
        string='Property',
        copy=False,
        help="Name of Property."
    )

    property_manager_id = fields.Many2one(comodel_name='res.partner', string='Property Manager')

    schedule_start_from = fields.Selection(
        [('start_date', 'Start Date'),
         ('chosen_date', 'Chosen Date')],
        string='Schedule Start From',
        default='start_date',  tracking=True)

    chosen_date = fields.Date(
        string='Chosen Date',
        tracking=True,
        help="Tenancy contract start date .")

    partner_id = fields.Many2one('res.partner' , string='Customer')

    multi_properitis = fields.Text(
        string='Properties',
        help="Multiple property.",
        store=True)
