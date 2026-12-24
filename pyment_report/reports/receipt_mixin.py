# -*- coding: utf-8 -*-
import base64
import json
import re
from calendar import monthrange
from datetime import date
from functools import lru_cache

from dateutil.relativedelta import relativedelta

from markupsafe import Markup, escape
from num2words import num2words

from odoo import _, api, models
from odoo.exceptions import ValidationError
from odoo.tools import file_open, format_amount

ARABIC_FONT_FAMILY = 'MM Noto Sans Arabic'
ARABIC_FONT_FILES = (
    ('pyment_report/static/fonts/NotoSansArabic-Reg.ttf', 'normal'),
    ('pyment_report/static/fonts/NotoSansArabic-Bol.ttf', 'bold'),
)


@lru_cache(maxsize=1)
def _arabic_font_css():
    """Embed the Odoo 17 Arabic font so PDFs never fall back to server fonts."""
    rules = []
    for path, weight in ARABIC_FONT_FILES:
        with file_open(path, 'rb') as font_file:
            data = base64.b64encode(font_file.read()).decode()
        rules.append(
            "@font-face { font-family: '%s'; font-weight: %s; font-style: normal; "
            "src: url(data:font/ttf;base64,%s) format('truetype'); }"
            % (ARABIC_FONT_FAMILY, weight, data)
        )
    return '\n'.join(rules)


ARABIC_LETTERS = '\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF'
ARABIC_RUN = re.compile('[%s]+(?:[\\s\u060C\u061B\u061F]+[%s]+)*' % (ARABIC_LETTERS, ARABIC_LETTERS))


def _arabic_markup(text):
    """wkhtmltopdf ignores later fonts in a font-family list once a web font
    (Lato) is loaded, so Arabic runs must carry the Arabic font explicitly."""
    if not text:
        return ''
    text = str(text)
    parts = []
    last = 0
    for match in ARABIC_RUN.finditer(text):
        parts.append(escape(text[last:match.start()]))
        parts.append(Markup('<span class="mm-ar">%s</span>') % match.group())
        last = match.end()
    parts.append(escape(text[last:]))
    return Markup('').join(parts)


class PropertyReceiptMixin(models.AbstractModel):
    _name = 'pyment_report.receipt.mixin'
    _description = 'Rent / Deposit Receipt Builder'

    @api.model
    def _receipt_payment_lines(self, move):
        """Payments reconciled with the invoice, oldest first."""
        widget = move.invoice_payments_widget
        if isinstance(widget, (bytes, bytearray)):
            widget = widget.decode()
        if isinstance(widget, str):
            try:
                widget = json.loads(widget)
            except ValueError:
                widget = {}
        if not isinstance(widget, dict):
            return []
        return [line for line in widget.get('content') or [] if line.get('account_payment_id')]

    @api.model
    def _receipt_payments(self, move):
        """(payment, amount, widget line) oldest first.

        Payments on journals without an outstanding account have no journal
        entry, so they are only linked through matched_payment_ids.
        """
        Payment = self.env['account.payment'].sudo()
        result = []
        for line in self._receipt_payment_lines(move):
            result.append((Payment.browse(line['account_payment_id']), line.get('amount') or 0.0, line))
        seen = {payment.id for payment, _amount, _line in result}
        for payment in move.sudo().matched_payment_ids:
            if payment.id not in seen and payment.state in ('paid', 'reconciled'):
                result.append((payment, payment.amount, {}))
        result.sort(key=lambda item: (item[0].date or date.min, item[0].id))
        return result

    @api.model
    def _receipt_tenancy(self, move):
        tenancy = move.tenancy_id or getattr(move, 'new_tenancy_id', False)
        schedule = self.env['tenancy.rent.schedule'].search([('invoice_id', '=', move.id)], limit=1)
        if not tenancy and schedule:
            tenancy = schedule.tenancy_id
        return tenancy, schedule

    @api.model
    def _receipt_units(self, move, tenancy):
        """Building (parent property) and unit names; all units for multi-property."""
        units = self.env['account.asset']
        if 'prop_ids' in move._fields and move.prop_ids:
            units = move.prop_ids.mapped('property_id')
        elif tenancy and tenancy.multi_prop and tenancy.prop_ids:
            units = tenancy.prop_ids.filtered(lambda line: not line.move_id).mapped('property_id')
        elif tenancy:
            units = tenancy.unit_id or tenancy.property_id
        elif move.property_id:
            units = move.property_id

        building = tenancy.property_id if tenancy else self.env['account.asset']
        if not building and units:
            building = units[:1].parent_property_id or units[:1]
        if building and building in units and len(units) == 1 and building.parent_property_id:
            building = building.parent_property_id
        return (
            building.name if building else '',
            ', '.join(filter(None, units.mapped('name'))),
        )

    @api.model
    def _receipt_format_date(self, value):
        return value.strftime('%d/%m/%Y') if value else ''

    @api.model
    def _receipt_period_end(self, schedule, tenancy):
        """End of rent period for the receipt when the schedule line has no end_date."""
        if schedule.end_date:
            return schedule.end_date
        start = schedule.start_date
        if not start:
            return False
        next_line = self.env['tenancy.rent.schedule'].search([
            ('tenancy_id', '=', tenancy.id),
            ('start_date', '>', start),
            ('id', '!=', schedule.id),
        ], order='start_date asc', limit=1)
        if next_line and next_line.start_date:
            return next_line.start_date - relativedelta(days=1)
        return start.replace(day=monthrange(start.year, start.month)[1])

    @api.model
    def _receipt_period_text(self, schedule, tenancy):
        if not schedule or not schedule.start_date:
            return ''
        end = self._receipt_period_end(schedule, tenancy)
        start_txt = self._receipt_format_date(schedule.start_date)
        if not end:
            return start_txt
        end_txt = self._receipt_format_date(end)
        if end_txt == start_txt:
            return start_txt
        return _('من %s حتى %s') % (start_txt, end_txt)

    @api.model
    def _receipt_amount_in_words(self, amount):
        return num2words(amount or 0, lang='ar_001') + _(' فقط ')

    @api.model
    def _receipt_payment_reference(self, payment, move, schedule):
        """Cheque / transfer reference typed by the user.

        schedule.cheque_detail is related to the invoice payment_reference,
        which Odoo fills with document numbers, so it is not used.
        """
        candidates = [
            payment and getattr(payment, 'cheque_reference', False),
            getattr(move, 'cheque_detail', False),
            payment and payment.memo,
        ]
        document_numbers = {move.name, move.payment_reference} | set(move.sudo().matched_payment_ids.mapped('name'))
        if payment:
            document_numbers.add(payment.name)
        for value in candidates:
            if value and value not in document_numbers:
                return value
        return ''

    @api.model
    def _receipt_visibility_flags(self, doc):
        """Which optional receipt rows/columns to render (empty = hidden)."""
        currency = doc['currency']
        pending = doc.get('pending') or 0.0
        paid = bool(doc.get('receipt_no'))
        return {
            'show_payment_details': paid,
            'show_pending': not currency.is_zero(pending),
            'show_sign_row': paid or bool(
                doc.get('notes') or doc.get('received_by') or doc.get('stamp_data_uri')
            ),
        }

    @api.model
    def _receipt_apply_visibility(self, doc):
        doc.update(self._receipt_visibility_flags(doc))
        return doc

    @api.model
    def _receipt_docs(self, moves, is_deposit):
        """One receipt per payment; unpaid invoices print once with empty payment fields."""
        portal_payment_id = self.env.context.get('portal_payment_id')
        docs = []
        for move in moves:
            if move.state == 'blocked':
                raise ValidationError(_("You don't have accesses to print in this state"))
            tenancy, schedule = self._receipt_tenancy(move)
            building, property_no = self._receipt_units(move, tenancy)
            period = self._receipt_period_text(schedule, tenancy) if schedule and tenancy else ''
            base = {
                'move': move,
                'currency': move.currency_id,
                'tenancy_no': (tenancy.code or tenancy.name) if tenancy else '',
                'due_date': self._receipt_format_date(move.invoice_date_due or move.invoice_date),
                'tenant': move.partner_id.name or '',
                'building': building,
                'property_no': property_no,
                'period': period,
                'amount': move.amount_total,
                'notes': (schedule and schedule.note) or getattr(move, 'note', '') or '',
                'is_deposit': is_deposit,
            }

            payments = self._receipt_payments(move)
            if not payments:
                docs.append(self._receipt_apply_visibility(dict(
                    base,
                    receipt_no='',
                    amount_paid=False,
                    amount_words='',
                    pending=move.amount_residual,
                    payment_date='',
                    payment_method='',
                    payment_reference=self._receipt_payment_reference(False, move, schedule),
                    received_by='',
                )))
                continue

            cumulative = 0.0
            for payment, amount, line in payments:
                cumulative += amount
                if portal_payment_id and payment.id != portal_payment_id:
                    continue
                docs.append(self._receipt_apply_visibility(dict(
                    base,
                    receipt_no=payment.name or '',
                    amount_paid=amount,
                    amount_words=self._receipt_amount_in_words(amount),
                    pending=max(move.amount_total - cumulative, 0.0),
                    payment_date=self._receipt_format_date(payment.date),
                    payment_method=(
                        payment.payment_method_line_id.name
                        or line.get('payment_method_name')
                        or line.get('journal_name')
                        or ''
                    ),
                    payment_reference=self._receipt_payment_reference(payment, move, schedule),
                    received_by=payment.create_uid.name or '',
                )))
        return docs

    @api.model
    def _receipt_report_values(self, docids, is_deposit):
        moves = self.env['account.move'].browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'account.move',
            'docs': self._receipt_docs(moves, is_deposit),
            'receipt_font_css': Markup(_arabic_font_css()),
            'receipt_font_family': ARABIC_FONT_FAMILY,
            'mm_ar': _arabic_markup,
            'mm_money': lambda amount, currency: _arabic_markup(
                format_amount(self.env, amount or 0.0, currency)),
        }
