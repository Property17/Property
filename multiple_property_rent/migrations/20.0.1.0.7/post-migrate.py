# -*- coding: utf-8 -*-
from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Backfill searchpanel_asset_ids so existing multi-property tenancies include their units."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    tenancies = env['property.tenancy'].search([])
    if tenancies:
        tenancies._compute_searchpanel_asset_ids()
        env.flush_all()
