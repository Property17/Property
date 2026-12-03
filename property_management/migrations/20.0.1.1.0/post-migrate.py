# -*- coding: utf-8 -*-
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        UPDATE account_asset
           SET is_unit = TRUE
         WHERE parent_property_id IS NOT NULL
           AND COALESCE(is_unit, FALSE) IS DISTINCT FROM TRUE
    """)
    _logger.info('property_management: migrated is_unit for %s records', cr.rowcount)
