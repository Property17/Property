# -*- coding: utf-8 -*-
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute(
        """
        SELECT data_type
          FROM information_schema.columns
         WHERE table_schema = 'public'
           AND table_name = 'account_asset'
           AND column_name = 'floor'
        """
    )
    row = cr.fetchone()
    if not row:
        return
    if row[0] in ('character varying', 'text'):
        return
    cr.execute(
        """
        ALTER TABLE account_asset
        ALTER COLUMN floor TYPE varchar
        USING CASE
            WHEN floor IS NULL THEN NULL
            WHEN floor::text = '0' THEN NULL
            ELSE floor::text
        END
        """
    )
    _logger.info(
        'property_management: account_asset.floor migrated to varchar',
    )