# -*- coding: utf-8 -*-
{
    'name': 'Property Intercompany Journal Entries',
    'version': '20.0.1.1.2',
    'category': 'Accounting/Accounting',
    'summary': 'Configurable journal entries in other companies when property invoices post',
    'depends': ['account', 'property_management'],
    'data': [
        'security/ir.access.csv',
        'views/res_partner_views.xml',
        'views/property_intercompany_scheme_views.xml',
        'views/property_intercompany_setup_views.xml',
        'views/property_intercompany_link_views.xml',
        'views/account_move_views.xml',
        'views/account_payment_views.xml',
        'views/property_tenancy_views.xml',
        'views/menu.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}