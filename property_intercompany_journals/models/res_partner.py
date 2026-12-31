# -*- coding: utf-8 -*-
from odoo import _, api, models
from odoo.exceptions import ValidationError


class ResPartner(models.Model):
    _inherit = 'res.partner'

    @api.constrains('is_manager', 'company_id')
    def _check_property_manager_company(self):
        for partner in self.filtered('is_manager'):
            if not partner.company_id:
                raise ValidationError(
                    _(
                        'Property managers must have a company set '
                        '(e.g. Marina or Lamarina). '
                        'Open the manager contact and set Company.'
                    )
                )