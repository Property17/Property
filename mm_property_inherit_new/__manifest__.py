# -*- coding: utf-8 -*-
{
    'name': 'mm_property_inherit_new',
    'version': '20.0.1.4.16',
    'sequence': 1,
    'depends': ['base', 'property_management', 'account_asset', 'account', 'analytic','report_xlsx','account_reports'],
    'data': [
        'data/data2.xml',
        'data/cron.xml',
        'data/general_ledger_custom.xml',
        'security/ir.access.csv',
        'views/res_company_views.xml',
        'views/property.xml',
        'views/property_custom.xml',
        'views/contract_template.xml',
        'views/contract.xml',
        'reports/contract_report.xml',
        'reports/tenancy_expiry_wiz.xml',
        'reports/tenancy_exp_report_tem.xml',
        'reports/property_available_report_wiz.xml',
        'reports/property_available_tem.xml',
        # 'reports/invoice_report.xml',
        'reports/net_balance_tenants_wiz.xml',
        'reports/net_balance_tenants_report_tem.xml',
        'reports/property_with_contracts_report_wiz.xml',
        'reports/property_with_contracts_report_tem.xml',
        'views/discount.xml',
        'views/services_type.xml',        
    ],
    
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': True,
    'auto_install': False,
# test

}
