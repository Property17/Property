# -*- coding: utf-8 -*-
"""Odoo 20 renamed ir.model.access -> ir.access.

A stale in-memory manifest may still reference ir.model.access.csv;
this stub keeps that path importable until the service is restarted.
"""
from odoo import models


class IrModelAccessCompat(models.Model):
    _name = 'ir.model.access'
    _inherit = 'ir.access'
    _description = 'Access (compat alias)'
