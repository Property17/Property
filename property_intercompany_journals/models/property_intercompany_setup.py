# -*- coding: utf-8 -*-
from odoo import api, fields, models


class PropertyIntercompanySetup(models.Model):
    _name = 'property.intercompany.setup'
    _description = 'Property Intercompany Accounting Setup'
    _rec_name = 'company_id'

    company_id = fields.Many2one(
        'res.company',
        string='Source Company',
        required=True,
        ondelete='cascade',
        default=lambda self: self.env.company,
    )
    ambiguity_policy = fields.Selection(
        [
            ('strict', 'Strict (no entry if scheme unclear)'),
            ('priority', 'Use highest-priority match'),
        ],
        default='strict',
        required=True,
    )
    auto_post_mirror = fields.Boolean(
        string='Post mirror entries immediately',
        default=True,
        help='When disabled, mirror journal entries stay in draft.',
    )
    on_reset_to_draft = fields.Selection(
        [
            ('draft_mirror', 'Set mirror entries to draft'),
            ('reverse', 'Reverse posted mirror entries'),
        ],
        default='draft_mirror',
        required=True,
    )
    source_misc_journal_id = fields.Many2one(
        'account.journal',
        string='Source misc journal (payments)',
        domain="[('company_id', '=', company_id), ('type', '=', 'general')]",
        help='Miscellaneous journal for unified payment entries in the source company.',
    )
    scheme_ids = fields.One2many(
        'property.intercompany.scheme',
        'setup_id',
        string='Counterparty Schemes',
    )

    _sql_constraints = [
        ('company_uniq', 'unique(company_id)', 'Only one intercompany setup per source company.'),
    ]

    @api.model
    def _get_for_company(self, company):
        return self.search([('company_id', '=', company.id)], limit=1)