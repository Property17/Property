# -*- coding: utf-8 -*-
"""Replace legacy hard-coded Lusail URL with this database's web.base.url."""


def migrate(cr, version):
    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    icp = env['ir.config_parameter'].sudo()
    key = 'property_payment_link.portal_base_url'
    current = (icp.get_param(key) or '').strip()
    if not current or 'lusailpearlgroub.com' not in current.lower():
        return
    base = (icp.get_param('web.base.url') or '').strip().rstrip('/')
    icp.set_param(key, base)