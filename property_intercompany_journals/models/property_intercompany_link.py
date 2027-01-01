# -*- coding: utf-8 -*-
from odoo import api, fields, models


class PropertyIntercompanyLink(models.Model):
    _name = 'property.intercompany.link'
    _description = 'Intercompany Source / Mirror Link'
    _order = 'id desc'

    setup_id = fields.Many2one('property.intercompany.setup', ondelete='cascade', index=True)
    scheme_id = fields.Many2one('property.intercompany.scheme', ondelete='set null')
    link_type = fields.Selection(
        [
            ('invoice_auto', 'Invoice automatic entry'),
            ('payment_unified', 'Payment unified entry (source)'),
        ],
        required=True,
        default='invoice_auto',
    )
    source_model = fields.Char(required=True, index=True)
    source_id = fields.Integer(required=True, index=True)
    source_move_id = fields.Many2one(
        'account.move',
        string='Source invoice',
        ondelete='cascade',
        index=True,
    )
    source_payment_id = fields.Many2one(
        'account.payment',
        string='Source payment',
        ondelete='cascade',
        index=True,
    )
    mirror_move_id = fields.Many2one(
        'account.move',
        string='Mirror journal entry',
        ondelete='restrict',
        check_company=False,
    )
    company_id = fields.Many2one('res.company', string='Mirror company')
    state = fields.Selection(related='mirror_move_id.state', store=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('source_model') == 'account.move' and vals.get('source_id'):
                vals['source_move_id'] = vals['source_id']
            if vals.get('source_model') == 'account.payment' and vals.get('source_id'):
                vals['source_payment_id'] = vals['source_id']
        return super().create(vals_list)

    def _cancel_mirror_moves(self):
        """Cancel mirror journal entries (after source invoice/payment is cancelled)."""
        for link in self:
            mirror = link.mirror_move_id
            if not mirror or mirror.state == 'cancel':
                continue
            mirror = mirror.sudo().with_context(skip_property_intercompany=True)
            if mirror.state == 'posted':
                mirror.button_draft()
            if mirror.state == 'draft':
                mirror.button_cancel()