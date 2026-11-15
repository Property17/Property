# Part of Odoo. See LICENSE file for full copyright and licensing details.

import logging
import json
import hashlib, base64, hmac
import math
from odoo import http, fields
from odoo.http import request
import requests
import re
from odoo.exceptions import AccessError
from werkzeug.exceptions import abort
from werkzeug.exceptions import BadRequest
from odoo.exceptions import UserError
_logger = logging.getLogger(__name__)


country_data = {
}

class MyfatoorahController(http.Controller):

    def __init__(self, *args, **kwargs):
        super(MyfatoorahController, self).__init__(*args, **kwargs)
        self.country_data = self._fetch_countries_data()

    def _mf_exchange_list_text(self, provider):
        """GET /v2/GetCurrenciesExchangeList using this provider's token (per-company)."""
        country = provider.myfatoorah_country
        state = "enabled" if provider.is_live else ("test" if provider.is_published else "disabled")
        api_key = provider.myfatoorah_token
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + api_key}
        if state == 'enabled':
            base_api_url = self.country_data[country]['v2']
        else:
            base_api_url = self.country_data[country]['testv2']
        url = f"{base_api_url}/v2/GetCurrenciesExchangeList"
        response = requests.get(url, headers=headers)
        return response.text

    def _fetch_countries_data(self):
        url = "https://portal.myfatoorah.com/Files/API/mf-config.json"
        countries_response = requests.get(url, headers={"Content-Type":"application/json"})

        if countries_response.status_code == 200:
            try:
                countries_data = json.loads(countries_response.text)
                return countries_data
            except json.JSONDecodeError as e:
                _logger.error("Error decoding JSON response: %s", e)
        else:
            _logger.error("Error fetching countries data. Status code: %d", countries_response.status_code)
        #Return default values if request is empty or not working
        return {
            "KWT": {
                "portal": "https://portal.myfatoorah.com",
                "v1": "https://apikw.myfatoorah.com",
                "v2": "https://api.myfatoorah.com",
                "testPortal": "https://demo.myfatoorah.com",
                "testv1": "https://apidemo.myfatoorah.com",
                "testv2": "https://apitest.myfatoorah.com",
                "countryNameAr": "الكويت",
                "countryNameEn": "Kuwait"
            },
            "SAU": {
                "portal": "https://sa.myfatoorah.com",
                "v1": "https://apisa.myfatoorah.com",
                "v2": "https://api-sa.myfatoorah.com",
                "testPortal": "https://demo.myfatoorah.com",
                "testv1": "https://apidemo.myfatoorah.com",
                "testv2": "https://apitest.myfatoorah.com",
                "countryNameAr": "السعودية",
                "countryNameEn": "Saudi Arabia"
            },
            "ARE": {
                "portal": "https://portal.myfatoorah.com",
                "v1": "https://apiae.myfatoorah.com",
                "v2": "https://api.myfatoorah.com",
                "testPortal": "https://demo.myfatoorah.com",
                "testv1": "https://apidemo.myfatoorah.com",
                "testv2": "https://apitest.myfatoorah.com",
                "countryNameAr": "الإمارات العربية المتحدة",
                "countryNameEn": "United Arab Emirates"
            },
            "QAT": {
                "portal": "https://qa.myfatoorah.com",
                "v1": "https://apiqa.myfatoorah.com",
                "v2": "https://api-qa.myfatoorah.com",
                "testPortal": "https://demo.myfatoorah.com",
                "testv1": "https://apidemo.myfatoorah.com",
                "testv2": "https://apitest.myfatoorah.com",
                "countryNameAr": "قطر",
                "countryNameEn": "Qatar"
            },
            "BHR": {
                "portal": "https://portal.myfatoorah.com",
                "v1": "https://apibh.myfatoorah.com",
                "v2": "https://api.myfatoorah.com",
                "testPortal": "https://demo.myfatoorah.com",
                "testv1": "https://apidemo.myfatoorah.com",
                "testv2": "https://apitest.myfatoorah.com",
                "countryNameAr": "البحرين",
                "countryNameEn": "Bahrain"
            },
            "OMN": {
                "portal": "https://portal.myfatoorah.com",
                "v1": "https://apiom.myfatoorah.com",
                "v2": "https://api.myfatoorah.com",
                "testPortal": "https://demo.myfatoorah.com",
                "testv1": "https://apidemo.myfatoorah.com",
                "testv2": "https://apitest.myfatoorah.com",
                "countryNameAr": "عمان",
                "countryNameEn": "Oman"
            },
            "JOD": {
                "portal": "https://portal.myfatoorah.com",
                "v1": "https://apijo.myfatoorah.com",
                "v2": "https://api.myfatoorah.com",
                "testPortal": "https://demo.myfatoorah.com",
                "testv1": "https://apidemo.myfatoorah.com",
                "testv2": "https://apitest.myfatoorah.com",
                "countryNameAr": "اﻷردن",
                "countryNameEn": "Jordan"
            },
            "EGY": {
                "portal": "https://portal.myfatoorah.com",
                "v1": "https://apieg.myfatoorah.com",
                "v2": "https://api.myfatoorah.com",
                "testPortal": "https://demo.myfatoorah.com",
                "testv1": "https://apidemo.myfatoorah.com",
                "testv2": "https://apitest.myfatoorah.com",
                "countryNameAr": "مصر",
                "countryNameEn": "Egypt"
            }
        }

    @http.route("/invoice_link/myfatoorah/callback", type='http', auth='public', methods=['GET', 'POST'])
    def invoice_link_myfatoorah_return_url(self, **data):
        _logger.info("Received Myfatoorah return data:\n%s", data)
        request.env['payment.transaction']._handle_notification_data('myfatoorah', data)
        return request.redirect('/payment/status')

    @http.route("/invoice_link/myfatoorah/process", type='http', auth='public', methods=['GET', 'POST'])
    def invoice_link_myfatoorah_loading_page(self, **kw):
        odoo_base_url = request.httprequest.host_url
        payment_id = kw.get('paymentId')
        callback_url = f"{odoo_base_url}/invoice_link/myfatoorah/callback?paymentId={payment_id}"

        html_code = """
        <html lang="en-US">
            <head>
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <style>
                    body {
                        font-family: sans-serif;
                    }
                    .loader {
                      border: 13px solid #f3f3f3;
                      border-radius: 50%;
                      border-top: 13px solid #3498db;
                      width: 50px;
                      height: 50px;
                      -webkit-animation: spin 2s linear infinite; /* Safari */
                      animation: spin 2s linear infinite;
                    }

                    /* Safari */
                    @-webkit-keyframes spin {
                      0% { -webkit-transform: rotate(0deg); }
                      100% { -webkit-transform: rotate(360deg); }
                    }

                    @keyframes spin {
                      0% { transform: rotate(0deg); }
                      100% { transform: rotate(360deg); }
                    }
                </style>
            </head>
            <body>
                <center style="margin:10%">
                    Please wait while your transaction <b>{payment_id}</b> is processing...
                    <br/><br/>Please do not refresh or close the window
                    <br/><br/>
                    Callback url: {callback_url}
                    <div class="loader"></div>
                </center>
                <script>window.location = "{callback_url}";</script>
            </body>
        </html>
        """.replace("{payment_id}", payment_id).replace("{callback_url}", callback_url)


        # Return the HTML code as the response
        return html_code

    @http.route(
        "/invoice_link/myfatoorah/webhook",
        type='http',
        auth='public',
        methods=['POST'],
        csrf=False,
        website=False,
    )
    def invoice_link_myfatoorah_webhook(self, **data):
        """Receive MyFatoorah server-to-server notifications (raw JSON POST, not JSON-RPC)."""
        req = http.request.httprequest
        mf_signature = req.headers.get('MyFatoorah-Signature') or req.headers.get('myfatoorah-signature')
        if not mf_signature:
            _logger.warning("MyFatoorah webhook rejected: missing signature header")
            return request.make_response('Missing signature', status=401)

        body = req.data
        if not body:
            _logger.warning("MyFatoorah webhook rejected: empty body")
            return request.make_response('Empty body', status=400)
        try:
            input_data = json.loads(body)
        except (ValueError, TypeError):
            _logger.warning("MyFatoorah webhook rejected: invalid JSON")
            return request.make_response('Invalid JSON', status=400)

        event_type = input_data.get('EventType')
        if event_type is None and isinstance(input_data.get('Event'), dict):
            event_type = input_data['Event'].get('Code')
        if not input_data.get('Data') or event_type != 1:
            _logger.info(
                "MyFatoorah webhook ignored (not payment status): EventType=%s Event=%s",
                input_data.get('EventType'),
                input_data.get('Event'),
            )
            return request.make_response('Ignored', status=200)

        providers = request.env['payment.provider'].sudo().search([
            ('code', '=', 'myfatoorah'),
            ('myfatoorah_webhook', '!=', False),
        ])
        if not providers:
            _logger.error("MyFatoorah webhook rejected: no provider with webhook secret configured in Odoo")
            return request.make_response('Provider not configured', status=500)

        matched_provider = None
        for provider in providers:
            secret_key = (provider.myfatoorah_webhook or '').strip()
            if secret_key and self.is_signature_valid(input_data, secret_key, mf_signature):
                matched_provider = provider
                break
        if not matched_provider:
            _logger.warning(
                "MyFatoorah webhook rejected: signature mismatch (checked %s provider(s))",
                len(providers),
            )
            return request.make_response('Invalid signature', status=403)

        payment_id = self._myfatoorah_payment_id_from_payload(input_data)
        _logger.info(
            "MyFatoorah webhook accepted (provider=%s, paymentId=%s)",
            matched_provider.display_name,
            payment_id,
        )
        request.env['payment.transaction'].sudo()._handle_notification_data('myfatoorah', input_data)
        return request.make_response('OK', status=200)

    @staticmethod
    def _myfatoorah_payment_id_from_payload(payload):
        """Extract PaymentId from V1 (flat Data) or V2 (nested Transaction) webhook payloads."""
        data = payload.get('Data') or {}
        if not isinstance(data, dict):
            return payload.get('paymentId')
        payment_id = data.get('PaymentId')
        transaction = data.get('Transaction')
        if not payment_id and isinstance(transaction, dict):
            payment_id = transaction.get('PaymentId')
        return payment_id or payload.get('paymentId')

    @staticmethod
    def is_signature_valid(json_data, secret_key, mf_signature):
        data = json_data.get('Data') or {}
        if isinstance(data, dict) and (
            isinstance(data.get('Transaction'), dict) or isinstance(data.get('Invoice'), dict)
        ):
            return MyfatoorahController._is_signature_valid_v2(data, secret_key, mf_signature)
        return MyfatoorahController._is_signature_valid_v1(json_data, secret_key, mf_signature)

    @staticmethod
    def _is_signature_valid_v1(json_data, secret_key, mf_signature):
        """V1 signing: sorted flat Data keys (TransactionsStatusChanged)."""
        data = dict(json_data.get('Data') or {})
        if json_data.get('Event') == 'RefundStatusChanged':
            data.pop('GatewayReference', None)
        ordered_array = sorted(data.keys(), key=lambda x: x.lower())
        ordered_string = ",".join(
            f"{key}={data[key] if data[key] is not None else ''}" for key in ordered_array
        )
        result = hmac.new(
            secret_key.encode('utf-8'), ordered_string.encode('utf-8'), hashlib.sha256
        ).digest()
        hash_result = base64.b64encode(result).decode('utf-8')
        return mf_signature == hash_result

    @staticmethod
    def _is_signature_valid_v2(data, secret_key, mf_signature):
        """V2 signing: Invoice.* and Transaction.* fields (Signing version v1 in portal)."""
        invoice = data.get('Invoice') or {}
        transaction = data.get('Transaction') or {}
        parts = [
            ('Invoice.Id', invoice.get('Id', '')),
            ('Invoice.Status', invoice.get('Status', '')),
            ('Transaction.Status', transaction.get('Status', '')),
            ('Transaction.PaymentId', transaction.get('PaymentId', '')),
            ('Invoice.ExternalIdentifier', invoice.get('ExternalIdentifier', '')),
        ]
        ordered_string = ','.join(f'{key}={value or ""}' for key, value in parts)
        result = hmac.new(
            secret_key.encode('utf-8'), ordered_string.encode('utf-8'), hashlib.sha256
        ).digest()
        hash_result = base64.b64encode(result).decode('utf-8')
        return mf_signature == hash_result

    @http.route("/payment/myfatoorah/initiate-session",  type='json', auth='public', methods=['GET', 'POST'], website=False)
    def myfatoorah_initiate_session(self, **data):
        params = {}
        if http.request.httprequest.data:
            try:
                request_data = json.loads(http.request.httprequest.data.decode('utf-8'))
                params = request_data.get('params') or {}
            except (ValueError, UnicodeDecodeError):
                pass
        company = self._mf_resolve_company_for_mf(request.env, params)
        provider = self._mf_myfatoorah_provider(request.env, company)
        if not provider:
            return {
                "response": {"IsSuccess": False, "Message": "MyFatoorah is not configured for this company."},
                "base_api_url": "",
            }
        api_key = provider.myfatoorah_token
        base_api_url = ''
        state = "enabled" if provider.is_live else ("test" if provider.is_published else "disabled")
        country = provider.myfatoorah_country

        if state == 'enabled':
            base_api_url = self.country_data[country]['v2']
        else:
            base_api_url = self.country_data[country]['testv2']
        url = f"{base_api_url}/v2/InitiateSession"
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + api_key}
        # payload = {
        #     "CustomerIdentifier": "123123"
        # }
        payload = {}
        response = requests.post(url, data=json.dumps(payload), headers=headers)
        dd = {
            "response": json.loads(response.text),
            "base_api_url": base_api_url,
        }
        return dd

    def _get_tenancy_id_from_request(self):
        """Extract tenancy_id from referer URL (tenancy_payment_link/tenant_partner/ID)."""
        referer = http.request.httprequest.referrer or ''
        match = re.search(r'tenancy_payment_link/tenant_partner/(\d+)', referer)
        return int(match.group(1)) if match else None

    @staticmethod
    def _mf_parse_id_list(value):
        if not value:
            return []
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (TypeError, ValueError):
                return []
        if not isinstance(value, list):
            return []
        return [int(x) for x in value if str(x).isdigit()]

    @staticmethod
    def _mf_parse_partial_amount(value):
        if value is None or value == '':
            return 0.0
        try:
            amount = float(value)
        except (TypeError, ValueError):
            return 0.0
        return amount if amount > 0 else 0.0

    def _mf_sorted_unpaid_payable_lines(self, tenancy):
        """Unpaid rent/service/deposit lines sorted earliest to latest (FIFO)."""
        lines = []
        unpaid_rent = tenancy.rent_schedule_ids.filtered(
            lambda rs: rs.move_check and not rs.paid and rs.invoice_id
        )
        for rs in unpaid_rent:
            inv = rs.invoice_id
            if not inv or inv.amount_residual <= 0 or inv.state != 'posted':
                continue
            lines.append({
                'sort_date': rs.start_date or inv.invoice_date or inv.invoice_date_due,
                'invoice': inv,
            })
        if 'service.rent' in request.env:
            service_rents = request.env['service.rent'].sudo().search([
                ('tenancy_id', '=', tenancy.id),
                ('posted', '=', True),
                ('paid', '=', False),
                ('move_id', '!=', False),
            ])
            for sr in service_rents:
                inv = sr.move_id
                if not inv or inv.amount_residual <= 0 or inv.state != 'posted':
                    continue
                lines.append({
                    'sort_date': sr.start_date or sr.date or inv.invoice_date or inv.invoice_date_due,
                    'invoice': inv,
                })
        deposit_invoices = self._mf_unpaid_deposit_invoices(tenancy, {})
        for inv in deposit_invoices:
            if inv.amount_residual <= 0 or inv.state != 'posted':
                continue
            lines.append({
                'sort_date': inv.invoice_date or inv.invoice_date_due,
                'invoice': inv,
            })
        lines.sort(key=lambda row: row['sort_date'] or fields.Date.today())
        return lines

    def _mf_total_unpaid_amount(self, tenancy):
        lines = self._mf_sorted_unpaid_payable_lines(tenancy)
        return sum(line['invoice'].amount_residual for line in lines)

    def _mf_fifo_invoices_for_partial_amount(self, tenancy, amount):
        lines = self._mf_sorted_unpaid_payable_lines(tenancy)
        if not lines:
            return request.env['account.move'].browse()
        selected = request.env['account.move'].browse()
        cumulative = 0.0
        for row in lines:
            selected |= row['invoice']
            cumulative += row['invoice'].amount_residual
            if cumulative >= amount:
                break
        return selected.filtered(lambda inv: inv.state == 'posted' and inv.amount_residual > 0)

    def _mf_unpaid_deposit_invoices(self, tenancy, params):
        """Deposit receive invoices due (aligned with property_payment_link)."""
        if hasattr(tenancy, '_payment_link_get_unpaid_deposit_invoices'):
            deposit_invoices = tenancy._payment_link_get_unpaid_deposit_invoices()
        else:
            deposit_invoices = request.env['account.move'].sudo().browse()
            if 'acc_inv_dep_rec_id' in tenancy._fields and tenancy.acc_inv_dep_rec_id:
                deposit_invoices |= tenancy.acc_inv_dep_rec_id
            deposit_invoices = deposit_invoices.filtered(
                lambda inv: inv.state == 'posted' and inv.amount_residual > 0
            )
        deposit_ids = self._mf_parse_id_list(params.get('selected_deposit_invoice_ids'))
        if deposit_ids:
            deposit_invoices = deposit_invoices.filtered(lambda inv: inv.id in deposit_ids)
        return deposit_invoices

    def _mf_tenancy_payable_invoices(self, tenancy, params):
        """Resolve rent + service + deposit invoices for MyFatoorah (property_payment_link)."""
        unpaid_rent = tenancy.rent_schedule_ids.filtered(
            lambda rs: rs.move_check and not rs.paid and rs.invoice_id
        )
        rent_ids = self._mf_parse_id_list(params.get('selected_rent_schedule_ids'))
        if rent_ids:
            unpaid_rent = unpaid_rent.filtered(lambda rs: rs.id in rent_ids)

        service_rents = request.env['service.rent']
        if 'service.rent' in request.env:
            service_rents = request.env['service.rent'].sudo().search([
                ('tenancy_id', '=', tenancy.id),
                ('posted', '=', True),
                ('paid', '=', False),
                ('move_id', '!=', False),
            ])
            service_ids = self._mf_parse_id_list(params.get('selected_service_rent_ids'))
            if service_ids:
                service_rents = service_rents.filtered(lambda sr: sr.id in service_ids)

        invoices = unpaid_rent.mapped('invoice_id')
        if service_rents:
            invoices |= service_rents.mapped('move_id')
        invoices |= self._mf_unpaid_deposit_invoices(tenancy, params)
        return invoices.filtered(
            lambda inv: inv.state == 'posted' and inv.amount_residual > 0
        )

    def _mf_myfatoorah_provider(self, env, company):
        """Pick MyFatoorah provider for this company, then shared (no company), then any."""
        Provider = env['payment.provider'].sudo()
        state_ok = ('state', 'in', ('enabled', 'test'))
        if company:
            prov = Provider.search([
                ('code', '=', 'myfatoorah'),
                state_ok,
                ('company_id', '=', company.id),
            ], limit=1)
            if prov:
                return prov
        prov = Provider.search([
            ('code', '=', 'myfatoorah'),
            state_ok,
            ('company_id', '=', False),
        ], limit=1)
        if prov:
            return prov
        return Provider.search([('code', '=', 'myfatoorah'), state_ok], limit=1)

    def _mf_resolve_company_for_mf(self, env, params):
        """Infer Odoo company for MyFatoorah API token (same rules as amount resolution)."""
        if params.get('invoice_id'):
            invoice = env['account.move'].sudo().browse(int(params['invoice_id']))
            if invoice.exists():
                return invoice.company_id
        tenancy_id = params.get('tenancy_id')
        if tenancy_id is None:
            tid = self._get_tenancy_id_from_request()
            if tid:
                tenancy_id = tid
        if tenancy_id:
            tenancy = env['account.analytic.account'].sudo().browse(int(tenancy_id))
            if tenancy.exists():
                invoices = self._mf_tenancy_payable_invoices(tenancy, params)
                if invoices:
                    return invoices[0].company_id
                return tenancy.company_id
        tx_id = request.session.get('__payment_monitored_tx_id__')
        if tx_id:
            tx = env['payment.transaction'].sudo().browse(tx_id)
            if tx.exists():
                return tx.company_id
        order_id = request.session.get('sale_order_id')
        if order_id:
            order = env['sale.order'].sudo().browse(order_id)
            if order.exists():
                return order.company_id
        website = getattr(request, 'website', None)
        if website and website.company_id:
            return website.company_id
        return env.company

    @http.route("/payment/myfatoorah/initiate-payment",  type='json', auth='public', methods=['GET', 'POST'], website=True)
    def myfatoorah_initiate_payment(self, **data):
        try:
            request_data = json.loads(http.request.httprequest.data.decode('utf-8'))
            params = request_data.get('params') or {}
            amount = None
            currency_iso = None

            # 1. Invoice id (single invoice payment link)
            if params.get('invoice_id'):
                invoice = request.env['account.move'].sudo().search([
                    ('id', '=', int(params['invoice_id']))
                ], limit=1)
                if invoice:
                    amount = invoice.amount_total
                    currency_iso = invoice.currency_id.name
                else:
                    return {"success": False, "message": "Invalid Invoice id"}

            # 2. Tenancy id (property_payment_link - tenancy payment)
            elif params.get('tenancy_id') or self._get_tenancy_id_from_request():
                tenancy_id = params.get('tenancy_id') or self._get_tenancy_id_from_request()
                tenancy = request.env['account.analytic.account'].sudo().search([
                    ('id', '=', int(tenancy_id))
                ], limit=1)
                if tenancy:
                    partial_amount = self._mf_parse_partial_amount(params.get('partial_payment_amount'))
                    allow_partial = getattr(tenancy, 'allow_partial_payment', False)
                    if allow_partial and partial_amount:
                        total_due = self._mf_total_unpaid_amount(tenancy)
                        if partial_amount > total_due:
                            return {
                                "success": False,
                                "message": "Payment amount cannot exceed total due.",
                            }
                        invoices = self._mf_fifo_invoices_for_partial_amount(tenancy, partial_amount)
                        if not invoices:
                            return {"success": False, "message": "No unpaid invoices found for this tenancy"}
                        amount = partial_amount
                        currency_iso = invoices[0].currency_id.name
                    else:
                        invoices = self._mf_tenancy_payable_invoices(tenancy, params)
                        if invoices:
                            amount = sum(inv.amount_residual for inv in invoices)
                            currency_iso = invoices[0].currency_id.name
                        else:
                            return {"success": False, "message": "No unpaid invoices found for this tenancy"}
                else:
                    return {"success": False, "message": "Invalid tenancy"}

            # 3. Transaction in session
            elif request.session.get('__payment_monitored_tx_id__'):
                tx_id = request.session['__payment_monitored_tx_id__']
                transaction = request.env['payment.transaction'].sudo().search([
                    ('id', '=', tx_id), ('state', '=', 'draft')
                ], limit=1)
                if transaction:
                    amount = transaction.amount
                    currency_iso = transaction.currency_id.name

            # 4. Sale order in session
            if amount is None and currency_iso is None:
                order_id = request.session.get('sale_order_id')
                if order_id:
                    order = request.env['sale.order'].sudo().search([
                        ('id', '=', order_id)
                    ], limit=1)
                    if order:
                        amount = order.amount_total
                        currency_iso = order.currency_id.name

            if amount is None or currency_iso is None:
                return {
                    "success": False,
                    "message": "Invalid order details, please try again"
                }

            company = self._mf_resolve_company_for_mf(request.env, params)
            provider = self._mf_myfatoorah_provider(request.env, company)
            if not provider:
                return {"success": False, "message": "MyFatoorah is not configured for this company."}
            api_key = provider.myfatoorah_token
            state = "enabled" if provider.is_live else ("test" if provider.is_published else "disabled")
            country = provider.myfatoorah_country

            if state == 'enabled':
                base_api_url = self.country_data[country]['v2']
            else:
                base_api_url = self.country_data[country]['testv2']


            url = f"{base_api_url}/v2/InitiatePayment"
            headers = {"Content-Type": "application/json", "Authorization": "Bearer " + api_key}
            payload = {
                "InvoiceAmount" : amount,
                "CurrencyIso"   : currency_iso
            }
            mf_response = requests.post(url, data=json.dumps(payload), headers=headers)
            gateways = json.loads(mf_response.text)


            # Get currency rates with the same merchant token as InitiatePayment
            currency_rates = self._mf_exchange_list_text(provider)
            rates = json.loads(currency_rates)
            currency_rate = self.get_one_currency_rate(currency_iso, rates)

            #Add total amount to loop
            mf_gateways = gateways['Data']['PaymentMethods']
            checkoutGateways = {'all': [], 'cards': [], 'form': [], 'ap': [], 'gp': []}
            for gateway in mf_gateways:
                gateway['GatewayTotalAmount'] = self.get_payment_total_amount(gateway, rates, currency_rate)
                if gateway['PaymentMethodCode'] == "gp":
                    checkoutGateways['gp'] = gateway
                    checkoutGateways['all'].append(gateway)
                elif gateway['PaymentMethodCode'] == "ap":
                    checkoutGateways['ap'] = gateway
                    checkoutGateways['all'].append(gateway)
                else:
                    if gateway['IsEmbeddedSupported']:
                        checkoutGateways['form'].append(gateway)
                    elif not gateway['IsDirectPayment']:
                        checkoutGateways['cards'].append(gateway)
                    checkoutGateways['all'].append(gateway)

            response = {
                "success" : True,
                "mf_response" : gateways,
                "currency_code" : currency_iso,
                "country_code" : provider.myfatoorah_country,
                "state" : state,
                "amount" : amount,
                "checkout_gateways" : checkoutGateways,
                "provider_id": provider.id,
                "company_id": company.id,
            }

            return response
        except AccessError:
            return "Access denied"

    @http.route("/payment/myfatoorah/execute-payment", type='json', auth='public', methods=['POST'], website=False)
    def myfatoorah_execute_payment(self, **kw):
        request_data = json.loads(http.request.httprequest.data.decode('utf-8'))
        params = request_data.get('params')
        if params is not None and 'SessionId' in params:
            session_id = params['SessionId']
        else:
            session_id = None

        if params is not None and 'PaymentMethodId' in params:
            payment_method_id = params['PaymentMethodId']
        else:
            payment_method_id = None

        if not session_id and not payment_method_id:
            return {
                "success" : False,
                "status_code" : 422,
                "message" : "Session id and payment method id cannot be empty"
            }

        # for key,value in request.session.items():
        #     _logger.info("Myfatoorah key: %s value: %s ", key, value)

        tarnsaction_id = request.session.get('__payment_monitored_tx_id__')
        if not tarnsaction_id:
            return {
                "success": False,
                "status_code": 422,
                "message": "No payment transaction in session.",
            }
        transaction = request.env['payment.transaction'].sudo().search([
            ('id', '=', tarnsaction_id),
            ('state', '=', 'draft'),
        ], limit=1)
        if not transaction:
            return {
                "status_code": 422,
                "message": "Invalid Transaction",
            }
        # MyFatoorah limits CustomerReference to 50 chars; use transaction id (see payment_transaction).
        customer_reference = transaction._myfatoorah_customer_reference()

        customer = transaction.partner_id
        customer_data = {}
        if customer:

            phone = customer.phone if customer.phone else None
            if phone:
                phone = re.sub(r'[^\d]', '', phone)

            customer_data = {
                "id": customer.id,
                "name": customer.name,
                "email": customer.email,
                "phone": phone,
                "reference": customer.ref if customer.ref else None
            }

        odoo_base_url = request.httprequest.host_url

        if transaction.provider_id and transaction.provider_id.code == 'myfatoorah':
            provider = transaction.provider_id.sudo()
        else:
            provider = self._mf_myfatoorah_provider(request.env, transaction.company_id)
        if not provider:
            return {
                "success": False,
                "status_code": 422,
                "message": "No MyFatoorah provider for this transaction's company.",
            }
        api_key = provider.myfatoorah_token
        base_api_url = ''
        state = "enabled" if provider.is_live else ("test" if provider.is_published else "disabled")
        country = provider.myfatoorah_country

        if state == 'enabled':
            base_api_url = self.country_data[country]['v2']
        else:
            base_api_url = self.country_data[country]['testv2']

        url = f"{base_api_url}/v2/ExecutePayment"
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + api_key}

        store_currency = transaction.currency_id.name
        amount =  transaction.amount

        payload = {
            "InvoiceValue": amount,
            "DisplayCurrencyIso" : store_currency,
            "CallBackUrl": f"{odoo_base_url}/invoice_link/myfatoorah/process",
            "ErrorUrl": f"{odoo_base_url}/invoice_link/myfatoorah/process",
            "CustomerReference" : customer_reference,
            "CustomerName": customer_data.get('name') if customer_data.get('name') else None,
            "CustomerEmail": 'lucille.pearlku@gmail.com',
            # "CustomerMobile": customer_data['phone'],
            "CustomerMobile": customer_data.get('phone'),
            "SourceInfo" : "Oddo 17 - MyFatoorah"
        }

        if session_id:
            payload['SessionId'] = session_id
        elif payment_method_id:
            payload['PaymentMethodId'] = payment_method_id
        else:
            return {
                "success" : False,
                "status_code" : 422,
                "message" : "Invalid Payload"
            }

        _logger.info("Myfatoorah payload:\n%s", payload)

        response = requests.post(url, json=payload, headers=headers)

        # Try to store provider reference (InvoiceId) on the transaction for traceability
        try:
            resp_json = response.json()
        except ValueError:
            resp_json = {}
        invoice_id = None
        if isinstance(resp_json, dict):
            data_section = resp_json.get('Data') or {}
            invoice_id = data_section.get('InvoiceId')
        if transaction and invoice_id:
            # Store MyFatoorah invoice id on the payment transaction (Provider Reference field)
            transaction.sudo().write({'provider_reference': invoice_id})

        return {
            "success" : True,
            "status_code" : 200,
            "message" : "success",
            "data" : response.text
        }

    @http.route("/payment/myfatoorah/get-currency-rates",  type='json', auth='public', methods=['GET', 'POST'], website=False)
    def get_currency_exchange_rates(self, **kw):
        params = {}
        if http.request.httprequest.data:
            try:
                request_data = json.loads(http.request.httprequest.data.decode('utf-8'))
                params = request_data.get('params') or {}
            except (ValueError, UnicodeDecodeError):
                pass
        company = self._mf_resolve_company_for_mf(request.env, params)
        provider = self._mf_myfatoorah_provider(request.env, company)
        if not provider:
            return json.dumps({"IsSuccess": False, "Message": "MyFatoorah is not configured for this company."})
        return self._mf_exchange_list_text(provider)

    @http.route("/payment/myfatoorah/get-one_currency_rate",  type='json', auth='public', methods=['GET', 'POST'], website=False)
    def get_one_currency_rate(self, displayCurrencyIso, allRates):
        for rate in allRates:
            if rate['Text'] == displayCurrencyIso:
                return float(rate['Value'])

    @http.route("/payment/myfatoorah/get-payment_total_amount",  type='json', auth='public', methods=['GET', 'POST'], website=False)
    def get_payment_total_amount(self, paymentMethod, allRates, currencyRate):
        if paymentMethod['PaymentCurrencyIso'] == paymentMethod['CurrencyIso']:
            return math.ceil(math.trunc(paymentMethod['TotalAmount'] * 1000) / 10) / 100
        #baseTotalAmount = math.trunc(paymentMethod['TotalAmount'] / currencyRate * 100) / 100
        dueAmount = round(paymentMethod['TotalAmount'] / currencyRate, 3)
        baseTotalAmount = math.ceil(math.trunc(paymentMethod['TotalAmount'] / currencyRate * 1000) / 10) / 100
        paymentCurrencyRate = self.get_one_currency_rate(paymentMethod['PaymentCurrencyIso'], allRates)
        if paymentCurrencyRate != 1:
            return math.ceil(baseTotalAmount * paymentCurrencyRate * 100) / 100
        return baseTotalAmount

    @http.route("/payment/myfatoorah/get-currency-iso",  type='json', auth='public', methods=['GET', 'POST'], website=False)
    def myfatoorah_currency_currency_iso(self, currency_id=None):
        if not currency_id:
            return {"error": "No currency ID provided"}
        currency = request.env['res.currency'].sudo().browse(currency_id)
        if currency.exists():
            return {"iso_code": currency.name}
        return {"error": "Currency not found"}