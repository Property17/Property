# -*- coding: utf-8 -*-
from odoo import fields, models, _
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'

    intercompany_generated = fields.Boolean(
        string='Intercompany generated entry',
        copy=False,
        default=False,
        help='Created by property intercompany rules; skips re-triggering.',
    )
    intercompany_link_ids = fields.One2many(
        'property.intercompany.link',
        'source_move_id',
        string='Intercompany links',
    )
    intercompany_mirror_count = fields.Integer(compute='_compute_intercompany_mirror_count')

    def _compute_intercompany_mirror_count(self):
        Link = self.env['property.intercompany.link']
        for move in self:
            move.intercompany_mirror_count = Link.search_count([
                ('source_model', '=', 'account.move'),
                ('source_id', '=', move.id),
            ])

    def action_view_intercompany_mirrors(self):
        self.ensure_one()
        links = self.env['property.intercompany.link'].search([
            ('source_model', '=', 'account.move'),
            ('source_id', '=', self.id),
        ])
        moves = links.mirror_move_id
        action = {
            'name': _('Intercompany journal entries'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', moves.ids)],
        }
        if len(moves) == 1:
            action['view_mode'] = 'form'
            action['res_id'] = moves.id
        return action

    def _post(self, soft=True):
        posted = super()._post(soft=soft)
        if self.env.context.get('skip_property_intercompany'):
            return posted
        posted._property_intercompany_on_invoice_posted()
        payments = posted.filtered('origin_payment_id').mapped('origin_payment_id')
        payments._property_intercompany_try_payment_unified()
        return posted

    def _property_intercompany_on_invoice_posted(self):
        Setup = self.env['property.intercompany.setup']
        Scheme = self.env['property.intercompany.scheme']
        for move in self:
            if move.intercompany_generated:
                continue
            if move.move_type not in ('out_invoice', 'out_refund'):
                continue
            if move.state != 'posted':
                continue
            if Scheme._move_excluded_from_intercompany_mirror(move):
                continue

            setup = Setup._get_for_company(move.company_id)
            if not setup:
                continue

            links, warnings = Scheme.create_invoice_mirrors_for_move(move, setup)
            for msg in warnings:
                move.message_post(body=_('Intercompany: %s') % msg, message_type='notification')
            if not links and not warnings:
                move.message_post(
                    body=_(
                        'Intercompany: no mirror entry created '
                        '(check property managers, companies, and counterparty schemes).'
                    ),
                    message_type='notification',
                )

    def button_draft(self):
        res = super().button_draft()
        self._property_intercompany_on_source_draft()
        return res

    def button_cancel(self):
        invoices = self.filtered(
            lambda m: m.move_type in ('out_invoice', 'out_refund') and not m.intercompany_generated
        )
        res = super().button_cancel()
        invoices._property_intercompany_on_source_cancel()
        return res

    def _property_intercompany_on_source_cancel(self):
        if self.env.context.get('skip_property_intercompany'):
            return
        Link = self.env['property.intercompany.link']
        for move in self:
            if move.state != 'cancel':
                continue
            if move.move_type not in ('out_invoice', 'out_refund'):
                continue
            links = Link.search([
                ('source_model', '=', 'account.move'),
                ('source_id', '=', move.id),
            ])
            links._cancel_mirror_moves()

    def _property_intercompany_on_source_draft(self):
        if self.env.context.get('skip_property_intercompany'):
            return
        for move in self:
            if move.move_type not in ('out_invoice', 'out_refund'):
                continue
            setup = self.env['property.intercompany.setup']._get_for_company(move.company_id)
            if not setup:
                continue
            links = self.env['property.intercompany.link'].search([
                ('source_model', '=', 'account.move'),
                ('source_id', '=', move.id),
            ])
            for link in links:
                mirror = link.mirror_move_id
                if not mirror:
                    continue
                if setup.on_reset_to_draft == 'reverse' and mirror.state == 'posted':
                    rev = mirror._reverse_moves(default_values_list=[{
                        'date': move.date,
                        'ref': _('Reversal of %s (source reset to draft)', mirror.ref or mirror.name),
                        'intercompany_generated': True,
                    }])
                    rev.action_post()
                elif mirror.state == 'posted':
                    if setup.on_reset_to_draft == 'draft_mirror':
                        mirror.sudo().with_context(
                            skip_property_intercompany=True,
                        ).button_draft()
                    else:
                        raise UserError(
                            _('Cannot reset invoice to draft while mirror entry %s is posted.')
                            % mirror.name
                        )
                else:
                    mirror.sudo().with_context(
                        skip_property_intercompany=True,
                    ).button_draft()
        return