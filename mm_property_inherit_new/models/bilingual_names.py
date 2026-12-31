# -*- coding: utf-8 -*-
from odoo import fields, models

LANG_AR = 'ar_001'
LANG_EN = 'en_US'


class TenantPartnerBilingual(models.Model):
    _inherit = 'tenant.partner'

    name_ar = fields.Char(
        string='Name (Arabic)',
        compute='_compute_mm_bilingual_names',
        inverse='_inverse_name_ar',
        store=False,
    )
    name_en = fields.Char(
        string='Name (English)',
        compute='_compute_mm_bilingual_names',
        inverse='_inverse_name_en',
        store=False,
    )

    def _compute_mm_bilingual_names(self):
        for rec in self:
            rec.name_ar = (rec.with_context(lang=LANG_AR).name or '').strip()
            rec.name_en = (rec.with_context(lang=LANG_EN).name or '').strip()

    def _inverse_name_ar(self):
        for rec in self:
            val = '' if rec.name_ar is None else (rec.name_ar or '').strip()
            rec.with_context(lang=LANG_AR).write({'name': val})

    def _inverse_name_en(self):
        for rec in self:
            val = '' if rec.name_en is None else (rec.name_en or '').strip()
            rec.with_context(lang=LANG_EN).write({'name': val})


class AccountAssetBilingual(models.Model):
    _inherit = 'account.asset'

    name_ar = fields.Char(
        string='Name (Arabic)',
        compute='_compute_mm_bilingual_names',
        inverse='_inverse_name_ar',
        store=False,
    )
    name_en = fields.Char(
        string='Name (English)',
        compute='_compute_mm_bilingual_names',
        inverse='_inverse_name_en',
        store=False,
    )

    def _compute_mm_bilingual_names(self):
        for rec in self:
            rec.name_ar = (rec.with_context(lang=LANG_AR).name or '').strip()
            rec.name_en = (rec.with_context(lang=LANG_EN).name or '').strip()

    def _inverse_name_ar(self):
        for rec in self:
            val = '' if rec.name_ar is None else (rec.name_ar or '').strip()
            rec.with_context(lang=LANG_AR).write({'name': val})

    def _inverse_name_en(self):
        for rec in self:
            val = '' if rec.name_en is None else (rec.name_en or '').strip()
            rec.with_context(lang=LANG_EN).write({'name': val})