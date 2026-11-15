# See LICENSE file for full copyright and licensing details

from odoo import fields, models, tools


class InvestmentAnalysisReport(models.Model):
    _name = "investment.analysis.report"
    _description = 'Investment Analysis Report'
    _auto = False

    active = fields.Boolean('Active')
    parent_property_id = fields.Many2one('account.asset', 'Parent Property')
    type_id = fields.Many2one('property.type', 'Property Type')
    date = fields.Date('Purchase Date')
    purchase_price = fields.Float('Purchase Price')
    roi = fields.Float('ROI')
    name = fields.Char('Property Name')

    def init(self):
        tools.drop_view_if_exists(self.env.cr, 'investment_analysis_report')
        self.env.cr.execute(
            """CREATE or REPLACE VIEW investment_analysis_report as
            SELECT id, name, active, type_id, parent_property_id, original_value, date, 
            roi FROM account_asset""")
