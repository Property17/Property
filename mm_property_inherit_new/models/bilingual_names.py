# -*- coding: utf-8 -*-
from odoo import api, fields, models

LANG_AR = 'ar_001'
LANG_EN = 'en_US'


def _mm_split_bilingual_name_vals(vals):
    """Map UI name_ar/name_en into delegated partner `name` (required on create)."""
    v = dict(vals)
    ar_raw = v.pop('name_ar', None)
    en_raw = v.pop('name_en', None)
    ar = (ar_raw or '').strip() if ar_raw is not None else ''
    en = (en_raw or '').strip() if en_raw is not None else ''
    if ar_raw is None and en_raw is None:
        return v, '', ''
    if not (v.get('name') or '').strip():
        v['name'] = ar or en
    return v, ar, en


def _mm_installed_lang(env, *candidates):
    installed = {code for code, _name in env['res.lang'].get_installed()}
    for code in candidates:
        if code in installed:
            return code
    return None


def _mm_apply_bilingual_names(record, ar, en):
    """Write translated `name` values when those languages are active."""
    env = record.env
    lang_ar = _mm_installed_lang(env, LANG_AR, 'ar_SY', 'ar')
    lang_en = _mm_installed_lang(env, LANG_EN, 'en_GB')
    if ar:
        if lang_ar:
            record.with_context(lang=lang_ar).write({'name': ar})
        elif not lang_en:
            record.write({'name': ar})
    if en and lang_en:
        record.with_context(lang=lang_en).write({'name': en})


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

    @api.model_create_multi
    def create(self, vals_list):
        prepared, langs = [], []
        for vals in vals_list:
            v, ar, en = _mm_split_bilingual_name_vals(vals)
            prepared.append(v)
            langs.append((ar, en))
        records = super().create(prepared)
        for rec, (ar, en) in zip(records, langs):
            _mm_apply_bilingual_names(rec, ar, en)
        return records

    def write(self, vals):
        if 'name_ar' not in vals and 'name_en' not in vals:
            return super().write(vals)
        v, ar, en = _mm_split_bilingual_name_vals(vals)
        if not (v.get('name') or '').strip():
            for rec in self:
                if ar or en:
                    v['name'] = ar or en
                    break
                primary = (
                    (rec.with_context(lang=LANG_AR).name or '').strip()
                    or (rec.with_context(lang=LANG_EN).name or '').strip()
                )
                if primary:
                    v['name'] = primary
                    break
        res = super().write(v)
        for rec in self:
            _mm_apply_bilingual_names(rec, ar, en)
        return res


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

    @api.model_create_multi
    def create(self, vals_list):
        prepared, langs = [], []
        for vals in vals_list:
            v, ar, en = _mm_split_bilingual_name_vals(vals)
            prepared.append(v)
            langs.append((ar, en))
        records = super().create(prepared)
        for rec, (ar, en) in zip(records, langs):
            _mm_apply_bilingual_names(rec, ar, en)
        return records

    def write(self, vals):
        if 'name_ar' not in vals and 'name_en' not in vals:
            return super().write(vals)
        v, ar, en = _mm_split_bilingual_name_vals(vals)
        if not (v.get('name') or '').strip():
            for rec in self:
                if ar or en:
                    v['name'] = ar or en
                    break
                primary = (
                    (rec.with_context(lang=LANG_AR).name or '').strip()
                    or (rec.with_context(lang=LANG_EN).name or '').strip()
                )
                if primary:
                    v['name'] = primary
                    break
        res = super().write(v)
        for rec in self:
            _mm_apply_bilingual_names(rec, ar, en)
        return res