# -*- coding: utf-8 -*-
from odoo import _, models
from odoo.exceptions import ValidationError


class AccountAnalyticAccount(models.Model):
    _inherit = 'property.tenancy'

    def _get_property_insurance_account(self):
        """Insurance Account from leased Unit, else parent Property."""
        self.ensure_one()
        leased = self._get_tenancy_property()
        if leased and leased.insurance_account_id:
            return leased.insurance_account_id
        if leased and leased.parent_property_id and leased.parent_property_id.insurance_account_id:
            return leased.parent_property_id.insurance_account_id
        return self.env['account.account']

    def _get_tenant_insurance_account(self):
        """Insurance Account from tenant partner (self, then commercial parent)."""
        self.ensure_one()
        if self.tenant_id and self.tenant_id.tenancy_insurance_id:
            return self.tenant_id.tenancy_insurance_id
        partner = self.tenant_id.parent_id if self.tenant_id else False
        if partner and partner.tenancy_insurance_id:
            return partner.tenancy_insurance_id
        return self.env['account.account']

    def _get_deposit_receive_income_account(self):
        """Deposit insurance: Property/Unit first, then Tenant."""
        self.ensure_one()
        insurance_account = self._get_property_insurance_account() or self._get_tenant_insurance_account()
        if not insurance_account:
            raise ValidationError(
                _('Please configure the Insurance Account on the Property/Unit '
                  'or on the tenant (%s).')
                % (self.tenant_id.name or '')
            )
        return insurance_account
