# See LICENSE file for full copyright and licensing details
import logging

import odoo
from odoo import http, SUPERUSER_ID, _
from odoo.http import request
from odoo.http.session import authenticate
from odoo.addons.web.controllers.home import CREDENTIAL_PARAMS, Home, SIGN_UP_REQUEST_PARAMS
from odoo.addons.web.controllers.utils import ensure_db, _get_login_redirect_url
from odoo.http.router import db_list

_logger = logging.getLogger(__name__)


class PropertyManagementLogin(Home):
    """Custom login controller for property management."""

    @http.route()
    def web_login(self, redirect=None, **kw):
        ensure_db()
        request.params['login_success'] = False
        if request.httprequest.method == 'GET' and redirect and request.session.uid:
            return request.redirect(redirect)

        if request.env.uid is None:
            if request.session.uid is None:
                request.env['ir.http']._auth_method_public({})
            else:
                request.update_env(user=request.session.uid)

        values = {k: v for k, v in request.params.items() if k in SIGN_UP_REQUEST_PARAMS}
        try:
            values['databases'] = db_list()
        except odoo.exceptions.AccessDenied:
            values['databases'] = None

        if request.httprequest.method == 'POST':
            try:
                credential = {
                    key: value
                    for key, value in request.params.items()
                    if key in CREDENTIAL_PARAMS and value
                }
                credential.setdefault('type', 'password')
                if request.env['res.users']._should_captcha_login(credential):
                    request.env['ir.http']._verify_request_recaptcha_token('login')
                auth_info = authenticate(request.session, request.env, credential)
                request.params['login_success'] = True
                uid = auth_info['uid']
                self._handle_property_cookies(uid)
                backend_user_ids = request.env.ref(
                    'property_website.group_property_website_backend'
                ).sudo().user_ids.ids
                if uid not in backend_user_ids and uid != SUPERUSER_ID:
                    return request.redirect('/')
                return request.redirect(self._login_redirect(uid, redirect=redirect))
            except odoo.exceptions.AccessDenied as e:
                if e.args == odoo.exceptions.AccessDenied().args:
                    values['error'] = _("Wrong login/password")
                else:
                    values['error'] = e.args[0]
        else:
            if request.params.get('error') == 'access':
                values['error'] = _(
                    'Only employees can access this database. Please contact the administrator.'
                )

        if 'login' not in values and request.session.get('auth_login'):
            values['login'] = request.session.get('auth_login')
        if not odoo.tools.config['list_db']:
            values['disable_database_manager'] = True

        response = request.render('web.login', values)
        response.headers['Cache-Control'] = 'no-cache'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['Content-Security-Policy'] = "frame-ancestors 'self'"
        return response

    def _login_redirect(self, uid, redirect=None):
        return _get_login_redirect_url(uid, redirect)

    def _handle_property_cookies(self, uid):
        """Merge favorite property cookies into the partner favorites."""
        product_ids_from_cookies = request.httprequest.cookies.get('property_id', '')
        cookie_property_ids = [
            int(pid) for pid in product_ids_from_cookies.split(',')
            if pid and pid != 'None'
        ]
        user = request.env['res.users'].browse(uid)
        if not user.partner_id:
            return
        existing_property_ids = user.partner_id.fav_assets_ids.ids
        new_properties = [
            prop_id for prop_id in cookie_property_ids
            if prop_id not in existing_property_ids
        ]
        if new_properties:
            user.partner_id.write({
                'fav_assets_ids': [(4, pid) for pid in new_properties],
            })
