# See LICENSE file for full copyright and licensing details
from odoo import _, fields, models, api
from odoo.exceptions import UserError


class LandlordPartner(models.Model):
    _name = "landlord.partner"
    _description = 'Landlord Partner'
    _inherits = {'res.partner': 'parent_id'}
    _inherit = ['mail.thread', 'mail.activity.mixin']


    doc_name = fields.Char(
        string='Filename')
    id_attachment = fields.Binary(
        string='Identity Proof')
    owner_tenancy_ids = fields.One2many(
        comodel_name='account.analytic.account',
        inverse_name='property_owner_id',
        string='Landlord Details',
        help='Landlord Details')
    parent_id = fields.Many2one(
        comodel_name='res.partner',
        string='Partner',
        required=True,
        index=True,
        ondelete='cascade',
        delegate=True)

    @api.model_create_multi
    def create(self, vals_list):
        """Create landlords and matching portal users (Odoo 20 multi-create)."""
        records = super().create(vals_list)
        if not self.env.context.get('is_owner'):
            return records
        Users = self.env['res.users'].sudo()
        portal_group = self.env.ref('base.group_portal')
        for landlord, vals in zip(records, vals_list):
            login = (vals.get('email') or landlord.email or '').strip()
            if not login:
                continue
            existing = Users.search([
                '|',
                ('login', '=', login),
                ('partner_id', '=', landlord.parent_id.id),
            ], limit=1)
            if existing:
                continue
            company = landlord.company_id or self.env.company
            password = company.default_password or login
            Users.create({
                'login': login,
                'name': vals.get('name') or landlord.name,
                'password': password,
                'partner_id': landlord.parent_id.id,
                'company_id': company.id,
                'group_ids': [(6, 0, [portal_group.id])],
            })
        return records

    def unlink(self):
        running_landlord = self.env['account.analytic.account'].search(
            [('property_owner_id', 'in', self.ids)])
        if running_landlord:
            raise UserError(
                _('You cannot delete landlord while there are active landlord tenancy.'))
        return super().unlink()

    def _message_get_suggested_recipients(self):
        recipients = super(
            LandlordPartner, self)._message_get_suggested_recipients()
        for partner in self:
            if partner.parent_id:
                partner._message_add_suggested_recipient(
                    recipients, partner=partner.parent_id,
                    reason=_('Partner ''Profile'))
        return recipients


class ResPartner(models.Model):
    _inherit = "res.partner"

    is_owner = fields.Boolean(
        string='Is a Owner',
        help="Check this box if this contact is a landlord(owner).")
