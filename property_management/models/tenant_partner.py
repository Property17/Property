# See LICENSE file for full copyright and licensing details
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class TenantPartner(models.Model):
    _name = "tenant.partner"
    _description = 'Tenant Partner'
    _inherits = {'res.partner': 'parent_id'}
    _inherit = ['mail.thread', 'mail.activity.mixin']

    doc_name = fields.Char(
        string='Filename')
    id_attachment = fields.Binary(
        string='Identity Proof')
    tenancy_ids = fields.One2many(
        comodel_name='account.analytic.account',
        inverse_name='tenant_id',
        string='Tenancy Details',
        help='Tenancy Details')
    parent_id = fields.Many2one(
        comodel_name='res.partner',
        string='Partner',
        required=True,
        index=True,
        ondelete='cascade',
        delegate=True)
    tenant_ids = fields.Many2many(
        comodel_name='tenant.partner',
        relation='agent_tenant_rel',
        column1='agent_id',
        column2='tenant_id',
        string='Tenant Details',)
    tenancy_insurance_id = fields.Many2one(
        comodel_name='account.account',
        string='Insurance Account',
        help='Insurance Account of Property.')
    
    # @api.model
    # def create(self, vals):
    #     record = super(TenantPartner, self).create(vals)        
    #     if record.tenancy_insurance_id:
    #         record.parent_id.tenancy_insurance_id = record.tenancy_insurance_id
    #     return record
    
    # @api.model
    # def write(self, vals):
    #     result = super(TenantPartner, self).write(vals)        
    #     if 'tenancy_insurance_id' in vals:
    #         for record in self:
    #             if record.tenancy_insurance_id:
    #                 record.parent_id.tenancy_insurance_id = record.tenancy_insurance_id
    #     return result


    # TODOTODOTODOTODOTODOTODOTODOTODOTODOTODOTODOTODOTODOTODOTODOTODO
    # domain=[('customer', '=', True), ('agent', '=', False)])

    @api.model_create_multi
    def create(self, vals_list):
        """Create tenants and matching portal users (Odoo 20 multi-create)."""
        records = super().create(vals_list)
        Users = self.env['res.users'].sudo()
        portal_group = self.env.ref('base.group_portal')
        for tenant, vals in zip(records, vals_list):
            login = (vals.get('email') or tenant.email or '').strip()
            if not login:
                continue
            # Skip if a user already exists for this login or partner
            existing = Users.search([
                '|',
                ('login', '=', login),
                ('partner_id', '=', tenant.parent_id.id),
            ], limit=1)
            if existing:
                if not existing.tenant_id:
                    existing.tenant_id = tenant.id
                continue
            company = tenant.company_id or self.env.company
            password = company.default_password or login
            Users.create({
                'login': login,
                'name': vals.get('name') or tenant.name,
                'password': password,
                'tenant_id': tenant.id,
                'partner_id': tenant.parent_id.id,
                'company_id': company.id,
                'group_ids': [(6, 0, [portal_group.id])],
            })
        return records

    @api.model
    def default_get(self, fields_list):
        context = dict(self._context or {})
        res = super().default_get(fields_list)
        if context.get('tenant'):
            res['tenant'] = context['tenant']
        res['customer_rank'] = 1
        return res

    def unlink(self):
        Users = self.env['res.users']
        running_tenant = self.env['account.analytic.account'].search(
            [('tenant_id', 'in', self.ids)])
        if running_tenant:
            raise UserError(
                _('You cannot delete tenant while there are active tenant tenancy.'))
        for tenant_rec in self:
            if tenant_rec.parent_id:
                Users.search([('partner_id', '=', tenant_rec.parent_id.id)]).unlink()
        return super().unlink()

    def action_view_tenant_invoices(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("account.action_move_out_invoice_type")
        action['domain'] = [
            ('move_type', 'in', ('out_invoice', 'out_refund')),
            ('partner_id', 'child_of', self.parent_id.id),
        ]
        action['context'] = {'default_move_type':'out_invoice', 'move_type':'out_invoice', 'journal_type': 'sale', 'search_default_open': 1}
        return action
