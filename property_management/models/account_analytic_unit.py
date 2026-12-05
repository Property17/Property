# -*- coding: utf-8 -*-
"""Keep a thin flag on real Odoo analytic accounts used for Unit costing.

Tenancy contracts live on property.tenancy and must not reuse this model.
"""
from odoo import fields, models


class AccountAnalyticAccountUnit(models.Model):
    _inherit = 'account.analytic.account'

    is_property = fields.Boolean(
        string='Is Property Tenancy (legacy)',
        default=False,
        help='Legacy flag. Unit analytic accounts are created with False. '
             'Tenancy contracts use property.tenancy.',
    )
