"""HTTP boundary for partner traffic. Run on an integration host outside the STB."""

import hmac
import os
import re
from http import HTTPStatus
from urllib.parse import parse_qs

from .api import Application
from .common import ApiError, array, encode, identifier, integer, invalid, iso, missing, number, obj, pending, text, timestamp
from .partner_http import JsonPartnerHttp, invalid_response, partner_error, unauthorized


def credentials(body):
    email = text(body.get('email'), 'email', maximum=128)
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        raise invalid('email', 'Masukkan alamat email yang valid.')
    password = body.get('password')
    if not isinstance(password, str) or not 6 <= len(password) <= 256:
        raise invalid('password', 'Masukkan kata sandi akun AmbatuFit.')
    return {'email': email, 'password': password}


def password_change(body):
    current = body.get('currentPassword')
    if not isinstance(current, str) or not 6 <= len(current) <= 256:
        raise invalid('currentPassword', 'Masukkan kata sandi saat ini.')
    new = body.get('newPassword')
    if not isinstance(new, str) or not 6 <= len(new) <= 256:
        raise invalid('newPassword', 'Kata sandi baru minimal 6 karakter.')
    if current == new:
        raise invalid('newPassword', 'Kata sandi baru harus berbeda dari kata sandi saat ini.')
    return {'current_password': current, 'new_password': new}


def user_profile(raw):
    raw = obj(raw)
    email = text(raw.get('email'), 'email', maximum=128)
    name = text(raw.get('display_name'), 'display_name', maximum=128, optional=True)
    return {'id': identifier(raw.get('id')), 'email': email, 'name': name or email.split('@', 1)[0]}


def food_summary(raw):
    raw = obj(raw)
    return {'id': identifier(raw.get('id')), 'name': text(raw.get('name'), 'name', maximum=150),
            'region': text(raw.get('region'), 'region', maximum=100)}


def food_variant(raw):
    raw = obj(raw)
    nutrients = raw.get('nutrition')
    if nutrients is not None:
        nutrients = {text(key, 'nutrition', maximum=120): number(value, 'nutrition', maximum=1e15)
                     for key, value in obj(nutrients, 'nutrition').items()}
    return {
        'id': text(raw.get('id'), 'id', maximum=80),
        'name': text(raw.get('name'), 'name', maximum=100),
        'portionQuantity': number(raw.get('portion_quantity'), 'portion_quantity', minimum=0.000001),
        'portionUnit': text(raw.get('portion_unit'), 'portion_unit', maximum=40),
        'source': text(raw.get('source'), 'source', maximum=300),
        'nutrition': nutrients or None,
    }


def walking_trail(raw):
    raw = obj(raw)
    stops = []
    for item in array(raw.get('stops'), 'stops', 2, 30):
        stop = obj(item)
        stops.append({
            'id': text(stop.get('id'), 'id', maximum=80),
            'placeName': text(stop.get('place_name'), 'place_name', maximum=150),
            'latitude': number(stop.get('latitude'), 'latitude', minimum=-90, maximum=90),
            'longitude': number(stop.get('longitude'), 'longitude', minimum=-180, maximum=180),
            'foodIds': [identifier(value) for value in array(stop.get('food_ids', []), 'food_ids', 0, 20)],
        })
    return {
        'id': identifier(raw.get('id')), 'title': text(raw.get('title'), 'title', maximum=150),
        'area': text(raw.get('area'), 'area', maximum=100),
        'distanceM': integer(raw.get('distance_m'), 'distance_m', minimum=1, maximum=100000),
        'stops': stops,
    }


class IntegrationApplication:
    def __init__(self, key, fit, eat, fit_partner=None):
        self.key = key.encode()
        self.fit = fit
        self.eat = eat
        self.fit_partner = fit_partner

    def fit_request(self, path, *, expected=200, **options):
        if not self.fit:
            raise pending()
        status, reply = self.fit.request(path, **options)
        if status != expected:
            if status in (400, 409) and path == '/auth/register':
                raise invalid('email', 'Email sudah terdaftar. Silakan masuk.')
            raise partner_error(status, forwards_identity=True)
        return reply

    def fit_partner_request(self, path, *, expected=(200,), forwards_missing=False, **options):
        client = self.fit_partner or self.fit
        if not client:
            raise pending()
        status, reply = client.request(path, **options)
        if status not in expected:
            if status == 422:
                message = reply.get('message') if isinstance(reply, dict) else None
                raise invalid('body', message or 'Permintaan ke AmbatuFit tidak valid.')
            raise partner_error(status, forwards_missing=forwards_missing)
        return reply

    def identity(self, path, *, token=None, body=None, method='GET'):
        reply = self.fit_request(path, method=method, body=body, token=token)
        try:
            if path == '/auth/login':
                reply = obj(reply)
                jwt = text(reply.get('access_token'), 'access_token', maximum=4096)
                if reply.get('token_type', 'bearer').lower() != 'bearer' or not re.fullmatch(r'[\w.~-]+', jwt, re.ASCII):
                    raise invalid_response()
                return {'token': jwt, 'user': user_profile(reply.get('user'))}
            if path == '/auth/logout':
                reply = obj(reply)
                if reply.get('revoked') is not True:
                    raise invalid_response()
                return {'status': 'logged_out'}
            return user_profile(reply)
        except (ApiError, AttributeError):
            raise invalid_response() from None

    def register(self, body):
        account = credentials(body)
        account['display_name'] = text(body.get('name'), 'name', maximum=128)
        self.fit_request('/auth/register', expected=201, method='POST', body=account)
        # Registration returns UserDTO. Obtain a session separately, once.
        try:
            return self.identity('/auth/login', method='POST',
                                 body={key: account[key] for key in ('email', 'password')})
        except ApiError:
            raise ApiError(503, 'ACCOUNT_CREATED_LOGIN_REQUIRED',
                           'Akun telah dibuat. Silakan masuk dengan email dan kata sandi Anda.') from None

    def change_password(self, token, body):
        payload = password_change(body)
        if not self.fit:
            raise pending()
        status, _ = self.fit.request('/auth/change-password', method='POST', token=token, body=payload)
        if status == 200:
            return {'status': 'password_updated', 'message': 'Kata sandi berhasil diperbarui.'}
        if status == 400:
            raise invalid('currentPassword', 'Kata sandi saat ini tidak sesuai.')
        if status == 422:
            raise invalid('newPassword', 'Kata sandi baru harus berbeda dan minimal 6 karakter.')
        raise partner_error(status, forwards_identity=True)

    def _active_plan(self, token):
        reply = self.fit_request('/plans', token=token)
        try:
            plans = [obj(plan) for plan in array(obj(reply).get('items'), 'items', 0, 10000)]
            active = [plan for plan in plans if plan.get('status') == 'active']
            if not active:
                return None
            # Sort parsed timestamps so differing timezone offsets compare correctly.
            return max(active, key=lambda item: timestamp(item.get('updated_at'), 'updated_at'))
        except ApiError:
            raise invalid_response() from None

    def _format_nutrition_plan(self, plan_id, version, updated_at, targets):
        try:
            targets = obj(targets)
            mapping = (
                ('daily_calories_kcal', 'energy', 'Energi harian', 'kkal', 1000, 5000),
                ('protein_g', 'protein', 'Protein harian', 'g', 20, 350),
                ('carbs_g', 'carbohydrate', 'Karbohidrat harian', 'g', 50, 700),
                ('fat_g', 'fat', 'Lemak harian', 'g', 20, 250),
            )
            display_targets, daily = [], {}
            for field, key, label, unit, minimum, maximum in mapping:
                value = integer(targets.get(field), field, minimum=minimum, maximum=maximum)
                daily[key] = {'value': value, 'source': 'NUTRITION_PLAN'}
                display_targets.append({'key': key, 'label': label, 'valueLabel': f'{value} {unit}'})
            display = {
                'sourceName': 'Ambatufit', 'planId': identifier(plan_id),
                'version': integer(version, 'version', minimum=1),
                'receivedAt': iso(), 'checkedAt': iso(),
                'updatedAt': timestamp(updated_at, 'updated_at'),
                'targets': display_targets,
            }
            # Daily macro targets do not define sugar/sodium limits per portion.
            return {'display': display, 'dailyTargets': daily}
        except ApiError:
            raise invalid_response() from None

    def nutrition_plan(self, token):
        plan = self._active_plan(token)
        if not plan:
            return None
        try:
            targets = obj(plan.get('nutrition')).get('targets')
        except ApiError:
            raise invalid_response() from None
        if targets is None:
            return None
        return self._format_nutrition_plan(plan.get('id'), plan.get('version'), plan.get('updated_at'), targets)

    def partner_nutrition_plan(self):
        if not self.fit_partner:
            return None
        reply = self.fit_partner_request('/partner/nutrition-plan')
        try:
            plan = obj(reply)
        except ApiError:
            raise invalid_response() from None
        if plan.get('status') != 'active':
            return None
        targets = plan.get('targets')
        if targets is None:
            return None
        return self._format_nutrition_plan(
            plan.get('plan_id') or plan.get('id'), plan.get('version'), plan.get('updated_at'), targets,
        )

    def _format_booking_offer(self, plan_id, safety_level, safety_notes, raw_items):
        try:
            profs = []
            for item in array(raw_items, 'items', 0, 100):
                prof = obj(item)
                if prof.get('is_active', True):
                    profs.append({
                        'id': identifier(prof.get('id')),
                        'name': text(prof.get('display_name') or prof.get('name'), 'display_name', maximum=128),
                        'specialty': text(prof.get('specialty'), 'specialty', maximum=64),
                        'description': text(prof.get('description'), 'description', maximum=500, optional=True) or '',
                    })
            notes = [text(note, 'safety_notes', maximum=500)
                     for note in array(safety_notes, 'safety_notes', 0, 20)]
            return {
                'recommended': True,
                'sourceName': 'Ambatufit',
                'planId': identifier(plan_id),
                'safetyLevel': safety_level,
                'safetyNotes': notes,
                'professionals': profs,
            }
        except ApiError:
            raise invalid_response() from None

    def booking_offer(self, token):
        plan = self._active_plan(token)
        if not plan:
            return None
        safety_level = plan.get('safety_level', 'none')
        if safety_level not in ('review_recommended', 'urgent'):
            return None
        profs_reply = self.fit_partner_request('/partner/professionals', query={'specialty': 'dietitian'})
        try:
            raw_items = profs_reply if isinstance(profs_reply, list) else (
                obj(profs_reply).get('items') if 'items' in obj(profs_reply) else obj(profs_reply).get('data')
            )
        except ApiError:
            raise invalid_response() from None
        return self._format_booking_offer(plan.get('id'), safety_level, plan.get('safety_notes', []), raw_items)

    def partner_booking_offer(self):
        if not self.fit_partner:
            return None
        reply = self.fit_partner_request('/partner/nutrition-plan')
        try:
            plan = obj(reply)
        except ApiError:
            raise invalid_response() from None
        if plan.get('status') != 'active':
            return None
        safety_level = plan.get('safety_level', 'none')
        if safety_level not in ('review_recommended', 'urgent'):
            return None
        raw_items = plan.get('recommended_professionals')
        if raw_items is None:
            profs_reply = self.fit_partner_request('/partner/professionals', query={'specialty': 'dietitian'})
            try:
                raw_items = profs_reply if isinstance(profs_reply, list) else (
                    obj(profs_reply).get('items') if 'items' in obj(profs_reply) else obj(profs_reply).get('data')
                )
            except ApiError:
                raise invalid_response() from None
        return self._format_booking_offer(
            plan.get('plan_id') or plan.get('id'), safety_level, plan.get('safety_notes', []), raw_items,
        )

    def professional_slots(self, professional_id, query=None):
        reply = self.fit_partner_request(
            f'/partner/professionals/{professional_id}/slots',
            query=query or None,
            forwards_missing=True,
        )
        if not isinstance(reply, (dict, list)):
            raise invalid_response()
        return reply

    def list_bookings(self, query=None):
        reply = self.fit_partner_request('/partner/bookings', query=query or None)
        if not isinstance(reply, (dict, list)):
            raise invalid_response()
        return reply

    def create_booking(self, body):
        payload = obj(body)
        if not payload:
            raise invalid('body', 'Isi data booking konsultasi.')
        reply = self.fit_partner_request(
            '/partner/bookings',
            expected=(200, 201),
            method='POST',
            body=payload,
        )
        if not isinstance(reply, dict):
            raise invalid_response()
        return reply

    def monitoring_entry(self, token, body):
        note = text(body.get('wellbeing_note'), 'wellbeing_note', maximum=2000)
        recorded_at = timestamp(body.get('recorded_at'), 'recorded_at')
        meal_logs = array(body.get('meal_logs', []), 'meal_logs', 0, 30)
        payload = {
            'recorded_at': recorded_at,
            'wellbeing_note': note,
            'symptom_tags': [text(tag, 'symptom_tags', maximum=64)
                             for tag in array(body.get('symptom_tags', []), 'symptom_tags', 0, 20)],
            'meal_logs': [obj(item, 'meal_logs') for item in meal_logs],
        }
        reply = self.fit_request('/monitoring/entries', method='POST', token=token, body=payload)
        try:
            reply = obj(reply)
            return {'id': identifier(reply.get('id')), 'recordedAt': timestamp(reply.get('recorded_at'), 'recorded_at')}
        except ApiError:
            raise invalid_response() from None

    def walking_trails(self, query=None, trail_id=None):
        if not self.eat:
            raise pending()
        path = '/walking-trails' + ('/' + trail_id if trail_id else '')
        status, reply = self.eat.request(path, query=query)
        if status != 200:
            raise partner_error(status, forwards_missing=trail_id is not None)
        try:
            data = obj(reply).get('data')
            if trail_id is None:
                return [walking_trail(item) for item in array(data, 'data', 0, 100)]
            trail = walking_trail(data)
            if trail['id'] != trail_id:
                raise invalid_response()
            return trail
        except ApiError:
            raise invalid_response() from None

    def regional_foods(self, query='', food_id=None):
        if not self.eat:
            raise pending()
        path = '/regional-foods'
        if food_id is not None:
            path += '/' + food_id
        status, reply = self.eat.request(path, query={'q': query} if query else None)
        if status != 200:
            raise partner_error(status, forwards_missing=food_id is not None)
        try:
            data = obj(reply).get('data')
            if food_id is None:
                return [food_summary(food) for food in array(data, 'data', 0, 100)]
            food = food_summary(data)
            if food['id'] != food_id:
                raise invalid_response()
            return {**food, 'story': text(data.get('story'), 'story', maximum=5000),
                    'variants': [food_variant(item) for item in array(data.get('variants'), 'variants', 1, 20)]}
        except ApiError:
            raise invalid_response() from None

    def dispatch(self, environ):
        method, path = environ['REQUEST_METHOD'], environ['PATH_INFO']
        if method == 'GET' and path == '/health':
            return {'status': 'ok'}
        presented = environ.get('HTTP_X_INTEGRATION_KEY', '').encode()
        if not hmac.compare_digest(presented, self.key):
            raise ApiError(403, 'INTEGRATION_FORBIDDEN', 'Akses integrasi ditolak.')
        if method == 'POST' and path == '/identity/login':
            return self.identity('/auth/login', method='POST', body=credentials(Application.parse_body(environ)))
        if method == 'POST' and path == '/identity/register':
            return self.register(Application.parse_body(environ))
        if method == 'GET' and path == '/partner-nutrition-plan':
            return self.partner_nutrition_plan()
        if method == 'GET' and path == '/partner-booking-offer':
            return self.partner_booking_offer()
        if path in ('/identity/me', '/identity/change-password', '/identity/logout',
                    '/nutrition-plan', '/booking-offer', '/monitoring/entries'):
            scheme, _, token = environ.get('HTTP_AUTHORIZATION', '').partition(' ')
            if scheme.lower() != 'bearer' or not re.fullmatch(r'[\w.~-]{1,4096}', token, re.ASCII):
                raise unauthorized()
            if method == 'GET' and path == '/nutrition-plan':
                return self.nutrition_plan(token)
            if method == 'GET' and path == '/booking-offer':
                return self.booking_offer(token)
            if method == 'POST' and path == '/monitoring/entries':
                return self.monitoring_entry(token, Application.parse_body(environ))
            if method == 'GET' and path == '/identity/me':
                return self.identity('/auth/me', token=token)
            if method == 'PUT' and path == '/identity/me':
                body = Application.parse_body(environ)
                return self.identity('/auth/me', token=token, method='PUT',
                                     body={'display_name': text(body.get('name'), 'name', maximum=128)})
            if method == 'POST' and path == '/identity/change-password':
                return self.change_password(token, Application.parse_body(environ))
            if method == 'POST' and path == '/identity/logout':
                return self.identity('/auth/logout', method='POST', token=token)
        if method == 'GET' and path == '/walking-trails':
            try:
                query = {key: values[-1] for key, values in
                         parse_qs(environ.get('QUERY_STRING', ''), max_num_fields=8).items()}
            except ValueError:
                raise invalid('query') from None
            area = text(query.get('area', '').strip(), 'area', maximum=100, optional=True)
            limit = query.get('limit', '20')
            if not re.fullmatch(r'[0-9]{1,3}', limit):
                raise invalid('limit')
            params = {'limit': integer(int(limit), 'limit', minimum=1, maximum=100)}
            if area:
                params['area'] = area
            return self.walking_trails(params)
        if method == 'GET' and path.startswith('/walking-trails/'):
            return self.walking_trails(trail_id=identifier(path.removeprefix('/walking-trails/')))
        if method == 'GET' and path == '/regional-foods':
            try:
                value = parse_qs(environ.get('QUERY_STRING', ''), max_num_fields=8).get('q', [''])[-1]
            except ValueError:
                raise invalid('q') from None
            return self.regional_foods(text(value.strip(), 'q', maximum=120, optional=True) or '')
        if method == 'GET' and path.startswith('/regional-foods/'):
            return self.regional_foods(food_id=identifier(path.removeprefix('/regional-foods/')))
        if method == 'GET' and path.startswith('/professionals/') and path.endswith('/slots'):
            prof_id = identifier(path.removeprefix('/professionals/').removesuffix('/slots'))
            try:
                params = {key: values[-1] for key, values in
                          parse_qs(environ.get('QUERY_STRING', ''), max_num_fields=8).items()}
            except ValueError:
                raise invalid('query') from None
            return self.professional_slots(prof_id, params)
        if method == 'GET' and path == '/bookings':
            try:
                params = {key: values[-1] for key, values in
                          parse_qs(environ.get('QUERY_STRING', ''), max_num_fields=8).items()}
            except ValueError:
                raise invalid('query') from None
            return self.list_bookings(params)
        if method == 'POST' and path == '/bookings':
            return self.create_booking(Application.parse_body(environ))
        raise missing()

    def __call__(self, environ, start_response):
        try:
            payload, status = self.dispatch(environ), 200
            body = encode(payload).encode()
        except ApiError as e:
            status = e.status
            payload = {'code': e.code, 'message': str(e)}
            if e.field:
                payload['field'] = e.field
            body = encode(payload).encode()
        except (ValueError, UnicodeError):
            error = invalid_response()
            status = error.status
            body = encode({'code': error.code, 'message': str(error)}).encode()
        start_response(f'{status} {HTTPStatus(status).phrase}', [
            ('Content-Type', 'application/json; charset=utf-8'),
            ('Content-Length', str(len(body))),
            ('Cache-Control', 'no-store'),
        ])
        return [body]


def create_app():
    key = os.getenv('NOURISH_INTEGRATION_API_KEY', '')
    if not key:
        raise ValueError('NOURISH_INTEGRATION_API_KEY wajib diisi.')
    fit_url = os.getenv('AMBATUFIT_BASE_URL')
    fit_key = os.getenv('AMBATUFIT_API_KEY')
    eat_url = os.getenv('AMBATUEAT_BASE_URL')
    eat_key = os.getenv('AMBATUEAT_API_KEY')
    return IntegrationApplication(
        key,
        JsonPartnerHttp(fit_url) if fit_url else None,
        JsonPartnerHttp(eat_url, {'X-API-Key': eat_key}) if eat_url and eat_key else None,
        JsonPartnerHttp(fit_url, {'X-API-Key': fit_key}) if fit_url and fit_key else None,
    )
