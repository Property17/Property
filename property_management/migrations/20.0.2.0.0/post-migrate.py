# -*- coding: utf-8 -*-
"""Move tenancy contracts from account.analytic.account -> property.tenancy.

Unit analytic accounts (linked from account.asset.analytic_account_id) stay on
account.analytic.account under account.analytic.plan.
"""
import logging
import re

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

# Tables/columns that historically pointed at analytic account ids used as tenancy.
FK_TARGETS = [
    ('account_move', 'tenancy_id'),
    ('account_move', 'new_tenancy_id'),
    ('account_move_line', 'tenancy_id'),
    ('account_payment', 'tenancy_id'),
    ('tenancy_rent_schedule', 'tenancy_id'),
    ('tenant_partner', None),  # no direct; tenancy uses tenant_id inverse
]

# Extra FK column names discovered dynamically if they reference account_analytic_account
# and look like tenancy links.
TENANCY_FK_NAME_RE = re.compile(r'(^|_)(tenancy|new_tenancy)(_id)?$')


def _table_exists(cr, table):
    cr.execute(
        """
        SELECT 1 FROM information_schema.tables
         WHERE table_name = %s AND table_schema = current_schema()
        """,
        (table,),
    )
    return bool(cr.fetchone())


def _column_exists(cr, table, column):
    cr.execute(
        """
        SELECT 1 FROM information_schema.columns
         WHERE table_name = %s AND column_name = %s AND table_schema = current_schema()
        """,
        (table, column),
    )
    return bool(cr.fetchone())


def _discover_tenancy_fk_columns(cr):
    """Find integer columns named like tenancy_id that still hold old AA ids."""
    found = list(FK_TARGETS)
    cr.execute(
        """
        SELECT table_name, column_name
          FROM information_schema.columns
         WHERE table_schema = current_schema()
           AND column_name IN (
                'tenancy_id', 'new_tenancy_id', 'tenancy'
           )
           AND table_name <> 'property_tenancy'
        """
    )
    known = {(t, c) for t, c in found if c}
    for table, column in cr.fetchall():
        if (table, column) not in known:
            found.append((table, column))
            known.add((table, column))
    return [(t, c) for t, c in found if c]


def migrate(cr, version):
    if not version:
        return
    if not _table_exists(cr, 'account_analytic_account'):
        return

    env = api.Environment(cr, SUPERUSER_ID, {})
    if 'property.tenancy' not in env:
        _logger.warning('property.tenancy missing after upgrade; skip tenancy migration')
        return

    # Ensure destination table exists (created by ORM registry update before post-migrate).
    if not _table_exists(cr, 'property_tenancy'):
        _logger.warning('property_tenancy table missing; skip tenancy migration')
        return

    # Identify tenancy rows still stored on analytic accounts.
    has_resident = _column_exists(cr, 'account_analytic_account', 'resident_type')
    has_tenant = _column_exists(cr, 'account_analytic_account', 'tenant_id')
    if not has_resident and not has_tenant:
        _logger.info('No tenancy columns left on account_analytic_account; skip copy')
        return

    where = []
    if has_resident:
        where.append("COALESCE(resident_type, '') <> ''")
    if has_tenant:
        where.append('tenant_id IS NOT NULL')
    where_sql = ' OR '.join(where)

    # Columns to copy when present on both sides.
    candidate_cols = [
        'name', 'active', 'company_id', 'code', 'resident_type', 'is_property',
        'date_start', 'date', 'duration', 'ten_date', 'tenant_id', 'contact_id',
        'partner_id', 'property_id', 'property_manager_id', 'manager_id',
        'rent', 'deposit', 'total_rent', 'amount_return', 'state',
        'rent_type_id', 'deposit_scheme_type', 'deposit_received', 'deposit_return',
        'multi_prop', 'multi_properitis', 'description', 'duration_cover',
        'contract_attachment', 'doc_name', 'amount_fee_paid', 'main_cost',
        'penalty_a', 'recurring', 'tenancy_cancelled', 'rent_entry_chck',
        'schedule_start_from', 'chosen_date', 'plan_id',
        'acc_pay_dep_rec_id', 'acc_inv_dep_rec_id', 'acc_pay_dep_ret_id',
        'invoice_id', 'create_uid', 'create_date', 'write_uid', 'write_date',
    ]
    aa_cols = []
    for col in candidate_cols:
        if _column_exists(cr, 'account_analytic_account', col) and _column_exists(cr, 'property_tenancy', col):
            aa_cols.append(col)
    if 'name' not in aa_cols:
        _logger.error('Cannot migrate tenancies: name column missing')
        return
    if 'company_id' not in aa_cols:
        # force company from env later
        pass

    cols_sql = ', '.join(aa_cols)
    cr.execute(
        f"SELECT id, {cols_sql} FROM account_analytic_account WHERE {where_sql}"
    )
    rows = cr.dictfetchall()
    if not rows:
        _logger.info('No analytic tenancy rows to migrate')
        return

    mapping = {}  # old AA id -> new property.tenancy id
    Tenancy = env['property.tenancy'].sudo()

    for row in rows:
        old_id = row.pop('id')
        vals = {k: v for k, v in row.items() if v is not None or k in ('active',)}
        if not vals.get('company_id'):
            vals['company_id'] = env.company.id
        if not vals.get('name'):
            vals['name'] = f'Tenancy {old_id}'
        # Avoid unique/code collisions lightly
        new_rec = Tenancy.create(vals)
        mapping[old_id] = new_rec.id

    _logger.info('Migrated %s tenancies from account.analytic.account to property.tenancy', len(mapping))

    # Remap FKs
    for table, column in _discover_tenancy_fk_columns(cr):
        if not _table_exists(cr, table) or not _column_exists(cr, table, column):
            continue
        updated = 0
        for old_id, new_id in mapping.items():
            cr.execute(
                f'UPDATE "{table}" SET "{column}" = %s WHERE "{column}" = %s',
                (new_id, old_id),
            )
            updated += cr.rowcount
        if updated:
            _logger.info('Remapped %s rows on %s.%s', updated, table, column)

    # Do not delete old AA rows automatically if still referenced as unit analytic accounts.
    if _column_exists(cr, 'account_asset', 'analytic_account_id'):
        cr.execute(
            """
            SELECT analytic_account_id FROM account_asset
             WHERE analytic_account_id IS NOT NULL
            """
        )
        unit_aa_ids = {r[0] for r in cr.fetchall()}
    else:
        unit_aa_ids = set()

    deletable = [old for old in mapping if old not in unit_aa_ids]
    if deletable:
        cr.execute(
            'DELETE FROM account_analytic_account WHERE id = ANY(%s)',
            (deletable,),
        )
        _logger.info('Removed %s migrated tenancy rows from account_analytic_account', cr.rowcount)
