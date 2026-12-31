# -*- coding: utf-8 -*-


def post_init_hook(env):
    """Copy legacy contact name into name_ar when upgrading bilingual tenant fields."""
    tenants = env['tenant.partner'].with_context(active_test=False).search([])
    for tenant in tenants:
        if (tenant.name_ar or '').strip():
            continue
        legacy = (tenant.name or '').strip()
        if legacy:
            tenant.write({'name_ar': legacy})