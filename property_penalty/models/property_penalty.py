# See LICENSE file for full copyright and licensing details

from odoo import models, fields, _
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta


class AccountAnalyticAccount(models.Model):
    _inherit = "property.tenancy"

    penalty = fields.Float(
        string='Penalty (%)')
    penalty_day = fields.Integer(
        string='Penalty Count After Days')


class TenancyRentSchedule(models.Model):
    _inherit = "tenancy.rent.schedule"
    _rec_name = "tenancy_id"
    _order = 'start_date'

    penalty_amount = fields.Float(
        string='Penalty Amount')

    def calculate_penalty(self):
        """
        This Method is used to calculate penalty.
        -----------------------------------------
        @param self: The object pointer
        """
        today_date = fields.Date.context_today(self)
        for tenancy in self:
            if not tenancy.paid:
                ten_date = tenancy.start_date
                if tenancy.tenancy_id.penalty_day != 0:
                    ten_date = ten_date + \
                        relativedelta(
                            days=int(tenancy.tenancy_id.penalty_day))
                if ten_date < today_date:
                    if (today_date - ten_date).days:
                        line_amount_day = (
                            tenancy.tenancy_id.rent
                            * tenancy.tenancy_id.penalty) / 100
                        tenancy.write({'penalty_amount': line_amount_day})
        return True

    def get_invoice_lines(self):
        """Apply penalty without overwriting multi-property per-unit rent lines."""
        inv_lines = super().get_invoice_lines()
        for schedule in self:
            schedule.calculate_penalty()
            tenancy = schedule.tenancy_id
            if tenancy.penalty < 0:
                raise ValidationError(_('The Penalty% must be strictly positive.'))
            if tenancy.penalty_day < 0:
                raise ValidationError(_(
                    'The Penalty Count After Days must be strictly positive.'
                ))

            # Multi-property: keep each unit's Ground Rent; add penalty as its own line.
            if tenancy.multi_prop:
                if schedule.penalty_amount:
                    leased = tenancy._get_tenancy_property()
                    inv_lines.append((0, 0, {
                        'name': _('Tenancy(Penalty) Cost'),
                        'price_unit': schedule.penalty_amount or 0.0,
                        'quantity': 1,
                        'account_id': (
                            leased.income_acc_id.id
                            if leased and leased.income_acc_id else False
                        ),
                        'tenancy_id': tenancy.id or False,
                    }))
                continue

            if not inv_lines or not isinstance(inv_lines[0][2], dict):
                continue
            amt = schedule.amount + schedule.penalty_amount
            inv_lines[0][2]['price_unit'] = amt or 0.0
        return inv_lines
