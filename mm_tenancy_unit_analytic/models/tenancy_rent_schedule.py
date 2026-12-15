# -*- coding: utf-8 -*-
from odoo import models


class TenancyRentSchedule(models.Model):
    _inherit = 'tenancy.rent.schedule'

    def get_invoice_lines(self):
        """Ensure Unit analytic account is set on rent invoice lines (single-property only)."""
        invoice_lines = super().get_invoice_lines()
        for rec in self:
            if rec.tenancy_id.multi_prop:
                continue
            distribution = rec.tenancy_id._get_unit_analytic_distribution()
            if not distribution:
                continue
            for command in invoice_lines:
                if command and command[0] == 0 and isinstance(command[2], dict):
                    command[2].setdefault('analytic_distribution', distribution)
        return invoice_lines

    def create_invoice(self):
        """Point invoice property_id at the leased Unit when set."""
        action = super().create_invoice()
        for rec in self:
            leased = rec.tenancy_id._get_tenancy_property()
            if rec.invoice_id and leased and not rec.tenancy_id.multi_prop:
                rec.invoice_id.property_id = leased.id
                for line in rec.invoice_id.invoice_line_ids:
                    distribution = rec.tenancy_id._get_unit_analytic_distribution()
                    if distribution and not line.analytic_distribution:
                        line.analytic_distribution = distribution
        return action
