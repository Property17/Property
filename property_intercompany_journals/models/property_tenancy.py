# -*- coding: utf-8 -*-
from odoo import fields, models


class PropertyTenancy(models.Model):
    _inherit = 'property.tenancy'

    intercompany_scheme_id = fields.Many2one(
        'property.intercompany.scheme',
        string='Intercompany scheme',
        domain="[('company_id', '=', company_id)]",
        help='Optional for payment unified entries only. '
             'Invoice target company comes from the property manager on each property / line.',
    )