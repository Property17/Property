# -*- coding: utf-8 -*-
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)

# Same domain as security/rules_property_management.xml (analytic.analytic_comp_rule override).
ANALYTIC_COMP_RULE_DOMAIN = (
    "['|', '|', ('company_id', '=', False), "
    "('company_id', 'in', user.company_ids.ids), "
    "('company_id', 'parent_of', company_ids)]"
)


def fix_analytic_multi_company_rule(env):
    """Force analytic multi-company rule to be group-based (not global) and use a sane domain.

    The stock rule is noupdate=1 and global; XML overrides from other modules are often not
    written to the database, so record-rule evaluation stays AND(global, OR(groups)) and
    admin bypass rules never win. This hook/migration applies the override in SQL/API reliably.
    """
    try:
        rule = env.ref('analytic.analytic_comp_rule')
    except ValueError:
        _logger.warning('property_management: analytic.analytic_comp_rule xmlid missing, skip patch')
        return
    group_multi = env.ref('base.group_multi_company', raise_if_not_found=False)
    if not group_multi:
        return
    rule_sudo = rule.sudo()
    vals = {}
    # Odoo 20: record rules / access models differ; write only fields that exist.
    if 'groups' in rule_sudo._fields:
        vals['groups'] = [(6, 0, group_multi.ids)]
    if 'group_id' in rule_sudo._fields and not rule_sudo.group_id:
        vals['group_id'] = group_multi.id
    if 'domain_force' in rule_sudo._fields:
        vals['domain_force'] = ANALYTIC_COMP_RULE_DOMAIN
    elif 'domain' in rule_sudo._fields:
        vals['domain'] = ANALYTIC_COMP_RULE_DOMAIN
    if vals:
        rule_sudo.write(vals)
    # Odoo 20: registry.clear_cache() was removed → transaction.invalidate_ormcache()
    env.invalidate_all()
    env.transaction.invalidate_ormcache()
    _logger.info(
        'property_management: patched %s %s (Analytic multi company): %s',
        rule_sudo._name,
        rule_sudo.id,
        list(vals),
    )


def backfill_is_unit(env):
    """Mark existing child properties as units from parent_property_id."""
    env.cr.execute("""
        UPDATE account_asset
           SET is_unit = TRUE
         WHERE parent_property_id IS NOT NULL
           AND COALESCE(is_unit, FALSE) IS DISTINCT FROM TRUE
    """)
    _logger.info(
        'property_management: backfilled is_unit on %s property records',
        env.cr.rowcount,
    )


def post_init_hook(env):
    fix_analytic_multi_company_rule(env)
    backfill_is_unit(env)
