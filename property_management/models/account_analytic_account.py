# See LICENSE file for full copyright and licensing details

import zlib
from datetime import datetime
from typing import Any
from dateutil.relativedelta import relativedelta
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError, UserError
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT

class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    cumulative_balance = fields.Monetary(
        string="Balance",
        compute="_compute_cumulative_balance",
        store=False,
        currency_field='company_currency_id',
        help="Running balance up to this line based on debit and credit for the tenancy.",
    )

    @api.depends('debit', 'credit', 'date', 'tenancy_id')
    def _compute_cumulative_balance(self):
        """Running balance per tenancy; one search per tenancy group."""
        self.cumulative_balance = 0.0
        lines_with_tenancy = self.filtered('tenancy_id')
        if not lines_with_tenancy:
            return
        tenancy_ids = lines_with_tenancy.mapped('tenancy_id').ids
        all_lines = self.env['account.move.line'].search(
            [('tenancy_id', 'in', tenancy_ids)],
            order='tenancy_id, date, id',
        )
        running = {}
        balances = {}
        for line in all_lines:
            tid = line.tenancy_id.id
            running[tid] = running.get(tid, 0.0) + (line.debit - line.credit)
            balances[line.id] = running[tid]
        for rec in lines_with_tenancy:
            rec.cumulative_balance = balances.get(rec.id, 0.0)


class PropertyTenancy(models.Model):
    """Dedicated tenancy contract model (not account.analytic.account)."""
    _name = "property.tenancy"
    _description = "Property Tenancy"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "code, id"

    name = fields.Char(
        string="Name",
        required=True,
        tracking=True,
        default='/',
        copy=False,
    )
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        related="company_id.currency_id",
        store=True,
        readonly=True,
    )

    @api.depends('total_credit_amt', 'total_debit_amt')
    def _compute_total_deb_cre_amt(self):
        """
        This method is used to calculate the total income amount by subtracting 
        total debit amount from total credit amount.
        """
        for tenancy in self:
            total = tenancy.total_debit_amt - tenancy.total_credit_amt
            tenancy.total_deb_cre_amt = total or 0.0

    @api.depends('account_move_line_ids.credit')
    def _compute_total_credit_amt(self):
        """
        This method calculates the total credit amount by summing the 'credit' 
        field values from the related account move lines.
        """
        for tenancy in self:
            tenancy.total_credit_amt = sum(line.credit for line in tenancy.account_move_line_ids) or 0.0


    @api.depends('account_move_line_ids.debit')
    def _compute_total_debit_amt(self):
        """
        Calculates the total debit amount for each tenancy by summing 
        the debit values from related account move lines.
        """
        for tenancy in self:
            tenancy.total_debit_amt = sum(line.debit for line in tenancy.account_move_line_ids) or 0.0

    @api.depends('rent_schedule_ids', 'rent_schedule_ids.amount')
    def _compute_total_rent(self):
        """
        This method is used to calculate Total Rent of current Tenancy.
        @param self: The object pointer
        @return: Calculated Total Rent.
        """
        for tenancy_brw in self:
            tenancy_brw.total_rent = sum(
                propety_brw.amount for propety_brw in
                tenancy_brw.rent_schedule_ids)

    # @api.depends('deposit')
    # def _compute_payment_type(self):
    #     """
    #     This method is used to set deposit return and deposit received
    #     boolean field accordingly to current Tenancy.
    #     @param self: The object pointer
    #     """
    #     self.deposit_received = False
    #     for tennancy in self:
    #         for payment in self.env['account.payment'].search(
    #                 [('tenancy_id', '=', tennancy.id),
    #                  ('state', '=', 'posted'),
    #                  ('is_deposit_receive', '=', True)]):
    #             if payment.payment_type == 'inbound':
    #                 tennancy.deposit_received = True

    @api.depends('prop_ids', 'multi_prop')
    def _total_prop_rent(self):
        """
        This method calculate total rent of all the selected property.
        @param self: The object pointer
        """
        self.ensure_one()
        if self._context.get('is_landlord_rent'):
            prop_val = self.prop_ids.ground_rent or 0.0
        else:
            prop_val = self.property_id.ground_rent or 0.0
        for pro_record in self:
            if pro_record.multi_prop:
                total = sum(prope_ids.ground for prope_ids
                            in pro_record.prop_ids)
                pro_record.rent = total + prop_val
            else:
                pro_record.rent = prop_val
                
    # @api.model
    # def default_get(self, fields):
    #     res = super(AccountAnalyticAccount, self).default_get(fields)
    #     if res.get('date_start'):
    #         res.update({'date': res['date_start'] + relativedelta(years=1)})
    #     return res
    
    # @api.model
    # def default_get(self, fields):
    #     res = super(AccountAnalyticAccount, self).default_get(fields)
    #     if res.get('date_start'):
    #         res.update({'date': res['date_start'] + relativedelta(years=5, days=-1)})
    #     return res
        
    plan_id = fields.Many2one(
        comodel_name='account.analytic.plan',
        string='Analytic Plan')
     
    contract_attachment = fields.Binary(
        string='Tenancy Contract',
        help='Contract document attachment for selected property')
    is_property = fields.Boolean(
        string='Is Property?')
    resident_type = fields.Selection(
        [('tenant_tenancy', 'Tenant Tenancy')], string="Resident Type")
    rent_entry_chck = fields.Boolean(
        string='Rent Entries Check',
        default=False)
    
    deposit_received = fields.Boolean(
        string='Deposit Received',
        default=False,
        readonly=False,
        copy=False,
        tracking=True,
        help="True if deposit amount received for current Tenancy.")
    
    # deposit_received = fields.Boolean(
    #     string='Deposit Received?',
    #     default=False,
    #     readonly=False,
    #     compute='_compute_payment_type',
    #     copy=False,
    #     help="True if deposit amount received for current Tenancy.")
    deposit_return = fields.Boolean(
        string='Deposit Returned',
        default=False,
        type='boolean',
        compute='compute_amount_return',
        copy=False,
         tracking=True,
        help="True if deposit amount returned for current Tenancy.")
    code = fields.Char(
        string='Reference',
        default="/",  tracking=True,)
    doc_name = fields.Char(
        string='Filename')
    date = fields.Date(
        string='Expiration Date',
        index=True,
        compute="_compute_date",
        store=True,
        help="Tenancy contract end date.")
   
    date_start = fields.Date(
        string='Start Date',
         tracking=True,
        default=fields.Date.context_today,
        help="Tenancy contract start date .")

    duration = fields.Integer(
        string="Duration",
        compute='_compute_duration',
        store=True,
        readonly=False,
        precompute=True,
        tracking=True,
        help="Filled from the Rent Type interval (e.g. Monthly (3) → 3 Months). "
             "Days: enter the number of days.",
    )
    duration_unit = fields.Selection(
        [
            ('days', 'Days'),
            ('months', 'Months'),
            ('years', 'Years'),
        ],
        string='Duration Unit',
        compute='_compute_duration_unit',
        store=True,
        readonly=False,
        precompute=True,
        required=True,
        tracking=True,
        help='Set automatically from Rent Type (Monthly → Months, Yearly → Years, '
             'Days/Weekly → Days).',
    )
                
    ten_date = fields.Date(
        string='Date',
        default=fields.Date.context_today,
        index=True,
        help="Tenancy contract creation date.")
    amount_fee_paid = fields.Integer(
        string='Amount of Fee Paid')
    manager_id = fields.Many2one(
        comodel_name='res.users',
        string='Account Manager',
        help="Manager of Tenancy.")
    # property_id = fields.Many2one(
    #     comodel_name='account.asset',
    #     string='Property',
    #     domain="[('is_property','=', True),('property_manager_id','=', self.property_manager_id)]",
    #     copy=False,
    #     help="Name of Property.")
    tenant_id = fields.Many2one(
        comodel_name='tenant.partner',
         tracking=True,
        string='Tenant',
        domain="[('tenant', '=', True)]",
        help="Tenant Name of Tenancy.")
    contact_id = fields.Many2one(
        comodel_name='res.partner',
        string='Contact',
        help="Contact person name.")
    rent_schedule_ids = fields.One2many(
        comodel_name='tenancy.rent.schedule',
        inverse_name='tenancy_id',
        string='Rent Schedule')
    account_move_line_ids = fields.One2many(
        comodel_name='account.move.line',
        inverse_name='tenancy_id',
        string='Entries',)
    rent = fields.Monetary(
        string='Tenancy Rent',
         tracking=True,
        currency_field='currency_id',
        help="Tenancy rent for selected property per Month.")
    
    deposit = fields.Monetary(
        string='Deposit',
        default=0.0,
        currency_field='currency_id',
        copy=False,
        help="Deposit amount for tenancy.")
    total_rent = fields.Monetary(
        string='Total Rent',
        store=True,
        readonly=True,
        currency_field='currency_id',
        compute='_compute_total_rent',
        help='Total rent of this Tenancy.')
    amount_return = fields.Monetary(
        string='Amount Deposit Returned',
        default=0.0,
        currency_field='currency_id',
        copy=False,
        help="Deposit Returned amount for Tenancy.")
    total_debit_amt = fields.Monetary(
        string='Total Debit Amount',
        default=0.0,
        compute='_compute_total_debit_amt',
        currency_field='currency_id')
    total_credit_amt = fields.Monetary(
        string='Total Credit Amount',
        default=0.0,
        compute='_compute_total_credit_amt',
        currency_field='currency_id')
    total_deb_cre_amt = fields.Monetary(
        string='Total Expenditure',
        default=0.0,
        compute='_compute_total_deb_cre_amt',
        currency_field='currency_id')
    description = fields.Text(
        string='Description',
        help='Additional Terms and Conditions')
    duration_cover = fields.Text(
        string='Duration of Cover',
        help='Additional Notes')
    acc_pay_dep_rec_id = fields.Many2one(
        comodel_name='account.payment',
        string='Account Payment',
        copy=False,
        help="Deposit received via customer payment.")
    acc_inv_dep_rec_id = fields.Many2one(
        comodel_name='account.move',
        string='Deposit Receive Invoice',
        copy=False,
        help="Customer invoice created to receive tenancy deposit.")
    acc_pay_dep_ret_id = fields.Many2one(
        comodel_name='account.payment',
        string='Tenancy Manager',
        copy=False,
        help="Manager of Tenancy.")
    rent_type_id = fields.Many2one(
        comodel_name='rent.type',
        string='Rent Type')
    deposit_scheme_type = fields.Selection(
        [('insurance', 'Insurance-based')],
        'Type of Scheme')
    state = fields.Selection(
        [('template', 'Template'),
         ('draft', 'New'),
         ('book', 'Booked'),
         ('open', 'In Progress'),
         ('pending', 'Renewal'),
         ('expired', 'Expired'),
         ('close', 'Closed'),
         ('cancelled', 'Cancelled')],
        string='Status',
        required=True,
        copy=False,
        tracking=True,
        default='draft')
    invoice_id = fields.Many2one(
        comodel_name='account.move',
        copy=False,
        string='Invoice')
    multi_prop = fields.Boolean(
        string='Multiple Property',
        help="Check this box Multiple property.")
    
   
    
    penalty_a = fields.Boolean(
        'Penalty')
    recurring = fields.Boolean(
        'Recurring')
    main_cost = fields.Float(
        string='Maintenance Cost',
        default=0.0,
        help="Insert maintenance cost")
    tenancy_cancelled = fields.Boolean(
        string='Tanency Cancelled',
        default=False)
    show_cancel_tenancy_btn = fields.Boolean(
        compute='_compute_show_cancel_tenancy_btn',
        string='Show Cancel Tenancy',
    )
    property_id = fields.Many2one(
        comodel_name='account.asset',
        string='Property',
        copy=False,
        help="Name of Property."
    )

    
    property_ids_domain = fields.Many2many(
        'account.asset',
        compute='_compute_property_ids_domain',
        store=False,
        help="Dynamically filtered properties based on the selected Property Manager."
    )
    property_manager_id = fields.Many2one(comodel_name='res.partner', string='Property Manager')
    unit_id = fields.Many2one(
        comodel_name='account.asset',
        string='Property',
        copy=False,
        domain="[('is_property', '=', True), ('is_unit', '=', True), ('parent_property_id', '=', property_id)]",
        help='Unit under the Parent Property.',
        context={
            'list_view_ref': 'property_management.property_view_asset_tree',
            'form_view_ref': 'property_management.property_asset_form',
        },
    )
    leased_asset_id = fields.Many2one(
        comodel_name='account.asset',
        string='Property / Unit',
        compute='_compute_leased_asset_id',
        store=True,
        index=True,
        help='Unit if set, otherwise parent property (for filters and search panel).',
    )
    searchpanel_asset_ids = fields.Many2many(
        comodel_name='account.asset',
        relation='property_tenancy_searchpanel_asset_rel',
        column1='tenancy_id',
        column2='asset_id',
        string='Property / Unit (Search)',
        compute='_compute_searchpanel_asset_ids',
        store=True,
        help='Parent property, unit, and multi-property units for the tenancy search panel.',
    )

    @api.depends('unit_id', 'property_id')
    def _compute_leased_asset_id(self):
        for tenancy in self:
            tenancy.leased_asset_id = tenancy.unit_id or tenancy.property_id

    @api.depends('unit_id', 'property_id')
    def _compute_searchpanel_asset_ids(self):
        for tenancy in self:
            tenancy.searchpanel_asset_ids = tenancy.property_id | tenancy.unit_id

    _SEARCHPANEL_FLOOR_CRC_BITS = 20

    @api.model
    def _encode_searchpanel_floor_id(self, building_id, floor):
        """Synthetic search-panel id for a floor under a building (negative int)."""
        floor = (floor or '').strip()
        crc = zlib.crc32(floor.encode('utf-8')) & ((1 << self._SEARCHPANEL_FLOOR_CRC_BITS) - 1)
        return -(building_id * (1 << self._SEARCHPANEL_FLOOR_CRC_BITS) + crc)

    @api.model
    def _decode_searchpanel_floor_id(self, panel_id):
        n = -int(panel_id)
        mask = (1 << self._SEARCHPANEL_FLOOR_CRC_BITS) - 1
        return n >> self._SEARCHPANEL_FLOOR_CRC_BITS, n & mask

    @api.model
    def _searchpanel_floor_name_for_crc(self, building_id, floor_crc):
        units = self.env['account.asset'].sudo().search([
            ('parent_property_id', '=', building_id),
            ('is_unit', '=', True),
            ('floor', '!=', False),
        ])
        for unit in units:
            floor = (unit.floor or '').strip()
            if not floor:
                continue
            crc = zlib.crc32(floor.encode('utf-8')) & ((1 << self._SEARCHPANEL_FLOOR_CRC_BITS) - 1)
            if crc == floor_crc:
                return floor
        return None

    @api.model
    def _searchpanel_or_domains(self, domains):
        if not domains:
            return [('id', '=', False)]
        if len(domains) == 1:
            return domains[0]
        result = ['|'] * (len(domains) - 1)
        for dom in domains:
            result.extend(dom)
        return result

    @api.model
    def _searchpanel_rewrite_domain_leaf(self, leaf):
        if not (isinstance(leaf, (list, tuple)) and len(leaf) == 3 and leaf[0] == 'searchpanel_asset_ids'):
            return None
        operator, value = leaf[1], leaf[2]
        if operator == '=':
            ids = [value] if value else []
        elif operator == 'in':
            ids = list(value) if value else []
        else:
            return None
        asset_ids = [i for i in ids if isinstance(i, int) and i > 0]
        floor_ids = [i for i in ids if isinstance(i, int) and i < 0]
        if not floor_ids:
            return None
        domains = []
        if asset_ids:
            domains.append([('searchpanel_asset_ids', 'in', asset_ids)])
        for floor_id in floor_ids:
            building_id, floor_crc = self._decode_searchpanel_floor_id(floor_id)
            floor_name = self._searchpanel_floor_name_for_crc(building_id, floor_crc)
            if not floor_name:
                continue
            domains.append([
                '&',
                ('property_id', '=', building_id),
                ('unit_id.floor', '=', floor_name),
            ])
        if not domains:
            return [('id', '=', False)]
        return self._searchpanel_or_domains(domains)

    @api.model
    def _searchpanel_expand_floor_domain(self, domain):
        if not domain:
            return domain
        from odoo.fields import Domain
        was_domain = isinstance(domain, Domain)
        domain_list = list(domain)
        result = []
        for item in domain_list:
            if isinstance(item, (list, tuple)) and item and item[0] not in ('!', '&', '|'):
                rewritten = self._searchpanel_rewrite_domain_leaf(item)
                result.extend(rewritten or [item])
            else:
                result.append(item)
        if was_domain:
            return Domain(result)
        return result

    @api.model
    def _search(
        self,
        domain,
        offset=0,
        limit=None,
        order=None,
        *,
        active_test=True,
        bypass_access=False,
    ):
        domain = self._searchpanel_expand_floor_domain(domain)
        return super()._search(
            domain,
            offset=offset,
            limit=limit,
            order=order,
            active_test=active_test,
            bypass_access=bypass_access,
        )

    @api.model
    def _searchpanel_add_floor_hierarchy(self, res, **kwargs):
        """Insert floor level between building and unit in the search panel tree."""
        values = res.get('values') or []
        if not values:
            return res
        parent_field = res.get('parent_field') or 'parent_property_id'
        values_by_id = {val['id']: dict(val) for val in values}
        asset_model = self.env['account.asset'].sudo()
        floor_nodes = {}
        for val_id in list(values_by_id):
            unit = asset_model.browse(val_id)
            if not unit.exists() or not unit.is_unit:
                continue
            floor = (unit.floor or '').strip()
            building = unit.parent_property_id
            if not building:
                continue
            if floor:
                floor_id = self._encode_searchpanel_floor_id(building.id, floor)
                if floor_id not in floor_nodes:
                    floor_nodes[floor_id] = {
                        'id': floor_id,
                        'display_name': floor,
                        parent_field: building.id,
                    }
                values_by_id[val_id][parent_field] = floor_id
            else:
                values_by_id[val_id][parent_field] = building.id
        values_by_id.update(floor_nodes)
        if kwargs.get('enable_counters'):
            from odoo.fields import Domain
            true = Domain.TRUE
            model_domain = Domain(kwargs.get('search_domain', true)).optimize(self)
            extra_domain = (
                Domain(kwargs.get('category_domain', true))
                & Domain(kwargs.get('filter_domain', true))
            ).optimize(self)
            base_domain = list(model_domain) + list(extra_domain)
            domain_image = self._search_panel_field_image(
                field_name='searchpanel_asset_ids',
                model_domain=model_domain,
                extra_domain=extra_domain,
                only_counters=True,
            )
            for val in values_by_id.values():
                vid = val['id']
                if vid in floor_nodes:
                    building_id, floor_crc = self._decode_searchpanel_floor_id(vid)
                    floor_name = self._searchpanel_floor_name_for_crc(building_id, floor_crc)
                    val['__count'] = (
                        self.search_count(base_domain + [
                            ('property_id', '=', building_id),
                            ('unit_id.floor', '=', floor_name),
                        ])
                        if floor_name else 0
                    )
                else:
                    img = domain_image.get(vid)
                    val['__count'] = img['__count'] if img else 0
            self._search_panel_global_counters(values_by_id, parent_field)
        res['values'] = list(values_by_id.values())
        return res

    @api.model
    def search_panel_select_range(self, field_name, **kwargs):
        if field_name != 'searchpanel_asset_ids':
            return super().search_panel_select_range(field_name, **kwargs)
        hierarchize = kwargs.get('hierarchize', True)
        enable_counters = kwargs.get('enable_counters')
        load_kwargs = dict(kwargs, enable_counters=False) if enable_counters else kwargs
        res = super().search_panel_select_range(field_name, **load_kwargs)
        if hierarchize:
            if enable_counters:
                res = self._searchpanel_add_floor_hierarchy(res, **kwargs)
            else:
                res = self._searchpanel_add_floor_hierarchy(res, enable_counters=False)
        elif enable_counters and res.get('values'):
            from odoo.fields import Domain
            true = Domain.TRUE
            model_domain = Domain(kwargs.get('search_domain', true)).optimize(self)
            extra_domain = (
                Domain(kwargs.get('category_domain', true))
                & Domain(kwargs.get('filter_domain', true))
            ).optimize(self)
            domain_image = self._search_panel_field_image(
                field_name,
                model_domain=model_domain,
                extra_domain=extra_domain,
                only_counters=True,
            )
            for val in res['values']:
                img = domain_image.get(val['id'])
                val['__count'] = img['__count'] if img else 0
        return res
    close_date = fields.Date(string='Close Date')
    activity_type_name = fields.Text(string='Activity Type')

    account_move_line_debit_ids = fields.One2many(
        comodel_name='account.move.line',
        inverse_name='tenancy_id',
        string='Entries',
    )
    # compute='_compute_account_move_line_debit_ids',
    
    schedule_start_from = fields.Selection(
        [('start_date', 'Start Date'),
         ('chosen_date', 'Chosen Date')],
        string='Schedule Start From',
        default='start_date',  tracking=True)
    chosen_date = fields.Date(
        string='Chosen Date',
        tracking=True,
        help="Tenancy contract start date .")
    partner_id = fields.Many2one('res.partner' , string='Customer')
    multi_properitis = fields.Text(
        string='Properties',
        help="Multiple property.",
        store=True)
    
    @api.onchange('tenant_id')
    def _onchange_tenant_id(self):
        if self.tenant_id:
            self.partner_id = self.tenant_id.parent_id
        else:
            self.partner_id = False 

    
    _RENTTYPE_TO_DURATION = {
        'Days': 'days',
        'Weekly': 'days',
        'Monthly': 'months',
        'Yearly': 'years',
    }

    @api.depends('rent_type_id', 'rent_type_id.renttype', 'rent_type_id.name')
    def _compute_duration(self):
        """Duration number from Rent Type interval (Monthly (3) → 3, Yearly (1) → 1)."""
        for record in self:
            rt = record.rent_type_id
            interval = int(rt.name) if rt and (rt.name or '').isdigit() else 0
            if rt.renttype in ('Monthly', 'Yearly') and interval:
                record.duration = interval
            elif rt.renttype == 'Weekly' and interval:
                record.duration = interval * 7
            elif not record.duration:
                record.duration = 0

    @api.depends('rent_type_id', 'rent_type_id.renttype')
    def _compute_duration_unit(self):
        """Duration Unit follows Rent Type (read-only on the form)."""
        for record in self:
            unit = self._RENTTYPE_TO_DURATION.get(record.rent_type_id.renttype)
            if unit:
                record.duration_unit = unit
            elif not record.duration_unit:
                record.duration_unit = 'years'

    @api.depends('date_start', 'duration', 'duration_unit')
    def _compute_date(self):
        for record in self:
            if record.date_start and record.duration:
                unit = record.duration_unit or 'years'
                if unit == 'days':
                    record.date = record.date_start + relativedelta(days=record.duration - 1)
                elif unit == 'months':
                    record.date = record.date_start + relativedelta(months=record.duration, days=-1)
                else:
                    record.date = record.date_start + relativedelta(years=record.duration, days=-1)
            else:
                record.date = False


    # @api.depends('account_move_line_ids.debit')
    # def _compute_account_move_line_debit_ids(self):
    #     for record in self:
    #         record.account_move_line_debit_ids = record.account_move_line_ids.filtered(lambda line: line.debit > 0)

    @api.depends('property_manager_id')
    def _compute_property_ids_domain(self):
        for record in self:
            if record.property_manager_id:
                draft_properties = record.property_manager_id.properties.filtered(
                    lambda p: p.property_state == 'draft' and not p.is_unit
                )
                record.property_ids_domain = draft_properties
            else:
                record.property_ids_domain = self.env['account.asset']

    def _get_tenancy_property(self):
        """Asset used for booking/income; overridden when Unit is used on tenancy."""
        self.ensure_one()
        return self.property_id

    def _get_unit_analytic_distribution(self):
        """Hook for Unit analytic distribution on invoice lines."""
        self.ensure_one()
        return {}
                

    @api.constrains('date_start', 'date')
    def check_date_overlap(self):
        """
        This is a constraint method used to check the from date smaller than
        the Exiration date.
        @param self : object pointer
        """
        for rec in self:
            if rec.date_start and rec.date:
                if rec.date < rec.date_start:
                    raise ValidationError(
                        _('Expiration date should be grater then Start Date!'))

    @api.constrains('rent', 'deposit')
    def check_rent_positive(self):
        """
        This is a constraint method used to check the from date smaller than
        the Exiration date.
        @param self : object pointer
        """
        for rec in self:
            if rec.rent < 0:
                raise ValidationError(
                    _('Rent amount should be positive.'))
            if rec.deposit < 0:
                raise ValidationError(
                    _('Deposit amount should be positive.'))

    @api.model_create_multi
    def create(self, vals_list):
        """Assign tenancy sequence to name (and code). Property/units are booked via Book only."""
        seq = self.env['ir.sequence']
        for vals in vals_list:
            if vals.get('name', '/') in (False, '/', 'New'):
                number = seq.next_by_code('property.tenancy') or '/'
                vals['name'] = number
                vals['code'] = number
            elif not vals.get('code') or vals.get('code') in (False, '/'):
                vals['code'] = vals['name']
        return super().create(vals_list)

    def write(self, vals):
        """
        This Method is used to overrides orm write method,
        to change state and tenant of related property.
        @param self: The object pointer
        @param vals: dictionary of fields value.
        """
        rec = super().write(vals)
        for tenancy_rec in self:
            if tenancy_rec.resident_type == 'tenant_tenancy' and vals.get('state') in ['open', 'close']:
                state_dict = {
                    'open': {'current_tenant_id': tenancy_rec.tenant_id.id, 'property_state': 'normal'},
                    'close': {'property_state': 'draft', 'current_tenant_id': False}
                    }
                leased = tenancy_rec._get_tenancy_property()
                if leased:
                    leased.write(state_dict.get(vals.get('state')))
        return rec

    def unlink(self):
        """
        Overrides orm unlink method,
        @param self: The object pointer
        @return: True/False.
        """
        analytic_line_obj = self.env['account.analytic.line']
        rent_schedule_obj = self.env['tenancy.rent.schedule']
        for tenancy_rec in self:
            if tenancy_rec.state not in ('draft', 'cancelled'):
                state_description_values = {
                    elem[0]: elem[1] for elem in
                    self._fields['state']._description_selection(self.env)}
                raise UserError(_(
                    'You cannot delete a tenancy record which '
                    'is in "%s" state.') % (
                    state_description_values.get(tenancy_rec.state),))
            analytic_line_rec = analytic_line_obj.search(
                [('account_id', '=', tenancy_rec.id)])
            if analytic_line_rec and analytic_line_rec.ids:
                analytic_line_rec.unlink()
            rent_ids = rent_schedule_obj.search(
                [('tenancy_id', '=', tenancy_rec.id)])
            if any(rent.move_check for rent in rent_ids):
                raise ValidationError(
                    _('You cannot delete Tenancy record, if any related Rent \
                    Schedule entries are in posted.'))
            else:
                rent_ids.unlink()
            if tenancy_rec.property_id.property_manager and \
                    tenancy_rec.property_id.property_manager.id:
                releted_user = tenancy_rec.property_id.property_manager.id
                new_ids = self.env['res.users'].search(
                    [('partner_id', '=', releted_user)])
                if releted_user and new_ids and new_ids.ids:
                    new_ids.write(
                        {'tenant_ids': [(3, tenancy_rec.tenant_id.id)]})
            leased = tenancy_rec._get_tenancy_property()
            if leased:
                still_active = self.search_count([
                    ('id', '!=', tenancy_rec.id),
                    ('resident_type', '=', 'tenant_tenancy'),
                    ('state', 'not in', ('cancelled', 'close')),
                    '|',
                    ('unit_id', '=', leased.id),
                    ('property_id', '=', leased.id),
                ])
                if not still_active:
                    leased.write({'property_state': 'draft', 'current_tenant_id': False})
        return super().unlink()
    
    @api.depends('invoice_id.payment_state')
    def compute_amount_return(self):
        """
        Compute deposit_return as True if invoice is in_payment or paid
        """
        for record in self:
            record.deposit_return = record.invoice_id.payment_state in ('in_payment', 'paid')


    # @api.depends('amount_return')
    # @api.depends('invoice_id', 'invoice_id.payment_state')
    # def compute_amount_return(self):
    #     """
    #     When you change Deposit field value, this method will change
    #     amount_fee_paid field value accordingly.
    #     @param self: The object pointer
    #     """
    #     self.deposit_return = False
    #     for data in self:
    #         if data.invoice_id.payment_state == ['in_payment', 'paid']:
    #             data.deposit_return = True

    @api.onchange('property_id')
    def onchange_date_start(self):
        """
        Copy Rent Type from Parent Property when property changes.
        Start Date must not clear / overwrite Rent Type.
        """
        if self.property_id and self.property_id.rent_type_id:
            self.rent_type_id = self.property_id.rent_type_id
            # self.rent = self.property_id.ground_rent or False

    def _validate_deposit_receive_amount(self):
        """Shared checks for deposit receive (payment or invoice)."""
        self.ensure_one()
        if self.deposit == 0.00:
            raise ValidationError(_('Please Enter Deposit amount.'))
        if self.deposit < 0.00:
            raise ValidationError(_('The deposit amount must be strictly positive.'))
        if not self.tenant_id or not self.tenant_id.parent_id:
            raise ValidationError(_('Please set the tenant contact before receiving the deposit.'))

    def _get_property_insurance_account(self):
        """Insurance Account (liability) from leased Unit, else parent Property."""
        self.ensure_one()
        leased = self._get_tenancy_property()
        if leased and leased.insurance_account_id:
            return leased.insurance_account_id
        if leased and leased.parent_property_id and leased.parent_property_id.insurance_account_id:
            return leased.parent_property_id.insurance_account_id
        return self.env['account.account']

    def _get_deposit_receive_income_account(self):
        """Deposit insurance liability: Property/Unit only (no longer on Tenant)."""
        self.ensure_one()
        insurance_account = self._get_property_insurance_account()
        if not insurance_account:
            raise ValidationError(
                _('Please configure the Insurance Account on the Property/Unit.')
            )
        return insurance_account

    def _get_property_receivable_account(self):
        """Account Receivable from leased Unit, else parent Property."""
        self.ensure_one()
        leased = self._get_tenancy_property()
        if leased and leased.receivable_account_id:
            return leased.receivable_account_id
        if leased and leased.parent_property_id and leased.parent_property_id.receivable_account_id:
            return leased.parent_property_id.receivable_account_id
        return self.env['account.account']

    def _get_tenant_receivable_account(self):
        """Account Receivable from tenant partner."""
        self.ensure_one()
        if self.tenant_id and self.tenant_id.property_account_receivable_id:
            return self.tenant_id.property_account_receivable_id
        partner = self.tenant_id.parent_id if self.tenant_id else False
        if partner and partner.property_account_receivable_id:
            return partner.property_account_receivable_id
        return self.env['account.account']

    def _get_tenancy_receivable_account(self):
        """General AR: Unit → Property → Tenant."""
        self.ensure_one()
        return (
            self._get_property_receivable_account()
            or self._get_tenant_receivable_account()
        )

    def _get_property_receivable_insurance_account(self):
        """Receivable Insurance from leased Unit, else parent Property."""
        self.ensure_one()
        leased = self._get_tenancy_property()
        if leased and leased.receivable_insurance_id:
            return leased.receivable_insurance_id
        if leased and leased.parent_property_id and leased.parent_property_id.receivable_insurance_id:
            return leased.parent_property_id.receivable_insurance_id
        return self.env['account.account']

    def _get_deposit_receivable_account(self):
        """Deposit invoice AR: Receivable Insurance on Unit/Property, then settings."""
        self.ensure_one()
        account = self._get_property_receivable_insurance_account()
        if not account:
            account = self.env['res.config.settings']._get_deposit_receivable_account()
        if not account:
            raise ValidationError(_(
                'Please configure Receivable Insurance on the Property/Unit, '
                'or the Deposit Receivable Account in '
                'Property Management → Configuration → Settings.'
            ))
        return account

    def _apply_deposit_receive_invoice_receivable_account(self, invoice):
        """Put all receivable lines on Deposit Receivable and drop leftover zero installments."""
        self.ensure_one()
        deposit_account = self._get_deposit_receivable_account()
        skip_ctx = {
            'check_company': False,
            'skip_invoice_sync': True,
            'mm_skip_deposit_line_sync': True,
            'check_move_validity': False,
        }

        def _is_receivable_line(line):
            return line.display_type == 'payment_term' or (
                line.account_id and line.account_id.account_type == 'asset_receivable'
            )

        receivable_lines = invoice.line_ids.filtered(_is_receivable_line)
        if receivable_lines:
            receivable_lines.with_context(**skip_ctx).write({
                'account_id': deposit_account.id,
            })

        valued = invoice.line_ids.filtered(
            lambda l: _is_receivable_line(l) and not invoice.currency_id.is_zero(l.balance)
        )
        leftover = invoice.line_ids.filtered(
            lambda l: _is_receivable_line(l)
            and invoice.currency_id.is_zero(l.balance)
            and invoice.currency_id.is_zero(l.amount_currency)
        )
        if leftover and valued:
            leftover.with_context(dynamic_unlink=True, **skip_ctx).unlink()

    def button_receive(self):
        """
        This button method is used to open the related
        account payment form view.
        @param self: The object pointer
        @return: Dictionary of values.
        """
        
        self.ensure_one()  # Ensure the method is called on a single record.
        if self.acc_pay_dep_rec_id:  # Check if an invoice already exists.
            return {
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'account.payment',
                'res_id': self.acc_pay_dep_rec_id.id,
                'target': 'current',
                'context': self.env.context,
            }
        
        context = dict[Any, Any](self._context) or {}
        payment_id = False
        acc_pay_form = self.env.ref(
            'account.view_account_payment_form')

        account_jrnl_obj = self.env['account.journal'].search(
            [('type', '=', 'bank')], limit=1)

        payment_obj = self.env['account.payment']
        payment_method_id = self.env.ref(
            'account.account_payment_method_manual_in')

        context.update({'close_after_process': True})
        for tenancy_rec in self:
            tenancy_rec._validate_deposit_receive_amount()
            vals = {
                'partner_id': tenancy_rec.tenant_id.parent_id.id,
                'partner_type': 'customer',
                'journal_id': account_jrnl_obj.id,
                'payment_type': 'inbound',
                'memo': 'Deposit Received',
                'tenancy_id': tenancy_rec.id,
                'amount': tenancy_rec.deposit,
                'property_id': tenancy_rec.property_id.id,
                'payment_method_id': payment_method_id.id,
                'is_deposit_receive': True,
                'company_id': tenancy_rec.company_id.id,
            }
            payment_id = payment_obj.with_context(context).create(vals)
            tenancy_rec.acc_pay_dep_rec_id = payment_id.id
            # tenancy_rec.deposit_received = True
        return {
            'view_mode': 'form',
            'view_id': acc_pay_form.id,
            'res_id': payment_id and payment_id.id,
            'res_model': 'account.payment',
            'type': 'ir.actions.act_window',
            'target': 'current',
            'domain': '[]',
            'context': context,
        }

    def _prepare_deposit_receive_invoice_lines(self):
        """Invoice lines for deposit / insurance receive (single-property default)."""
        self.ensure_one()
        insurance_account = self._get_deposit_receive_income_account()
        inv_line_values = {
            'name': _('Deposit Received') or '',
            'quantity': 1,
            'price_unit': self.deposit or 0.00,
            'account_id': insurance_account.id,
        }
        distribution = self._get_unit_analytic_distribution()
        if distribution:
            inv_line_values['analytic_distribution'] = distribution
        return [(0, 0, inv_line_values)]

    def _deposit_receive_invoice_extra_values(self):
        """Hook for multi-property snapshot fields on the deposit invoice."""
        self.ensure_one()
        return {}

    def button_receive_invoice(self):
        """Create a customer invoice to receive the tenancy deposit (alternative to payment)."""
        self.ensure_one()
        if self.acc_inv_dep_rec_id:
            return self.action_open_deposit_receive_invoice()

        self._validate_deposit_receive_amount()
        invoice_date = fields.Date.context_today(self)

        leased = self._get_tenancy_property()
        inv_values = {
            'move_type': 'out_invoice',
            'partner_id': self.tenant_id.parent_id.id,
            'property_id': leased.id if leased else False,
            'tenancy_id': self.id,
            'new_tenancy_id': self.id,
            'company_id': self.company_id.id,
            'invoice_date': invoice_date,
            'invoice_date_due': invoice_date,
            'invoice_payment_term_id': False,
            'ref': _('Deposit Received'),
            'invoice_line_ids': self._prepare_deposit_receive_invoice_lines(),
            'is_deposit_receive': True,
        }
        inv_values.update(self._deposit_receive_invoice_extra_values())

        invoice = self.env['account.move'].with_context(
            mm_skip_deposit_line_sync=True,
        ).create(inv_values)
        self._apply_deposit_receive_invoice_receivable_account(invoice)
        self.acc_inv_dep_rec_id = invoice.id

        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'account.move',
            'res_id': invoice.id,
            'target': 'current',
            'context': self.env.context,
        }

    def action_open_deposit_receive_payment(self):
        self.ensure_one()
        if not self.acc_pay_dep_rec_id:
            raise ValidationError(_('No deposit receive payment has been created yet.'))
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'account.payment',
            'res_id': self.acc_pay_dep_rec_id.id,
            'target': 'current',
        }

    def action_open_deposit_receive_invoice(self):
        self.ensure_one()
        if not self.acc_inv_dep_rec_id:
            raise ValidationError(_('No deposit receive invoice has been created yet.'))
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'account.move',
            'res_id': self.acc_inv_dep_rec_id.id,
            'target': 'current',
        }
    
    def button_return(self):
        """
        This method creates a supplier invoice for returning deposit amount,
        but prevents the creation of multiple invoices for the same record.
        -----------------------------------------------------------
        @param self: The object pointer
        """
        self.ensure_one()  # Ensure the method is called on a single record.
        if self.invoice_id:  # Check if an invoice already exists.
            return {
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'account.move',
                'res_id': self.invoice_id.id,
                'target': 'current',
                'context': self.env.context,
            }

        account_jrnl_obj = self.env['account.journal'].search(
            [('type', '=', 'purchase')], limit=1)
        invoice_obj = self.env['account.move']
        wiz_form_id = self.env.ref('account.view_move_form').id

        inv_line_values = {
            'name': _('Deposit Return') or "",
            'quantity': 1,
            'account_id': self._get_deposit_receive_income_account().id,
            # 'account_id': self.property_id.expense_account_id.id or False,
            'price_unit': self.deposit or 0.00,
        }
        distribution = self._get_unit_analytic_distribution()
        if distribution:
            inv_line_values['analytic_distribution'] = distribution

        if self.multi_prop:
            for data in self.prop_ids:
                if data.property_id and data.property_id.income_acc_id:
                    for account in data.property_id.income_acc_id:
                        account_id = account.id
                    inv_line_values.update({'account_id': account_id})

        leased = self._get_tenancy_property()
        inv_values = {
            'move_type': 'in_invoice',
            'property_id': leased.id if leased else False,
            'partner_id': self.tenant_id.parent_id.id or False,
            'invoice_line_ids': [(0, 0, inv_line_values)],
            'invoice_date': fields.Date.context_today(self) or False,
            'new_tenancy_id': self.id,
            'journal_id': account_jrnl_obj.id if account_jrnl_obj else False,
            'company_id': self.company_id.id,

        }

        acc_id = invoice_obj.create(inv_values)
        self.write({'invoice_id': acc_id.id})

        return {
            'view_id': wiz_form_id,
            'view_mode': 'form',
            'res_model': 'account.move',
            'res_id': self.invoice_id.id,
            'type': 'ir.actions.act_window',
            'target': 'current',
            'context': self.env.context,
        }
        

    def button_open_recived(self):
        wiz_form_id = self.env.ref('account.view_move_form').id
        return {
            'view_id': wiz_form_id,
            'view_mode': 'form',
            'res_model': 'account.move',
            'res_id': self.invoice_id.id,
            'type': 'ir.actions.act_window',
            'target': 'current',
            'context': self._context,
        }

    def button_book(self):
        """
        This button method is used to Change Tenancy state to book.
        @param self: The object pointer
        """
        for tenancy_rec in self:
            leased = tenancy_rec._get_tenancy_property()
            if leased:
                draft_same = self.search([
                    ('resident_type', '=', 'tenant_tenancy'),
                    ('state', '=', 'draft'),
                    '|',
                    ('unit_id', '=', leased.id),
                    ('property_id', '=', leased.id),
                ])
                if len(draft_same) > 1:
                    raise UserError(_(
                        'You cannot book a tenancy record which '
                        'is found in "%s" state.') % (
                        tenancy_rec.state))
            if tenancy_rec.tenant_id and leased:
                leased.write({
                    'current_tenant_id': tenancy_rec.tenant_id.id,
                    'property_state': 'book',
                })
        return self.write({'state': 'book'})

    def button_start(self):
        """
        This button method is used to Change Tenancy state to Open.
        @param self: The object pointer
        """
        user_obj = self.env['res.users']
        for current_rec in self:
            if current_rec.resident_type == 'tenant_tenancy':
                if current_rec.property_id.property_manager and \
                        current_rec.property_id.property_manager.id:
                    releted_user = current_rec.property_id.property_manager.id
                    new_ids = user_obj.search(
                        [('partner_id', '=', releted_user)])
                    if releted_user and new_ids and new_ids.ids:
                        new_ids.write(
                            {'tenant_ids': [(4, current_rec.tenant_id.id)]})
        return self.write({'state': 'open', 'rent_entry_chck': False})
    


    def button_close(self):
        """
        This button method is used to Change Tenancy state to close.
        @param self: The object pointer
        """
        for rec in self:
            rec.write({'state': 'close'})

    def button_set_to_draft(self):
        """
        This button method is used to Change Tenancy state to close.
        @param self: The object pointer
        """
        for rec in self:
            rec.write({
                'state': 'draft',
                'rent_schedule_ids': [(2, rec.rent_schedule_ids.ids)]})

    def button_set_to_renew(self):
        """
        This Method is used to open Tenancy renew wizard.
        @param self: The object pointer
        @return: Dictionary of values.
        """
        self.ensure_one()
        rent_schedule_obj = self.env['tenancy.rent.schedule']
        for tenancy_brw in self:
            if rent_schedule_obj.search(
                [('tenancy_id', '=', tenancy_brw.id),
                 ('move_check', '=', False)]):
                raise ValidationError(
                    _('In order to Renew a Tenancy, Please make all '
                      'related Rent Schedule entries posted.'))
        return {
            'name': _('Tenancy Renew Wizard'),
            'res_model': 'renew.tenancy',
            'type': 'ir.actions.act_window',
            'view_id': False,
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_start_date': self.date}
        }

    @api.model
    def cron_property_states_changed(self):
        """
        This Method is called by Scheduler for change property state
        according to tenancy state.
        @param self: The object pointer
        """
        current_date = fields.Date.context_today(self)
        tncy_rec = self.search([('date_start', '<=', current_date),
                                ('date', '>=', current_date),
                                ('state', '=', 'open'),
                                ('is_property', '=', True)])
        for tncy_data in tncy_rec:
            if tncy_data.property_id and tncy_data.property_id.id:
                tncy_data.property_id.write(
                    {'property_state': 'normal', 'color': 7})
        return True

    # @api.model
    # def cron_property_tenancy(self):
    #     """
    #     This Method is called by Scheduler to send email
    #     to tenant as a reminder for rent payment.
    #     @param self: The object pointer
    #     """
    #     due_date = fields.Date.context_today(self) + relativedelta(days=7)
    #     tncy_ids = self.search(
    #         [('resident_type', '=', 'tenant_tenancy'), ('state', '=', 'open')])
    #     rent_schedule_obj = self.env['tenancy.rent.schedule']
    #     model_data_id = self.env.ref(
    #         'property_management.property_email_template')
    #     for tncy_data in tncy_ids:
    #         tncy_rent_ids = rent_schedule_obj.search(
    #             [('tenancy_id', '=', tncy_data.id),
    #              ('start_date', '=', due_date)])
    #         for tenancy in tncy_rent_ids:
    #             model_data_id.send_mail(
    #                 tenancy.id, force_send=True, raise_exception=False)
    #     return True

    # def create_rent_schedule(self):
    #     """
    #     This button method is used to create rent schedule Lines.
    #     @param self: The object pointer
    #     """
    #     rent_obj = self.env['tenancy.rent.schedule']
    #     for tenancy_rec in self:
    #         if tenancy_rec.rent_type_id.renttype == 'Weekly':
    #             d1 = tenancy_rec.date_start
    #             d2 = tenancy_rec.date
    #             interval = int(tenancy_rec.rent_type_id.name)
    #             if d2 < d1:
    #                 raise ValidationError(
    #                     _('End date must be greater than start date.'))
    #             wek_diff = (d2 - d1)
    #             wek_tot1 = (wek_diff.days) / (interval * 7)
    #             wek_tot = (wek_diff.days) % (interval * 7)
    #             if wek_diff.days == 0:
    #                 wek_tot = 1
    #             if wek_tot1 > 0:
    #                 for wek_rec in range(int(wek_tot1)):
    #                     rent_obj.create(
    #                         {'start_date': d1,
    #                          'amount': tenancy_rec.rent * interval or 0.0,
    #                         #  'property_id': tenancy_rec.property_id
    #                         #     and tenancy_rec.property_id.id or False,
    #                         #  'tenancy_id': tenancy_rec.id,
    #                         #  'currency_id': tenancy_rec.currency_id.id
    #                         #     or False,
    #                         #  'rel_tenant_id': tenancy_rec.tenant_id.id
    #                         'property_id': tenancy_rec.property_id.id if tenancy_rec.property_id else False,
    #                          'tenancy_id': tenancy_rec.id,
    #                          'currency_id': tenancy_rec.currency_id.id if tenancy_rec.currency_id else False,
    #                          'rel_tenant_id': tenancy_rec.tenant_id.id if tenancy_rec.tenant_id else False,
    #                          })
    #                     d1 = d1 + relativedelta(days=(7 * interval))
    #             if wek_tot > 0:
    #                 one_day_rent = 0.0
    #                 if tenancy_rec.rent:
    #                     one_day_rent = (tenancy_rec.rent) / (7 * interval)
    #                 rent_obj.create(
    #                     {'start_date': d1.strftime(
    #                         DEFAULT_SERVER_DATE_FORMAT),
    #                      'amount': (one_day_rent * (wek_tot)) or 0.0,
    #                     #  'property_id': tenancy_rec.property_id
    #                     #     and tenancy_rec.property_id.id or False,
    #                     #  'tenancy_id': tenancy_rec.id,
    #                     #  'currency_id': tenancy_rec.currency_id.id or False,
    #                     #  'rel_tenant_id': tenancy_rec.tenant_id.id
    #                     'property_id': tenancy_rec.property_id.id if tenancy_rec.property_id else False,
    #                     'tenancy_id': tenancy_rec.id,
    #                     'currency_id': tenancy_rec.currency_id.id if tenancy_rec.currency_id else False,
    #                     'rel_tenant_id': tenancy_rec.tenant_id.id if tenancy_rec.tenant_id else False,
    #                      })
    #         elif tenancy_rec.rent_type_id.renttype != 'Weekly':
    #             if tenancy_rec.rent_type_id.renttype == 'Monthly':
    #                 interval = int(tenancy_rec.rent_type_id.name)
    #             if tenancy_rec.rent_type_id.renttype == 'Yearly':
    #                 interval = int(tenancy_rec.rent_type_id.name) * 12
    #             d1 = tenancy_rec.date_start
    #             d2 = tenancy_rec.date
    #             diff = abs((d1.year - d2.year) * 12 + (d1.month - d2.month))
    #             tot_rec = diff / interval
    #             tot_rec2 = diff % interval
    #             if abs(d1.month - d2.month) >= 0 and d1.day < d2.day:
    #                 tot_rec2 += 1
    #             if diff == 0:
    #                 tot_rec2 = 1
    #             if tot_rec > 0:
    #                 for rec in range(int(tot_rec)):
    #                     rent_obj.create(
    #                         {'start_date': d1,
    #                          'amount': tenancy_rec.rent * interval or 0.0,
    #                          'property_id': tenancy_rec.property_id.id if tenancy_rec.property_id else False,
    #                          'tenancy_id': tenancy_rec.id,
    #                          'currency_id': tenancy_rec.currency_id.id if tenancy_rec.currency_id else False,
    #                          'rel_tenant_id': tenancy_rec.tenant_id.id if tenancy_rec.tenant_id else False,
    #                          })
    #                     d1 = d1 + relativedelta(months=interval, day=tenancy_rec.date_start.day)
    #             if tot_rec2 > 0:
    #                 rent_obj.create({
    #                     'start_date': d1,
    #                     'amount': tenancy_rec.rent * interval or 0.0,
    #                     'property_id': tenancy_rec.property_id.id if tenancy_rec.property_id else False,
    #                     'tenancy_id': tenancy_rec.id,
    #                     'currency_id': tenancy_rec.currency_id.id if tenancy_rec.currency_id else False,
    #                     'rel_tenant_id': tenancy_rec.tenant_id.id if tenancy_rec.tenant_id else False,
    #                 })
    #                 # rent_obj.create({
    #                 #     'start_date': d1,
    #                 #     'amount': tenancy_rec.rent * tot_rec2 or 0.0,
    #                 #     'property_id': tenancy_rec.property_id
    #                 #     and tenancy_rec.property_id.id or False,
    #                 #     'tenancy_id': tenancy_rec.id,
    #                 #     'currency_id': tenancy_rec.currency_id.id or False,
    #                 #     'rel_tenant_id': tenancy_rec.tenant_id.id
    #                 # })
    #         return tenancy_rec.write({'rent_entry_chck': True})
    

    
    @api.model
    def _property_days_rent_amount(self, monthly_rent, duration_days):
        """Pro-rate monthly tenancy rent over a short daily period (rent / 30 × days)."""
        if not monthly_rent or not duration_days:
            return 0.0
        return (monthly_rent / 30.0) * duration_days

    def create_rent_schedule(self):
        """
        This button method is used to create rent schedule Lines.
        Duration Unit = Days → a single schedule line for the whole period.
        """
        rent_obj = self.env['tenancy.rent.schedule']
        for tenancy_rec in self:
            # Determine the starting date based on 'schedule_start_from'
            d1 = tenancy_rec.chosen_date if tenancy_rec.schedule_start_from == 'chosen_date' else tenancy_rec.date_start
            d2 = tenancy_rec.date

            if not d1 or not d2:
                raise ValidationError(_('Please set Start Date and Expiration Date before creating the schedule.'))
            if d2 < d1:
                raise ValidationError(_('End date must be greater than start date.'))

            leased = tenancy_rec._get_tenancy_property()
            property_id = leased.id if leased else (tenancy_rec.property_id.id if tenancy_rec.property_id else False)
            common = {
                'property_id': property_id,
                'tenancy_id': tenancy_rec.id,
                'currency_id': tenancy_rec.currency_id.id if tenancy_rec.currency_id else False,
                'rel_tenant_id': tenancy_rec.tenant_id.id if tenancy_rec.tenant_id else False,
            }

            # Days rent type: one schedule line only (Weekly keeps weekly lines)
            renttype = tenancy_rec.rent_type_id.renttype if tenancy_rec.rent_type_id else False
            if renttype == 'Days' or (not renttype and (tenancy_rec.duration_unit or 'years') == 'days'):
                duration_days = tenancy_rec.duration or max((d2 - d1).days + 1, 0)
                rent_obj.create({
                    **common,
                    'start_date': d1,
                    'amount': self._property_days_rent_amount(
                        tenancy_rec.rent, duration_days,
                    ),
                })
                tenancy_rec.write({'rent_entry_chck': True})
                continue

            if not tenancy_rec.rent_type_id:
                raise ValidationError(_('Please set Rent Type before creating the schedule.'))

            if tenancy_rec.rent_type_id.renttype == 'Weekly':
                interval = int(tenancy_rec.rent_type_id.name)
                wek_diff = (d2 - d1)
                wek_tot1 = (wek_diff.days) / (interval * 7)
                wek_tot = (wek_diff.days) % (interval * 7)

                if wek_diff.days == 0:
                    wek_tot = 1
                if wek_tot1 > 0:
                    for wek_rec in range(int(wek_tot1)):
                        rent_obj.create({
                            **common,
                            'start_date': d1,
                            'amount': tenancy_rec.rent * interval or 0.0,
                        })
                        # Move to the next schedule date based on the current start
                        d1 = d1 + relativedelta(days=(7 * interval))
                if wek_tot > 0:
                    one_day_rent = 0.0
                    if tenancy_rec.rent:
                        one_day_rent = tenancy_rec.rent / (7 * interval)
                    rent_obj.create({
                        **common,
                        'start_date': d1,
                        'amount': (one_day_rent * wek_tot) or 0.0,
                    })

            elif tenancy_rec.rent_type_id.renttype != 'Weekly':
                renttype = tenancy_rec.rent_type_id.renttype
                if renttype in ('Monthly', 'Yearly'):
                    # Rent type interval is contract length; schedule is one line per month.
                    step_months = 1
                    line_amount = tenancy_rec.rent or 0.0
                else:
                    step_months = 1
                    line_amount = tenancy_rec.rent or 0.0

                diff = abs((d1.year - d2.year) * 12 + (d1.month - d2.month))
                tot_rec = diff // step_months
                tot_rec2 = diff % step_months

                if abs(d1.month - d2.month) >= 0 and d1.day < d2.day:
                    tot_rec2 += 1
                if diff == 0:
                    tot_rec2 = 1

                if tot_rec > 0:
                    for _rec in range(int(tot_rec)):
                        rent_obj.create({
                            **common,
                            'start_date': d1,
                            'amount': line_amount,
                        })
                        d1 = d1 + relativedelta(months=step_months, day=d1.day)
                if tot_rec2 > 0:
                    partial_amount = line_amount
                    rent_obj.create({
                        **common,
                        'start_date': d1,
                        'amount': partial_amount,
                    })

            tenancy_rec.write({'rent_entry_chck': True})

    @api.model
    def _renewal_reminder_domain(self):
        """Tenancies that belong on the Tenancy Renewal Reminder list.

        Includes Renewal/In Progress near expiry, and Expired (so they can be renewed).
        """
        today = fields.Date.context_today(self)
        month_end = today + relativedelta(months=1)
        return [
            ('state', 'in', ('open', 'pending', 'expired')),
            '|',
            '&', ('date', '>=', today), ('date', '<=', month_end),
            ('date', '<', today),
        ]

    @api.model
    def _sync_renewal_reminder_states(self):
        """Near expiry → Renewal; past expiry without renewal → Expired (still on reminder)."""
        today = fields.Date.context_today(self)
        on_reminder = self.search(self._renewal_reminder_domain())
        on_reminder.filtered(lambda t: t.state == 'open').write({'state': 'pending'})
        self.search([
            ('state', 'in', ('open', 'pending')),
            ('date', '<', today),
        ]).write({'state': 'expired'})

    @api.model
    def _cron_sync_renewal_reminder_states(self):
        self._sync_renewal_reminder_states()

    def _tenancy_has_posted_rent_invoices(self):
        """Posted customer invoices linked to this tenancy (schedule or direct on move)."""
        self.ensure_one()
        if any(
            schedule.invoice_id and schedule.invoice_id.state == 'posted'
            for schedule in self.rent_schedule_ids
        ):
            return True
        return bool(self.env['account.move'].search_count([
            ('tenancy_id', '=', self.id),
            ('state', '=', 'posted'),
            ('move_type', 'in', ('out_invoice', 'out_refund')),
        ]))

    @api.depends(
        'tenancy_cancelled', 'state',
        'rent_schedule_ids.invoice_id.state',
    )
    def _compute_show_cancel_tenancy_btn(self):
        """Hide cancel once any posted rent invoice exists on the tenancy."""
        for tenancy in self:
            if tenancy.tenancy_cancelled or tenancy.state in ('cancelled', 'close'):
                tenancy.show_cancel_tenancy_btn = False
                continue
            tenancy.show_cancel_tenancy_btn = not tenancy._tenancy_has_posted_rent_invoices()

    def button_cancel_tenancy(self):
        """
        This button method is used to Change Tenancy state to Cancelled.
        @param self: The object pointer
        """
        for record in self:
            if not record.show_cancel_tenancy_btn:
                raise ValidationError(_(
                    'You cannot cancel this tenancy while a posted rent invoice '
                    'exists on the rent schedule.'
                ))
            record.write(
                {'state': 'cancelled', 'tenancy_cancelled': True})
            leased = record._get_tenancy_property()
            if leased:
                still_active = self.search_count([
                    ('id', '!=', record.id),
                    ('resident_type', '=', 'tenant_tenancy'),
                    ('state', 'not in', ('cancelled', 'close')),
                    '|',
                    ('unit_id', '=', leased.id),
                    ('property_id', '=', leased.id),
                ])
                if not still_active:
                    leased.write({
                        'property_state': 'draft',
                        'current_tenant_id': False,
                    })
            rent_ids = self.env['tenancy.rent.schedule'].search(
                [('tenancy_id', '=', record.id),
                 ('paid', '=', False),
                 ('move_check', '=', False)])
            for value in rent_ids:
                value.write({'is_readonly': True})
        return True
