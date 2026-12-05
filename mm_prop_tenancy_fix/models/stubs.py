# -*- coding: utf-8 -*-
from odoo import fields, models


class TenantPartnerStub(models.Model):
    """Stub so property.tenancy can load before property_management."""
    _name = 'tenant.partner'
    _description = 'Tenant Partner'
    _inherit = ['mail.thread']
    name = fields.Char(required=True)
    tenant = fields.Boolean(default=True)
    parent_id = fields.Many2one('res.partner', string='Contact')


class RentTypeStub(models.Model):
    _name = 'rent.type'
    _description = 'Rent Type'
    name = fields.Char(required=True)
