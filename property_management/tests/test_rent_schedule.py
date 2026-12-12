# -*- coding: utf-8 -*-

from datetime import date

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'property_management')
class TestMonthlyRentSchedule(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rent_type_monthly_12 = cls.env['rent.type'].create({
            'name': '12',
            'renttype': 'Monthly',
            'sequence_in_view': 990,
        })
        cls.rent_type_days = cls.env['rent.type'].create({
            'name': '1',
            'renttype': 'Days',
            'sequence_in_view': 991,
        })
        cls.rent_type_yearly_1 = cls.env['rent.type'].create({
            'name': '1',
            'renttype': 'Yearly',
            'sequence_in_view': 992,
        })
        cls.property = cls.env['account.asset'].create({
            'name': 'Rent schedule test property',
            'is_property': True,
        })
        cls.tenant = cls.env['tenant.partner'].create({
            'name': 'Rent schedule test tenant',
            'tenant': True,
        })

    def test_monthly_twelve_month_contract_creates_twelve_lines(self):
        """Monthly (12) = 12-month lease → one schedule line per month (pre-upgrade behavior)."""
        tenancy = self.env['property.tenancy'].create({
            'name': 'Rent schedule monthly test',
            'property_id': self.property.id,
            'tenant_id': self.tenant.id,
            'rent': 500.0,
            'rent_type_id': self.rent_type_monthly_12.id,
            'date_start': date(2026, 12, 1),
            'resident_type': 'tenant_tenancy',
            'is_property': True,
        })
        self.assertEqual(tenancy.duration, 12)
        self.assertEqual(tenancy.date, date(2027, 11, 30))

        tenancy.create_rent_schedule()

        schedules = tenancy.rent_schedule_ids.sorted('start_date')
        self.assertEqual(len(schedules), 12)
        self.assertEqual(sum(schedules.mapped('amount')), 6000.0)
        self.assertTrue(all(line.amount == 500.0 for line in schedules))
        self.assertEqual(schedules[0].start_date, date(2026, 12, 1))
        self.assertEqual(schedules[-1].start_date, date(2027, 11, 1))

    def test_days_tenancy_one_prorated_schedule_line(self):
        tenancy = self.env['property.tenancy'].create({
            'name': 'Rent schedule days test',
            'property_id': self.property.id,
            'tenant_id': self.tenant.id,
            'rent': 500.0,
            'rent_type_id': self.rent_type_days.id,
            'date_start': date(2026, 12, 1),
            'duration': 10,
            'resident_type': 'tenant_tenancy',
            'is_property': True,
        })
        self.assertEqual(tenancy.date, date(2026, 12, 10))

        tenancy.create_rent_schedule()

        schedules = tenancy.rent_schedule_ids
        self.assertEqual(len(schedules), 1)
        self.assertAlmostEqual(schedules.amount, (500.0 / 30.0) * 10.0, places=2)

    def test_yearly_one_year_creates_twelve_monthly_lines(self):
        tenancy = self.env['property.tenancy'].create({
            'name': 'Rent schedule yearly test',
            'property_id': self.property.id,
            'tenant_id': self.tenant.id,
            'rent': 500.0,
            'rent_type_id': self.rent_type_yearly_1.id,
            'date_start': date(2026, 12, 1),
            'resident_type': 'tenant_tenancy',
            'is_property': True,
        })
        self.assertEqual(tenancy.duration, 1)
        self.assertEqual(tenancy.date, date(2027, 11, 30))

        tenancy.create_rent_schedule()

        schedules = tenancy.rent_schedule_ids.sorted('start_date')
        self.assertEqual(len(schedules), 12)
        self.assertEqual(sum(schedules.mapped('amount')), 6000.0)