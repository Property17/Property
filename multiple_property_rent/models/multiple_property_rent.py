# See LICENSE file for full copyright and licensing details

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class Recurring(models.Model):
    _name = 'property.rent'
    _description = 'Property Rent'

    property_id = fields.Many2one(
        comodel_name='account.asset',
        string='Property',
        copy=False,
        domain="[('is_property', '=', True), ('is_unit', '=', True), "
               "('parent_property_id', '=', parent.property_id), "
               "('property_state', '=', 'draft')]",
        help='Unit under the tenancy Parent Property.')
    ground = fields.Float(
        string='Ground Rent',
        copy=False,
        help='Rent of property')
    deposit = fields.Float(
        string='Amount Deposit',
        copy=False,
        help='Deposit amount for this property/unit.')
    tenancy_id = fields.Many2one(
        comodel_name='property.tenancy',
        string='Tenancy')
    move_id = fields.Many2one(comodel_name='account.move')

    @api.onchange('property_id')
    def ground_rent(self):
        """
        This method is used to get rent when select the property
        """
        val = 0.0
        if self.property_id:
            val = float(self.property_id.ground_rent)
        self.ground = val

    @api.constrains('property_id', 'tenancy_id')
    def _check_property(self):
        for rec in self:
            if rec.tenancy_id.multi_prop and not rec.property_id:
                raise ValidationError(_(
                    'You have to select property from properties tab.'))
            parent = rec.tenancy_id.property_id
            unit = rec.property_id
            if parent and unit and unit.parent_property_id != parent:
                raise ValidationError(_(
                    'Property "%(unit)s" must belong to Parent Property "%(parent)s".'
                ) % {
                    'unit': unit.display_name,
                    'parent': parent.display_name,
                })


class AccountAnalyticAccount(models.Model):
    _inherit = 'property.tenancy'

    @api.onchange('prop_ids', 'prop_ids.ground', 'prop_ids.deposit', 'multi_prop')
    def _total_prop_rent(self):
        """
        Sum Ground Rent → Tenancy Rent and Amount Deposit → Tenancy Deposit.
        """
        prop_val = self.property_id.ground_rent or 0.0
        for pro_record in self:
            if pro_record.multi_prop:
                pro_record.rent = sum(line.ground for line in pro_record.prop_ids) or 0.0
                pro_record.deposit = sum(line.deposit for line in pro_record.prop_ids) or 0.0
            else:
                pro_record.rent = prop_val

    prop_ids = fields.One2many(
        comodel_name='property.rent',
        inverse_name='tenancy_id',
        copy='False',
        string="Property Rent")

    multi_prop = fields.Boolean(
        string='Multiple Property',
        help="Check this box Multiple property.")
    
    multi_properitis = fields.Text(
        string='Properties',
        help="Multiple property.", compute="_compute_multi_properitis",
        store=True)
    
    # @api.depends('prop_ids')
    # def _compute_multi_properitis(self):
    #     for record in self:
    #         property_names = record.prop_ids.mapped('property_id.name')
    #         record.multi_properitis = ', '.join(property_names)
            
    @api.depends('prop_ids', 'prop_ids.property_id', 'property_id', 'unit_id', 'multi_prop')
    def _compute_multi_properitis(self):
        for record in self:
            if record.multi_prop:
                property_names = record.prop_ids.mapped('property_id.name')
                record.multi_properitis = ', '.join(filter(None, property_names))
            else:
                asset = record.unit_id or record.property_id
                record.multi_properitis = asset.name if asset else ''

    @api.depends(
        'unit_id', 'property_id',
        'multi_prop', 'prop_ids', 'prop_ids.property_id',
    )
    def _compute_searchpanel_asset_ids(self):
        """Include Properties-tab units so search panel clicks find multi tenancies."""
        for tenancy in self:
            assets = tenancy.property_id | tenancy.unit_id
            if tenancy.multi_prop:
                assets |= tenancy.prop_ids.mapped('property_id')
            tenancy.searchpanel_asset_ids = assets
 
    def button_book(self):
        """
        Extended button method to handle both single and multi-property bookings.
        """
        # Delegate to the original method for single-property scenarios
        if not self.multi_prop:
            return super(AccountAnalyticAccount, self).button_book()

        # Handle multi-property booking
        for property in self.prop_ids:
            tenant_tenancy_rec = self.env['property.tenancy'].search([('property_id', '=', property.property_id.id), ('state', '=', 'draft')])
            if tenant_tenancy_rec and len(tenant_tenancy_rec) > 1:
                raise ValidationError(_(
                    'You cannot book a tenancy multi record which '
                    'is found in "%s" state.') % (self.state))
            if self.tenant_id:
                property.property_id.write(
                    {'current_tenant_id': self.tenant_id.id,
                    'property_state': 'book'})
        self.write({'state': 'book'})

        return True

 
    # def button_book(self):
    #     """
    #     This button method is used to Change Tenancy state to book.
    #     @param self: The object pointer
    #     """
    #     res = super(AccountAnalyticAccount, self).button_book()
    #     if self.multi_prop:
    #         for property in self.prop_ids:
    #             tenant_tenancy_rec = self.env['account.analytic.account'].search(
    #                 [('property_id', '=', property.property_id.id), ('state', '=', 'draft')])
    #             if tenant_tenancy_rec and len(tenant_tenancy_rec) > 1:
    #                 raise ValidationError(_(
    #                     'You cannot book a tenancy multi record which '
    #                     'is found in "%s" state.') % (self.state))
    #             if self.tenant_id:
    #                 property.property_id.write(
    #                     {'current_tenant_id': self.tenant_id.id,
    #                      'property_state': 'book'})
    #             self.write({'state': 'book'})
    #     return res

    @api.model_create_multi
    def create(self, vals_list):
        """Book linked multi-properties when creating a multi-prop tenancy."""
        records = super().create(vals_list)
        Asset = self.env['account.asset']
        for record, vals in zip(records, vals_list):
            if not vals.get('multi_prop'):
                continue
            tenant_id = vals.get('tenant_id', False)
            for command in vals.get('prop_ids') or []:
                # O2M create command: (0, 0, {values})
                if command and command[0] == 0 and command[2]:
                    property_id = command[2].get('property_id')
                    if property_id:
                        Asset.browse(property_id).write({
                            'current_tenant_id': tenant_id,
                            'property_state': 'book',
                        })
        return records

    def button_start(self):
        """
        This button method is used to Change Tenancy state to Open.
        @param self: The object pointer
        """
        self.ensure_one()
        res = super(AccountAnalyticAccount, self).button_start()
        if self.multi_prop:
            for current_rec in self.prop_ids:
                if current_rec.property_id.property_manager and \
                        current_rec.property_id.property_manager.id:
                    releted_user = current_rec.property_id.property_manager.id
                    new_ids = self.env['res.users'].search(
                        [('partner_id', '=', releted_user)])
                    if releted_user and new_ids and new_ids.ids:
                        new_ids.write(
                            {'tenant_ids': [(4, self.tenant_id.id)]})
            self.write({'state': 'open', 'rent_entry_chck': False})
        return res

    def write(self, vals):
        """
        This Method is used to overrides orm write method,
        to change state and tenant of related property.
        @param self: The object pointer
        @param vals: dictionary of fields value.
        """
        rec = super(AccountAnalyticAccount, self).write(vals)
        for tenancy_rec in self:
            if tenancy_rec.multi_prop:
                for prop in tenancy_rec.prop_ids:
                    property_rec = prop.property_id
                    if vals.get('state') and vals.get('state') in ['open', 'close']:
                        state_dict = {
                            'open': {'current_tenant_id': tenancy_rec.tenant_id.id, 'property_state': 'normal'},
                            'close': {'property_state': 'draft', 'current_tenant_id': False}
                        }
                        property_rec.write(
                            state_dict.get(vals.get('state')))
        return rec

    @api.onchange('multi_prop')
    def onchange_multi_prop(self):
        """Keep Parent Property as the filter; clear Unit and multi lines as needed."""
        if self.multi_prop:
            self.unit_id = False
        else:
            self.prop_ids = [(5, 0, 0)]

    @api.onchange('property_id')
    def _onchange_parent_property_multi_lines(self):
        """Drop multi-property lines that are not under the selected Parent Property."""
        if not self.multi_prop or not self.property_id:
            return
        valid = self.prop_ids.filtered(
            lambda line: line.property_id.parent_property_id == self.property_id
        )
        if len(valid) != len(self.prop_ids):
            self.prop_ids = valid

    @api.constrains('multi_prop', 'prop_ids', 'property_id')
    def _check_property(self):
        for rec in self:
            if rec.multi_prop and not rec.property_id:
                raise ValidationError(_(
                    'Please set Parent Property before selecting multiple properties.'))
            if rec.multi_prop and not rec.prop_ids:
                raise ValidationError(_(
                    'You have to select property from properties tab.'))


class AccountAsset(models.Model):
    _inherit = 'account.asset'

    def _property_tenancy_domain(self):
        """Include multi-property tenancies that list this unit on the Properties tab."""
        self.ensure_one()
        return [
            ('resident_type', '=', 'tenant_tenancy'),
            '|', '|',
            ('unit_id', '=', self.id),
            ('property_id', '=', self.id),
            ('prop_ids.property_id', '=', self.id),
        ]


class AccountMove(models.Model):
    _inherit = "account.move"
    _description = "Account Entry"

    # asset_id = fields.Many2one(
    #     comodel_name='account.asset',
    #     help='Asset')
    prop_ids = fields.One2many(
        comodel_name='property.rent',
        inverse_name='move_id',
        copy='False',
        string="Property Rent")