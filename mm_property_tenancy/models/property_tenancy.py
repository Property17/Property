# -*- coding: utf-8 -*-
from odoo import fields, models


class PropertyTenancy(models.Model):
    """Dedicated tenancy contract model.

    Separated from account.analytic.account so Property/Unit analytic plans
    are not polluted by tenancy workflow records.
    """
    _name = 'property.tenancy'
    _description = 'Property Tenancy'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'code, id'

    name = fields.Char(string='Name', required=True, tracking=True)
    active = fields.Boolean(default=True)
    code = fields.Char(string='Reference', default='/', tracking=True)
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='company_id.currency_id',
        store=True,
        readonly=True,
    )
