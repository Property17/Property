# -*- coding: utf-8 -*-
from odoo import api, fields, models

LANG_AR = 'ar_001'
LANG_EN = 'en_US'


def _mm_ui_lang(env):
    """Current UI language without raising if code is missing from DB."""
    lang = env.context.get('lang')
    if not lang:
        try:
            lang = env.lang
        except Exception:
            lang = None
    if not lang:
        lang = _mm_installed_lang(env, LANG_EN, 'en_GB') or LANG_EN
    return lang


def _mm_is_arabic_ui(env):
    lang = _mm_ui_lang(env).lower().replace('-', '_')
    return lang.startswith('ar') or lang in ('ar_001', 'ar_sy', 'ar_kw', 'ar_sa', 'ar_qa')


def _mm_localized_tenant_name(record):
    """Show Arabic or English label according to current UI language."""
    ar = (record.name_ar or '').strip()
    en = (record.name_en or '').strip()
    fallback = (record.name or '').strip()
    if _mm_is_arabic_ui(record.env):
        return ar or en or fallback
    return en or ar or fallback


def _mm_installed_lang(env, *candidates):
    installed = {code for code, _name in env['res.lang'].get_installed()}
    for code in candidates:
        if code in installed:
            return code
    return None


def _mm_split_bilingual_name_vals(vals, *, persist_bilingual=False):
    """Map UI name_ar/name_en; optionally persist on tenant.partner rows."""
    v = dict(vals)
    had_ar = 'name_ar' in vals
    had_en = 'name_en' in vals
    ar_raw = v.pop('name_ar', None) if had_ar else None
    en_raw = v.pop('name_en', None) if had_en else None
    ar = (ar_raw or '').strip() if ar_raw is not None else ''
    en = (en_raw or '').strip() if en_raw is not None else ''
    if not had_ar and not had_en:
        return v, '', ''
    if persist_bilingual:
        if had_ar:
            v['name_ar'] = ar
        if had_en:
            v['name_en'] = en
    if not (v.get('name') or '').strip():
        v['name'] = ar or en
    return v, ar, en


def _mm_stored_name_for_lang(record, lang_candidates):
    """Stored translation per language (account.asset); no cross-language fallback."""
    field = record._fields.get('name')
    if not field or field.translate is not True or not field.store:
        return ''
    try:
        stored = record._get_stored_translations('name')
    except (AssertionError, AttributeError):
        return ''
    if not stored:
        return ''
    lang = _mm_installed_lang(record.env, *lang_candidates)
    if not lang or lang not in stored:
        return ''
    val = stored.get(lang)
    return (val or '').strip() if val is not None else ''


def _mm_read_asset_bilingual_names(record):
    ar = _mm_stored_name_for_lang(record, (LANG_AR, 'ar_SY', 'ar'))
    en = _mm_stored_name_for_lang(record, (LANG_EN, 'en_GB'))
    if en and ar and en == ar:
        en = ''
    return ar, en


def _mm_apply_bilingual_names(record, ar, en, *, clear_en=False):
    """Write translated asset `name` values when those languages are active."""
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
        record.with_context(lang=lang_en).write({'name': ''})


class TenantPartnerBilingual(models.Model):
    _inherit = 'tenant.partner'

    # Odoo 20: res.partner.name is not translated — keep AR/EN on the tenant row.
    name_ar = fields.Char(string='Name (Arabic)')
    name_en = fields.Char(string='Name (English)')

    def _mm_partner_display_name(self):
        self.ensure_one()
        return (self.name_en or self.name_ar or self.name or '').strip()

    def _mm_sync_partner_display_name(self):
        for rec in self:
            display = rec._mm_partner_display_name()
            if display and rec.name != display:
                super(TenantPartnerBilingual, rec).write({'name': display})

    @api.depends('name_ar', 'name_en', 'name')
    @api.depends_context('lang')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = _mm_localized_tenant_name(rec)

    @api.model
    def _search_display_name(self, operator, value):
        if operator in ('=', 'ilike', 'like') or operator.endswith('like'):
            return [
                '|', '|',
                ('name_ar', operator, value),
                ('name_en', operator, value),
                ('name', operator, value),
            ]
        return super()._search_display_name(operator, value)

    @api.model_create_multi
    def create(self, vals_list):
        prepared = []
        for vals in vals_list:
            v, _ar, _en = _mm_split_bilingual_name_vals(vals, persist_bilingual=True)
            if not (v.get('name') or '').strip():
                v['name'] = (v.get('name_ar') or v.get('name_en') or '').strip()
            prepared.append(v)
        records = super().create(prepared)
        records._mm_sync_partner_display_name()
        return records

    def write(self, vals):
        vals = dict(vals)
        if 'name' in vals and 'name_ar' not in vals and 'name_en' not in vals:
            name_val = (vals.pop('name') or '').strip()
            if _mm_is_arabic_ui(self.env):
                vals['name_ar'] = name_val
            else:
                vals['name_en'] = name_val
        if 'name_ar' in vals or 'name_en' in vals:
            vals = _mm_split_bilingual_name_vals(vals, persist_bilingual=True)[0]
        res = super().write(vals)
        if any(k in vals for k in ('name_ar', 'name_en', 'name')):
            self._mm_sync_partner_display_name()
        return res

    def init(self):
        super().init()
        # Idempotent backfill when upgrading from computed bilingual fields.
        self.env.cr.execute("""
            UPDATE tenant_partner AS t
               SET name_ar = p.name
              FROM res_partner AS p
             WHERE t.parent_id = p.id
               AND (t.name_ar IS NULL OR btrim(t.name_ar) = '')
               AND p.name IS NOT NULL AND btrim(p.name) <> ''
        """)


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
            rec.name_ar, rec.name_en = _mm_read_asset_bilingual_names(rec)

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
                primary, _dummy = _mm_read_asset_bilingual_names(rec)
                if primary:
                    v['name'] = primary
                    break
        res = super().write(v)
        for rec in self:
            _mm_apply_bilingual_names(rec, ar, en, clear_en=clear_en)
        return res