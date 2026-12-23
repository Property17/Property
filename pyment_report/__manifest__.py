# -*- coding: utf-8 -*-
{
    'name': "pyment_report",
    'author': "My Company",
    'website': "http://www.yourcompany.com",
    'category': 'Uncategorized',
    'version': '20.0.1.1.2',
    'depends': ['base', 'account', 'property_management', 'mm_property_inherit_new'],

    # always loaded
    'data': [
        'reports/payment_receipt_report.xml',
        # 'reports/invoice_report.xml',
        'reports/receipt_templates.xml',
        'reports/multi_invoice_report.xml',
        'reports/multi_deposite_report.xml',
        'reports/payment_deposite_report.xml',
        'reports/payment_deposite_report_portal.xml',
        'views/account_payment.xml',
        'views/account_move_views.xml',
    ],
}
