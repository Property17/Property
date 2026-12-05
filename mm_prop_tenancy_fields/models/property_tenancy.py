# -*- coding: utf-8 -*-
from odoo import fields, models


class PropertyTenancy(models.Model):
    _inherit = 'property.tenancy'

    # Minimal fields so security domains / menus work before full property_management reload
    tenant_id = fields.Many2one('res.partner', string='Tenant')
    property_id = fields.Many2one('account.asset', string='Property', copy=False)
    property_manager_id = fields.Many2one('res.partner', string='Property Manager')
    resident_type = fields.Selection([('tenant_tenancy', 'Tenant Tenancy')], string='Resident Type')
    is_property = fields.Boolean(string='Is Property?', default=True)
    state = fields.Selection(
        [
            ('template', 'Template'),
            ('draft', 'New'),
            ('book', 'Booked'),
            ('open', 'In Progress'),
            ('pending', 'To Renew'),
            ('close', 'Closed'),
            ('blocked', 'Blocked'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        default='draft',
        required=True,
        copy=False,
    )
    unit_id = fields.Many2one(
        'account.asset',
        string='Unit',
        copy=False,
        domain="[('is_property', '=', True), ('is_unit', '=', True)]",
    )
    plan_id = fields.Many2one('account.analytic.plan', string='Analytic Plan')
    partner_id = fields.Many2one('res.partner', string='Customer')
    date_start = fields.Date(string='Start Date', default=fields.Date.context_today)
    date = fields.Date(string='Expiration Date')
    deposit = fields.Monetary(string='Deposit', currency_field='currency_id', default=0.0)
    rent = fields.Monetary(string='Tenancy Rent', currency_field='currency_id')
