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


def _mm_stored_name_for_lang(record, lang_candidates):
    """Return the stored translation only (no Odoo cross-language fallback)."""
    stored = record._get_stored_translations('name')
    if not stored:
        return ''
    lang = _mm_installed_lang(record.env, *lang_candidates)
    if not lang or lang not in stored:
        return ''
    val = stored.get(lang)
    return (val or '').strip() if val is not None else ''


def _mm_read_bilingual_names(record):
    ar = _mm_stored_name_for_lang(record, (LANG_AR, 'ar_SY', 'ar'))
    en = _mm_stored_name_for_lang(record, (LANG_EN, 'en_GB'))
    # Older saves put mandatory Arabic into en_US; do not mirror it in the English field.
    if en and ar and en == ar:
        en = ''
    elif en and ar and en != ar:
        pass
    elif en and not ar:
        # Arabic-only UI save: value may exist only under en_US until upgraded.
        lang_en = _mm_installed_lang(record.env, LANG_EN, 'en_GB')
        stored = record._get_stored_translations('name') or {}
        if lang_en and stored.get(lang_en) == en and not any(
            stored.get(code) for code in (LANG_AR, 'ar_SY', 'ar') if code in stored
        ):
            ar, en = en, ''
    return ar, en


def _mm_apply_bilingual_names(record, ar, en, *, clear_en=False):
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
    elif clear_en and lang_en:
        # User left English empty on create/save — do not keep Arabic copied into en_US.
        record.with_context(lang=lang_en).write({'name': ''})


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
            rec.name_ar, rec.name_en = _mm_read_bilingual_names(rec)

    def _inverse_name_ar(self):
        lang_ar = _mm_installed_lang(self.env, LANG_AR, 'ar_SY', 'ar')
        for rec in self:
            val = '' if rec.name_ar is None else (rec.name_ar or '').strip()
            if lang_ar:
                rec.with_context(lang=lang_ar).write({'name': val})
            else:
                rec.write({'name': val})

    def _inverse_name_en(self):
        lang_en = _mm_installed_lang(self.env, LANG_EN, 'en_GB')
        for rec in self:
            val = '' if rec.name_en is None else (rec.name_en or '').strip()
            if lang_en:
                rec.with_context(lang=lang_en).write({'name': val})

    @api.model_create_multi
    def create(self, vals_list):
        prepared, langs = [], []
        for vals in vals_list:
            v, ar, en = _mm_split_bilingual_name_vals(vals)
            prepared.append(v)
            langs.append((ar, en))
        records = super().create(prepared)
        for rec, (ar, en) in zip(records, langs):
            _mm_apply_bilingual_names(rec, ar, en, clear_en=not (en or '').strip())
        return records

    def write(self, vals):
        if 'name_ar' not in vals and 'name_en' not in vals:
            return super().write(vals)
        clear_en = 'name_en' in vals and not (vals.get('name_en') or '').strip()
        v, ar, en = _mm_split_bilingual_name_vals(vals)
        if not (v.get('name') or '').strip():
            for rec in self:
                if ar or en:
                    v['name'] = ar or en
                    break
                primary, _dummy = _mm_read_bilingual_names(rec)
                if primary:
                    v['name'] = primary
                    break
        res = super().write(v)
        for rec in self:
            _mm_apply_bilingual_names(rec, ar, en, clear_en=clear_en)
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
            rec.name_ar, rec.name_en = _mm_read_bilingual_names(rec)

    def _inverse_name_ar(self):
        lang_ar = _mm_installed_lang(self.env, LANG_AR, 'ar_SY', 'ar')
        for rec in self:
            val = '' if rec.name_ar is None else (rec.name_ar or '').strip()
            if lang_ar:
                rec.with_context(lang=lang_ar).write({'name': val})
            else:
                rec.write({'name': val})

    def _inverse_name_en(self):
        lang_en = _mm_installed_lang(self.env, LANG_EN, 'en_GB')
        for rec in self:
            val = '' if rec.name_en is None else (rec.name_en or '').strip()
            if lang_en:
                rec.with_context(lang=lang_en).write({'name': val})

    @api.model_create_multi
    def create(self, vals_list):
        prepared, langs = [], []
        for vals in vals_list:
            v, ar, en = _mm_split_bilingual_name_vals(vals)
            prepared.append(v)
            langs.append((ar, en))
        records = super().create(prepared)
        for rec, (ar, en) in zip(records, langs):
            _mm_apply_bilingual_names(rec, ar, en, clear_en=not (en or '').strip())
        return records

    def write(self, vals):
        if 'name_ar' not in vals and 'name_en' not in vals:
            return super().write(vals)
        clear_en = 'name_en' in vals and not (vals.get('name_en') or '').strip()
        v, ar, en = _mm_split_bilingual_name_vals(vals)
        if not (v.get('name') or '').strip():
            for rec in self:
                if ar or en:
                    v['name'] = ar or en
                    break
                primary, _dummy = _mm_read_bilingual_names(rec)
                if primary:
                    v['name'] = primary
                    break
        res = super().write(v)
        for rec in self:
            _mm_apply_bilingual_names(rec, ar, en, clear_en=clear_en)
        return res