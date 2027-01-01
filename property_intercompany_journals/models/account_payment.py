# -*- coding: utf-8 -*-
from odoo import fields, models, _
from odoo.exceptions import UserError


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    intercompany_link_ids = fields.One2many(
        'property.intercompany.link',
        'source_payment_id',
        string='Intercompany links',
    )
    intercompany_unified_count = fields.Integer(
        compute='_compute_intercompany_unified_count',
    )

    def _compute_intercompany_unified_count(self):
        Link = self.env['property.intercompany.link']
        for payment in self:
            payment.intercompany_unified_count = Link.search_count([
                ('source_payment_id', '=', payment.id),
                ('link_type', '=', 'payment_unified'),
            ])

    def action_view_intercompany_unified(self):
        self.ensure_one()
        links = self.env['property.intercompany.link'].search([
            ('source_payment_id', '=', self.id),
            ('link_type', '=', 'payment_unified'),
        ])
        moves = links.mirror_move_id
        action = {
            'name': _('Payment unified journal entries'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', moves.ids)],
        }
        if len(moves) == 1:
            action['view_mode'] = 'form'
            action['res_id'] = moves.id
        return action

    def write(self, vals):
        res = super().write(vals)
        if not self.env.context.get('skip_property_intercompany'):
            if vals.keys() & {'state', 'move_id'} or any(p.move_id for p in self):
                self._property_intercompany_try_payment_unified()
        return res

    def action_post(self):
        res = super().action_post()
        self._property_intercompany_try_payment_unified()
        return res

    def _property_intercompany_try_payment_unified(self):
        if self.env.context.get('skip_property_intercompany'):
            return
        Setup = self.env['property.intercompany.setup']
        Scheme = self.env['property.intercompany.scheme']
        for payment in self:
            if payment.payment_type != 'inbound' or payment.partner_type != 'customer':
                continue
            if payment.state not in ('paid', 'reconciled', 'in_process'):
                continue
            move = payment.move_id
            if move and move.state != 'posted':
                continue

            setup = Setup._get_for_company(payment.company_id)
            if not setup:
                continue

            scheme = Scheme._resolve_for_payment(payment, setup)
            if not scheme:
                continue

            scheme._create_payment_unified_entry(payment, setup)

    def action_draft(self):
        res = super().action_draft()
        self._property_intercompany_on_payment_draft()
        return res

    def action_cancel(self):
        payments = self
        self._property_intercompany_on_payment_draft()
        res = super().action_cancel()
        payments._property_intercompany_on_payment_cancel()
        return res

    def _property_intercompany_on_payment_cancel(self):
        if self.env.context.get('skip_property_intercompany'):
            return
        Link = self.env['property.intercompany.link']
        for payment in self:
            if payment.state not in ('cancel', 'canceled'):
                continue
            links = Link.search([
                ('source_model', '=', 'account.payment'),
                ('source_id', '=', payment.id),
                ('link_type', '=', 'payment_unified'),
            ])
            links._cancel_mirror_moves()

    def _property_intercompany_on_payment_draft(self):
        if self.env.context.get('skip_property_intercompany'):
            return
        for payment in self:
            setup = self.env['property.intercompany.setup']._get_for_company(payment.company_id)
            if not setup:
                continue
            links = self.env['property.intercompany.link'].search([
                ('source_model', '=', 'account.payment'),
                ('source_id', '=', payment.id),
                ('link_type', '=', 'payment_unified'),
            ])
            for link in links:
                mirror = link.mirror_move_id
                if not mirror:
                    continue
                if setup.on_reset_to_draft == 'reverse' and mirror.state == 'posted':
                    rev = mirror._reverse_moves(default_values_list=[{
                        'date': payment.date,
                        'ref': _('Reversal of %s (payment reset)', mirror.ref or mirror.name),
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
                            _('Cannot reset payment while unified entry %s is posted.')
                            % mirror.name
                        )
                else:
                    mirror.sudo().with_context(
                        skip_property_intercompany=True,
                    ).button_draft()