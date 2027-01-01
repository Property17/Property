# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_is_zero


class PropertyIntercompanyScheme(models.Model):
    _name = 'property.intercompany.scheme'
    _description = 'Intercompany Counterparty Scheme'
    _order = 'id'

    setup_id = fields.Many2one(
        'property.intercompany.setup',
        required=True,
        ondelete='cascade',
    )
    company_id = fields.Many2one(
        related='setup_id.company_id',
        store=True,
        index=True,
    )
    name = fields.Char(required=True)
    code = fields.Char()

    target_company_id = fields.Many2one(
        'res.company',
        string='Target Company',
        required=True,
        help='Company where the automatic journal entry is created.',
    )
    target_journal_id = fields.Many2one(
        'account.journal',
        string='Target Misc Journal',
        required=True,
        domain="[('company_id', '=', target_company_id), ('type', '=', 'general')]",
    )

    invoice_auto_entry = fields.Boolean(
        string='Journal on customer invoice',
        default=True,
    )
    amount_basis = fields.Selection(
        [
            ('total', 'Invoice total'),
            ('untaxed', 'Untaxed amount'),
        ],
        default='total',
        required=True,
    )
    tgt_collection_account_id = fields.Many2one(
        'account.account',
        string='Rents under collection (target)',
        domain="[('company_ids', 'in', target_company_id)]",
        check_company=False,
    )
    tgt_revenue_account_id = fields.Many2one(
        'account.account',
        string='Revenue (target)',
        domain="[('company_ids', 'in', target_company_id)]",
        check_company=False,
    )

    payment_auto_entry = fields.Boolean(
        string='Unified entry on customer payment',
        default=False,
        help='When a customer payment posts, create a misc entry in the source company '
             '(Dr collection / Cr related party).',
    )
    source_journal_id = fields.Many2one(
        'account.journal',
        string='Source misc journal',
        domain="[('company_id', '=', company_id), ('type', '=', 'general')]",
        help='Overrides the setup default journal for payment unified entries.',
    )
    src_collection_account_id = fields.Many2one(
        'account.account',
        string='Rents under collection (source)',
        domain="[('company_ids', 'in', company_id)]",
        check_company=False,
    )
    src_related_party_account_id = fields.Many2one(
        'account.account',
        string='Related party (source)',
        domain="[('company_ids', 'in', company_id)]",
        check_company=False,
    )

    tenancy_scheme_ids = fields.One2many(
        'property.tenancy',
        'intercompany_scheme_id',
        string='Tenancies',
        readonly=True,
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if 'setup_id' in fields_list and not res.get('setup_id'):
            setup_id = self.env.context.get('default_setup_id')
            if setup_id:
                res['setup_id'] = setup_id
            else:
                setup = self.env['property.intercompany.setup']._get_for_company(
                    self.env.company,
                )
                if setup:
                    res['setup_id'] = setup.id
        return res

    @api.model_create_multi
    def create(self, vals_list):
        Setup = self.env['property.intercompany.setup']
        for vals in vals_list:
            if vals.get('setup_id'):
                continue
            company = self.env.company
            if vals.get('company_id'):
                company = self.env['res.company'].browse(vals['company_id'])
            setup = Setup._get_for_company(company)
            if not setup:
                setup = Setup.create({'company_id': company.id})
            vals['setup_id'] = setup.id
        return super().create(vals_list)

    @api.constrains('invoice_auto_entry', 'tgt_collection_account_id', 'tgt_revenue_account_id')
    def _check_invoice_accounts(self):
        for rec in self:
            if rec.invoice_auto_entry and (
                not rec.tgt_collection_account_id or not rec.tgt_revenue_account_id
            ):
                raise ValidationError(
                    _('Target collection and revenue accounts are required when '
                      'invoice journal entries are enabled.')
                )

    @api.constrains(
        'payment_auto_entry',
        'src_collection_account_id',
        'src_related_party_account_id',
        'source_journal_id',
    )
    def _check_payment_accounts(self):
        for rec in self:
            if rec.payment_auto_entry and (
                not rec.src_collection_account_id or not rec.src_related_party_account_id
            ):
                raise ValidationError(
                    _('Source collection and related party accounts are required when '
                      'payment unified entries are enabled.')
                )
            if rec.source_journal_id and rec.source_journal_id.company_id != rec.company_id:
                raise ValidationError(_('Source journal must belong to the source company.'))

    @api.constrains(
        'target_company_id', 'target_journal_id',
        'tgt_collection_account_id', 'tgt_revenue_account_id',
        'src_collection_account_id', 'src_related_party_account_id',
    )
    def _check_accounts_companies(self):
        for rec in self:
            if rec.target_journal_id.company_id != rec.target_company_id:
                raise ValidationError(_('Target journal must belong to the target company.'))
            for acc, label, co in [
                (rec.tgt_collection_account_id, _('Target collection account'), rec.target_company_id),
                (rec.tgt_revenue_account_id, _('Target revenue account'), rec.target_company_id),
                (rec.src_collection_account_id, _('Source collection account'), rec.company_id),
                (rec.src_related_party_account_id, _('Source related party account'), rec.company_id),
            ]:
                if acc and co not in acc.company_ids:
                    raise ValidationError(
                        _('%s must belong to company %s.') % (label, co.name)
                    )

    def _invoice_amount(self, move):
        self.ensure_one()
        sign = -1 if move.move_type == 'out_refund' else 1
        if self.amount_basis == 'untaxed':
            amount = move.amount_untaxed
        else:
            amount = move.amount_total
        return sign * amount

    def _repost_linked_mirror(self, link, setup, source_record):
        """When source is posted again, post existing draft mirror (after reset-to-draft)."""
        self.ensure_one()
        mirror = link.mirror_move_id
        if not mirror or mirror.state != 'draft':
            return link
        if not setup.auto_post_mirror:
            return link
        mirror.sudo().with_context(skip_property_intercompany=True).action_post()
        source_record.message_post(
            body=_(
                'Intercompany journal <a href="#" data-oe-model="account.move" data-oe-id="%d">%s</a> '
                'posted again with source (%s).'
            ) % (mirror.id, mirror.name, self.name),
            message_type='notification',
        )
        return link

    def _create_invoice_mirror_entry(self, move, setup, amount=None):
        self.ensure_one()
        Link = self.env['property.intercompany.link'].sudo()
        existing = Link.search([
            ('source_model', '=', 'account.move'),
            ('source_id', '=', move.id),
            ('scheme_id', '=', self.id),
            ('link_type', '=', 'invoice_auto'),
        ], limit=1)
        if existing:
            return self._repost_linked_mirror(existing, setup, move)

        if amount is None:
            amount = self._invoice_amount(move)
        currency = move.currency_id
        if float_is_zero(amount, precision_rounding=currency.rounding):
            return Link.browse()

        if not self.tgt_collection_account_id or not self.tgt_revenue_account_id:
            raise UserError(
                _('Scheme "%s" is missing target revenue/collection accounts.') % self.name
            )

        ref = '%s — %s' % (move.name or move.ref or move.id, self.name)
        narration = 'Intercompany mirror for %s (%s)' % (move.name, move.partner_id.display_name)

        line_vals = [
            (0, 0, {
                'name': narration,
                'account_id': self.tgt_collection_account_id.id,
                'debit': amount if amount > 0 else 0.0,
                'credit': -amount if amount < 0 else 0.0,
                'partner_id': move.partner_id.id,
            }),
            (0, 0, {
                'name': narration,
                'account_id': self.tgt_revenue_account_id.id,
                'debit': -amount if amount < 0 else 0.0,
                'credit': amount if amount > 0 else 0.0,
            }),
        ]

        target_co = self.target_company_id
        journal = self.target_journal_id.with_company(target_co)
        move_vals = {
            'move_type': 'entry',
            'journal_id': journal.id,
            'date': move.date,
            'ref': ref,
            'line_ids': line_vals,
            'intercompany_generated': True,
        }

        mirror = self.env['account.move'].sudo().with_company(target_co).create(move_vals)
        if setup.auto_post_mirror:
            mirror.action_post()

        link = Link.create({
            'setup_id': setup.id,
            'scheme_id': self.id,
            'source_model': 'account.move',
            'source_id': move.id,
            'source_move_id': move.id,
            'mirror_move_id': mirror.id,
            'link_type': 'invoice_auto',
            'company_id': target_co.id,
        })
        move.message_post(
            body='Intercompany journal <a href="#" data-oe-model="account.move" data-oe-id="%d">%s</a> created in %s (%s).'
            % (mirror.id, mirror.name, target_co.name, self.name)
        )
        return link

    @api.model
    def _company_from_property(self, asset):
        if not asset:
            return self.env['res.company']
        manager = asset.property_manager
        if not manager or not manager.company_id:
            return self.env['res.company']
        return manager.company_id

    @api.model
    def _move_excluded_from_intercompany_mirror(self, move):
        """Deposit / insurance receive invoices must not mirror intercompany entries."""
        return bool(getattr(move, 'is_deposit_receive', False))

    @api.model
    def _insurance_accounts_for_property(self, asset):
        accounts = self.env['account.account']
        if not asset:
            return accounts
        accounts |= asset.insurance_account_id | asset.receivable_insurance_id
        parent = asset.parent_property_id
        if parent:
            accounts |= parent.insurance_account_id | parent.receivable_insurance_id
        return accounts

    @api.model
    def _invoice_line_excluded_from_intercompany_mirror(self, line):
        move = line.move_id
        if self._move_excluded_from_intercompany_mirror(move):
            return True
        if line.display_type != 'product':
            return True
        accounts = self._insurance_accounts_for_property(line.property_id)
        if accounts and line.account_id in accounts:
            return True
        return False

    @api.model
    def _invoice_product_lines_with_property(self, move):
        return move.invoice_line_ids.filtered(
            lambda line: (
                line.display_type == 'product'
                and line.property_id
                and not self._invoice_line_excluded_from_intercompany_mirror(line)
            )
        )

    @api.model
    def _single_property_assets_for_move(self, move):
        assets = self.env['account.asset']
        if move.property_id:
            assets |= move.property_id
        tenancy = move.tenancy_id or getattr(move, 'new_tenancy_id', False)
        if tenancy and not tenancy.multi_prop and tenancy.property_id:
            assets |= tenancy.property_id
        return assets

    @api.model
    def _line_amount_for_scheme(self, line, scheme):
        if scheme.amount_basis == 'untaxed':
            return line.price_subtotal
        return line.price_total

    @api.model
    def _scheme_for_target_company(self, setup, target_company):
        schemes = setup.scheme_ids.filtered(
            lambda s: s.invoice_auto_entry and s.target_company_id == target_company
        )
        if len(schemes) == 1:
            return schemes
        return self.browse()

    @api.model
    def create_invoice_mirrors_for_move(self, move, setup):
        """Mirror journals in target companies derived from property managers."""
        self = self.sudo()
        Link = self.env['property.intercompany.link']
        sign = -1 if move.move_type == 'out_refund' else 1
        warnings = []
        links = Link.browse()

        if self._move_excluded_from_intercompany_mirror(move):
            return links, warnings

        lines = self._invoice_product_lines_with_property(move)
        if lines:
            line_by_company = {}
            for line in lines:
                target_co = self._company_from_property(line.property_id)
                if not target_co:
                    prop = line.property_id
                    if not prop.property_manager:
                        warnings.append(
                            _('Property "%s" has no property manager.')
                            % prop.display_name
                        )
                    else:
                        warnings.append(
                            _('Property manager "%s" has no company.')
                            % prop.property_manager.display_name
                        )
                    continue
                line_by_company.setdefault(target_co.id, self.env['account.move.line'])
                line_by_company[target_co.id] |= line

            for co_id, co_lines in line_by_company.items():
                target_co = self.env['res.company'].browse(co_id)
                scheme = self._scheme_for_target_company(setup, target_co)
                if not scheme:
                    warnings.append(
                        _('No counterparty scheme for company "%s".')
                        % target_co.name
                    )
                    continue
                amount = sign * sum(
                    self._line_amount_for_scheme(line, scheme) for line in co_lines
                )
                links |= scheme._create_invoice_mirror_entry(move, setup, amount=amount)
            return links, warnings

        assets = self._single_property_assets_for_move(move)
        if not assets:
            warnings.append(
                _(
                    'Intercompany: add Property on invoice lines (multi-property tenancy) '
                    'or set property on the invoice / tenancy.'
                )
            )
            return links, warnings
        if len(assets) > 1:
            warnings.append(
                _(
                    'Multi-property tenancy: set Property on each invoice line '
                    'so the target company can be taken from each property manager.'
                )
            )
            return links, warnings

        target_co = self._company_from_property(assets)
        if not target_co:
            warnings.append(
                _('Property "%s": set a property manager with a company.')
                % assets.display_name
            )
            return links, warnings

        scheme = self._scheme_for_target_company(setup, target_co)
        if not scheme:
            warnings.append(
                _('No counterparty scheme for company "%s".') % target_co.name
            )
            return links, warnings
        links |= scheme._create_invoice_mirror_entry(move, setup)
        return links, warnings

    def _payment_journal(self, setup):
        self.ensure_one()
        journal = self.source_journal_id or setup.source_misc_journal_id
        if not journal:
            raise UserError(
                _('Set a source misc journal on scheme "%s" or on the intercompany setup.')
                % self.name
            )
        return journal

    def _create_payment_unified_entry(self, payment, setup):
        self.ensure_one()
        Link = self.env['property.intercompany.link'].sudo()
        existing = Link.search([
            ('source_model', '=', 'account.payment'),
            ('source_id', '=', payment.id),
            ('scheme_id', '=', self.id),
            ('link_type', '=', 'payment_unified'),
        ], limit=1)
        if existing:
            return self._repost_linked_mirror(existing, setup, payment)

        amount = payment.amount
        currency = payment.currency_id
        if float_is_zero(amount, precision_rounding=currency.rounding):
            return Link.browse()

        if not self.src_collection_account_id or not self.src_related_party_account_id:
            raise UserError(
                _('Scheme "%s" is missing source collection/related party accounts.') % self.name
            )

        source_co = payment.company_id
        journal = self._payment_journal(setup).with_company(source_co)
        ref = '%s — %s' % (payment.name or payment.id, self.name)
        narration = 'Intercompany payment unified for %s (%s)' % (
            payment.name, payment.partner_id.display_name,
        )
        line_vals = [
            (0, 0, {
                'name': narration,
                'account_id': self.src_collection_account_id.id,
                'debit': amount,
                'credit': 0.0,
                'partner_id': payment.partner_id.id,
            }),
            (0, 0, {
                'name': narration,
                'account_id': self.src_related_party_account_id.id,
                'debit': 0.0,
                'credit': amount,
                'partner_id': payment.partner_id.id,
            }),
        ]
        move_vals = {
            'move_type': 'entry',
            'journal_id': journal.id,
            'date': payment.date,
            'ref': ref,
            'line_ids': line_vals,
            'intercompany_generated': True,
        }
        unified = self.env['account.move'].sudo().with_company(source_co).create(move_vals)
        if setup.auto_post_mirror:
            unified.action_post()

        link = Link.create({
            'setup_id': setup.id,
            'scheme_id': self.id,
            'source_model': 'account.payment',
            'source_id': payment.id,
            'source_payment_id': payment.id,
            'mirror_move_id': unified.id,
            'link_type': 'payment_unified',
            'company_id': source_co.id,
        })
        payment.message_post(
            body='Intercompany payment unified entry '
            '<a href="#" data-oe-model="account.move" data-oe-id="%d">%s</a> created (%s).'
            % (unified.id, unified.name, self.name)
        )
        return link

    @api.model
    def _resolve_for_payment(self, payment, setup):
        schemes = setup.scheme_ids.filtered(lambda s: s.payment_auto_entry)
        if not schemes:
            return self.browse()

        tenancy = payment.tenancy_id
        explicit = tenancy.intercompany_scheme_id if tenancy else False
        if (
            explicit
            and explicit.payment_auto_entry
            and explicit.company_id == payment.company_id
        ):
            return explicit

        Link = self.env['property.intercompany.link']
        invoices = payment.reconciled_invoice_ids | payment.mm_invoice_id
        for invoice in invoices:
            link = Link.search([
                ('source_move_id', '=', invoice.id),
                ('link_type', '=', 'invoice_auto'),
            ], limit=1)
            if link.scheme_id.payment_auto_entry and link.scheme_id.company_id == payment.company_id:
                return link.scheme_id

        if len(schemes) == 1:
            return schemes

        return self.browse()