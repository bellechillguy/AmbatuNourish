import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock
from urllib.parse import urlencode, urlsplit
from wsgiref.util import setup_testing_defaults

from nourish.api import Application
from nourish.catalog import Catalog
from nourish.db import Database
from nourish.dev_identity import LocalIdentity
from nourish.integration import IntegrationApplication
from nourish.partner_http import IntegrationClient, JsonPartnerHttp
from nourish.partners import Ambatueat, Ambatufit, SharedIdentity, partner_session


USER = {'id': 'fit-user-1', 'email': 'sari@example.test', 'role': 'patient'}
FOOD = {
    'id': 'gudeg-1', 'name': 'Gudeg', 'region': 'Yogyakarta', 'story': 'Hidangan dari nangka muda.',
    'variants': [{
        'id': 'v1', 'name': 'Porsi kering', 'portion_quantity': 1, 'portion_unit': 'porsi',
        'source': 'Sumber contoh', 'nutrition': {'energy_kcal': 250},
    }, {
        'id': 'v2', 'name': 'Porsi basah', 'portion_quantity': 1, 'portion_unit': 'porsi',
        'source': 'Sumber contoh', 'nutrition': None,
    }],
}


def call(app, path, *, method='GET', body=None, token=None, key=None):
    url = urlsplit(path)
    payload = json.dumps(body).encode() if body is not None else b''
    env = {}
    setup_testing_defaults(env)
    env.update(REQUEST_METHOD=method, PATH_INFO=url.path, QUERY_STRING=url.query,
               CONTENT_LENGTH=str(len(payload)), CONTENT_TYPE='application/json')
    env['wsgi.input'] = io.BytesIO(payload)
    if token:
        env['HTTP_AUTHORIZATION'] = 'Bearer ' + token
    if key:
        env['HTTP_X_INTEGRATION_KEY'] = key
    statuses = []
    response = b''.join(app(env, lambda status, _: statuses.append(int(status.split()[0]))))
    return statuses[0], json.loads(response) if response else None


class StubProvider:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def request(self, path, **options):
        self.calls.append((path, options))
        return self.responses[path]


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.fit = StubProvider({
            '/auth/login': (200, {'access_token': 'test.jwt.token', 'token_type': 'bearer', 'user': USER}),
            '/auth/me': (200, USER),
        })
        self.eat = StubProvider({
            '/regional-foods': (200, {'data': [FOOD]}),
            '/regional-foods/gudeg-1': (200, {'data': FOOD}),
        })
        self.bridge = IntegrationApplication('service-only-key', self.fit, self.eat)
        client = IntegrationClient('http://127.0.0.1:8090', 'service-only-key')
        client.http.request = lambda path, query=None, **opts: call(
            self.bridge, path + ('?' + urlencode(query) if query else ''),
            key=client.http.headers['X-Integration-Key'], **opts,
        )
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Database(Path(temp.name) / 'test.sqlite3')
        self.nutrition = Ambatufit(client)
        self.restaurants = Ambatueat(client)
        self.app = Application(self.db, SharedIdentity(client), Catalog(self.db, None, None),
                               self.nutrition, self.restaurants, integration=client)

    def test_ambatufit_login_and_authenticated_profile(self):
        body = {'email': USER['email'], 'password': 'TestOnly123', 'name': 'do not forward'}
        status, session = call(self.app, '/api/v1/auth/login', method='POST', body=body)
        self.assertEqual(status, 200)
        self.assertEqual(session, {'token': 'test.jwt.token',
                                   'user': {'id': USER['id'], 'name': 'sari', 'email': USER['email']}})
        self.assertEqual(self.fit.calls[-1][1]['body'], {'email': USER['email'], 'password': 'TestOnly123'})
        self.assertEqual(call(self.app, '/api/v1/auth/me', token=session['token']), (200, session['user']))
        self.assertEqual(self.fit.calls[-1][1]['token'], session['token'])
        self.fit.responses['/auth/me'] = (401, {})
        self.assertEqual(call(self.app, '/api/v1/auth/me', token=session['token'])[0], 401)

    def test_ambatueat_results_keep_provider_portions(self):
        self.assertEqual(call(self.app, '/api/v1/regional-foods')[0], 401)
        status, records = call(self.app, '/api/v1/regional-foods?q=gudeg', token='test.jwt.token')
        self.assertEqual(status, 200)
        self.assertEqual(records, [{'id': FOOD['id'], 'name': FOOD['name'], 'region': FOOD['region']}])
        self.assertEqual(self.eat.calls[-1], ('/regional-foods', {'query': {'q': 'gudeg'}}))
        status, detail = call(self.app, '/api/v1/regional-foods/gudeg-1', token='test.jwt.token')
        self.assertEqual(status, 200)
        self.assertEqual(detail['variants'][0]['nutrition'], {'energy_kcal': 250})
        self.assertEqual(detail['variants'][0]['portionUnit'], 'porsi')
        self.assertIsNone(detail['variants'][1]['nutrition'])
        self.app.restaurants = Ambatueat()
        self.assertEqual(call(self.app, '/api/v1/restaurants/locations?q=Yogyakarta', token='test.jwt.token')[0], 503)
        self.app.restaurants = self.restaurants

    def test_integration_key_and_provider_errors(self):
        self.assertEqual(call(self.bridge, '/regional-foods', token='test.jwt.token')[0], 403)
        self.assertEqual(self.eat.calls, [])
        for result, expected_status, expected_code in [
            ((401, {}), 502, 'PARTNER_UNAVAILABLE'),
            ((200, {'data': {'invalid': True}}), 502, 'PARTNER_INVALID_RESPONSE'),
            ((504, {}), 504, 'PARTNER_TIMEOUT'),
        ]:
            self.eat.responses['/regional-foods'] = result
            status, error = call(self.app, '/api/v1/regional-foods', token='test.jwt.token')
            self.assertEqual((status, error['code']), (expected_status, expected_code))
        self.bridge.eat = None
        status, error = call(self.app, '/api/v1/regional-foods', token='test.jwt.token')
        self.assertEqual((status, error['code']), (503, 'CONTRACT_PENDING'))


    def test_registration_profile_update_and_logout(self):
        user = {**USER, 'display_name': 'Sari Lestari'}
        self.fit.responses['/auth/register'] = (201, user)
        self.fit.responses['/auth/login'] = (200, {'access_token': 'test.jwt.token', 'user': user})
        status, session = call(self.app, '/api/v1/auth/register', method='POST',
                               body={'name': user['display_name'], 'email': USER['email'], 'password': 'TestOnly123'})
        self.assertEqual(status, 201)
        self.assertEqual(session['user']['name'], user['display_name'])
        self.assertEqual(self.fit.calls[0][1]['body']['display_name'], user['display_name'])
        self.assertNotIn('name', self.fit.calls[0][1]['body'])
        self.assertNotIn('display_name', self.fit.calls[1][1]['body'])
        self.fit.responses['/auth/me'] = (200, user)
        status, profile = call(self.app, '/api/v1/auth/me', method='PATCH',
                               body={'name': 'Sari Lestari'}, token=session['token'])
        self.assertEqual(status, 200)
        self.assertEqual(profile['name'], 'Sari Lestari')
        self.assertEqual(self.fit.calls[-1][1]['method'], 'PUT')
        self.fit.responses['/auth/logout'] = (200, {'status': 'logged_out', 'revoked': True})
        self.assertEqual(call(self.app, '/api/v1/auth/logout', method='POST', token=session['token']), (204, None))
        self.assertEqual(self.fit.calls[-1][1]['token'], session['token'])

    def test_change_password_forwards_to_ambatufit_and_maps_validation(self):
        self.assertEqual(call(self.app, '/api/v1/auth/change-password', method='POST',
                              body={'currentPassword': 'OldPassword1', 'newPassword': 'NewPassword2'})[0], 401)
        self.fit.responses['/auth/change-password'] = (400, {'detail': 'Kata sandi saat ini tidak sesuai.'})
        status, err = call(self.app, '/api/v1/auth/change-password', method='POST', token='test.jwt.token',
                           body={'currentPassword': 'OldPassword1', 'newPassword': 'NewPassword2'})
        self.assertEqual(status, 422)
        self.assertIn('currentPassword', err['data'])
        self.assertEqual(self.fit.calls[-1][1]['body'], {'current_password': 'OldPassword1', 'new_password': 'NewPassword2'})
        self.fit.responses['/auth/change-password'] = (200, {'status': 'password_updated', 'message': 'ok'})
        status, res = call(self.app, '/api/v1/auth/change-password', method='POST', token='test.jwt.token',
                           body={'currentPassword': 'OldPassword1', 'newPassword': 'NewPassword2'})
        self.assertEqual(status, 200)
        self.assertEqual(res['status'], 'password_updated')
        self.assertEqual(self.fit.calls[-1][1]['token'], 'test.jwt.token')
        self.fit.calls.clear()
        status, same_err = call(self.app, '/api/v1/auth/change-password', method='POST', token='test.jwt.token',
                                body={'currentPassword': 'SamePassword1', 'newPassword': 'SamePassword1'})
        self.assertEqual(status, 422)
        self.assertIn('newPassword', same_err['data'])
        self.assertEqual(self.fit.calls, [])

    def test_registration_partial_success_and_duplicate_do_not_retry_creation(self):
        body = {'name': 'Sari', 'email': USER['email'], 'password': 'TestOnly123'}
        self.fit.responses['/auth/register'] = (201, USER)
        self.fit.responses['/auth/login'] = (504, {})
        status, error = call(self.app, '/api/v1/auth/register', method='POST', body=body)
        self.assertEqual((status, error['code']), (503, 'ACCOUNT_CREATED_LOGIN_REQUIRED'))
        self.assertEqual(sum(path == '/auth/register' for path, _ in self.fit.calls), 1)
        for status in (400, 409):
            self.fit.responses['/auth/register'] = (status, {'detail': 'Email sudah terdaftar dalam sistem.'})
            result, error = call(self.app, '/api/v1/auth/register', method='POST', body=body)
            self.assertEqual(result, 422)
            self.assertIn('email', error['data'])
        self.fit.calls.clear()
        status, _ = call(self.app, '/api/v1/auth/register', method='POST', body={**body, 'name': ''})
        self.assertEqual(status, 422)
        self.assertEqual(self.fit.calls, [])

    def test_walking_trails_queries_coordinates_and_food_links(self):
        trail = {
            'id': 'trail-1', 'title': 'Jelajah Yogyakarta', 'area': 'Yogyakarta', 'distance_m': 1250,
            'stops': [
                {'id': 'stop-1', 'place_name': 'Pasar', 'latitude': -7.8, 'longitude': 110.3, 'food_ids': ['gudeg-1']},
                {'id': 'stop-2', 'place_name': 'Alun-alun', 'latitude': -7.81, 'longitude': 110.31, 'food_ids': []},
            ],
        }
        self.eat.responses['/walking-trails'] = (200, {'data': [trail]})
        self.eat.responses['/walking-trails/trail-1'] = (200, {'data': trail})
        self.assertEqual(call(self.app, '/api/v1/walking-trails')[0], 401)
        status, trails = call(self.app, '/api/v1/walking-trails?area=Yogyakarta&limit=20', token='test.jwt.token')
        self.assertEqual(status, 200)
        self.assertEqual(self.eat.calls[-1][1]['query'], {'area': 'Yogyakarta', 'limit': 20})
        status, detail = call(self.app, '/api/v1/walking-trails/trail-1', token='test.jwt.token')
        self.assertEqual(detail, trails[0])
        self.assertEqual(detail['distanceM'], 1250)
        self.assertEqual(detail['stops'][0]['latitude'], -7.8)
        food_id = detail['stops'][0]['foodIds'][0]
        self.assertEqual(call(self.app, '/api/v1/regional-foods/' + food_id, token='test.jwt.token')[0], 200)
        self.eat.calls.clear()
        for limit in ('0', '-1', '101', 'abc', '1.5'):
            self.assertEqual(call(self.app, '/api/v1/walking-trails?limit=' + limit, token='test.jwt.token')[0], 422)
        self.assertEqual(self.eat.calls, [])
        trail['stops'][0]['latitude'] = -91
        status, error = call(self.app, '/api/v1/walking-trails', token='test.jwt.token')
        self.assertEqual((status, error['code']), (502, 'PARTNER_INVALID_RESPONSE'))
        self.eat.responses['/walking-trails/trail-1'] = (404, {})
        self.assertEqual(call(self.app, '/api/v1/walking-trails/trail-1', token='test.jwt.token')[0], 404)

    def test_active_plan_targets_without_inventing_portion_limits(self):
        plan = {'id': 'plan-1', 'version': 2, 'status': 'active', 'updated_at': '2026-12-05T10:00:00+07:00',
                'nutrition': {'targets': {'daily_calories_kcal': 2100, 'protein_g': 70, 'carbs_g': 260, 'fat_g': 65}}}
        draft = {**plan, 'id': 'draft-1', 'status': 'draft', 'updated_at': '2026-12-06T10:00:00Z'}
        self.fit.responses['/plans'] = (200, {'items': [draft, plan], 'total': 2})
        status, display = call(self.app, '/api/v1/nutrition-plan', token='first.token')
        self.assertEqual(status, 200)
        self.assertEqual((display['planId'], display['version']), ('plan-1', 2))
        self.assertEqual(self.fit.calls[-1][1]['token'], 'first.token')
        status, targets = call(self.app, '/api/v1/consumption/daily-targets', token='second.token')
        self.assertEqual(status, 200)
        self.assertEqual(targets['energy'], {'value': 2100, 'source': 'NUTRITION_PLAN'})
        self.assertNotIn('sugar', targets)
        self.assertNotIn('sodium', targets)
        self.assertEqual(self.fit.calls[-1][1]['token'], 'second.token')
        with partner_session(USER['id'], 'first.token'):
            first = self.nutrition.nutrition_plan(USER['id'])
            self.assertEqual(first.rules, ())
            self.assertIsNone(self.nutrition.nutrition_plan('someone-else'))
            self.assertIs(self.nutrition.nutrition_plan(USER['id']), first)
            with partner_session(USER['id'], 'second.token'):
                self.nutrition.nutrition_plan(USER['id'])
                self.assertEqual(self.fit.calls[-1][1]['token'], 'second.token')
            self.assertIs(self.nutrition.nutrition_plan(USER['id']), first)
        self.assertIsNone(self.nutrition.nutrition_plan(USER['id']))
        self.fit.responses['/plans'] = (200, {'items': [draft], 'total': 1})
        self.assertEqual(call(self.app, '/api/v1/nutrition-plan', token='first.token'), (200, None))
        self.fit.responses['/plans'] = (200, {'items': [{**plan, 'nutrition': {'targets': None}}], 'total': 1})
        self.assertEqual(call(self.app, '/api/v1/consumption/daily-targets', token='first.token'), (200, {}))
        plan['nutrition']['targets']['protein_g'] = -10
        self.fit.responses['/plans'] = (200, {'items': [plan], 'total': 1})
        status, error = call(self.app, '/api/v1/nutrition-plan', token='first.token')
        self.assertEqual((status, error['code']), (502, 'PARTNER_INVALID_RESPONSE'))
        self.fit.responses['/plans'] = (504, {})
        status, error = call(self.app, '/api/v1/nutrition-plan', token='first.token')
        self.assertEqual((status, error['code']), (504, 'PARTNER_TIMEOUT'))

    def test_internal_routes_reject_missing_credentials(self):
        for path, method in [('/identity/me', 'PUT'), ('/identity/logout', 'POST'),
                             ('/nutrition-plan', 'GET'), ('/walking-trails', 'GET')]:
            self.assertEqual(call(self.bridge, path, method=method)[0], 403)
        for path in ('/identity/me', '/nutrition-plan'):
            self.assertEqual(call(self.bridge, path, key='service-only-key')[0], 401)
        self.assertEqual(self.fit.calls, [])
        self.assertEqual(self.eat.calls, [])


    def test_partner_transport_identifies_application_and_keeps_keys_server_side(self):
        client = JsonPartnerHttp('https://partner.example.test/api/v1', {'X-API-Key': 'test-eat-key'})
        response = MagicMock()
        response.code = 200
        response.read.return_value = b'{"data":[]}'
        response.__enter__.return_value = response
        client.opener.open = MagicMock(return_value=response)
        self.assertEqual(client.request('/walking-trails', query={'area': 'Yogyakarta', 'limit': 20}),
                         (200, {'data': []}))
        request = client.opener.open.call_args.args[0]
        self.assertEqual(request.get_header('User-agent'), 'AmbatuNourish/0.1')
        self.assertEqual(request.get_header('X-api-key'), 'test-eat-key')
        self.assertIsNone(request.get_header('Authorization'))
        self.assertNotIn('test-eat-key', request.full_url)
        self.assertEqual(IntegrationClient('http://integration:8080', 'k').http.base_url, 'http://integration:8080')
        with self.assertRaises(ValueError):
            JsonPartnerHttp('http://integration:8080')
        with self.assertRaises(ValueError):
            IntegrationClient('http://partner.example.test/api/v1', 'k')

    def test_monitoring_outbox_sync_and_retry(self):
        self.fit.responses['/plans'] = (200, {'items': [], 'total': 0})
        self.fit.responses['/monitoring/entries'] = (504, {})
        record = {
            'id': 'rec-1', 'consumedAt': '2026-12-06T03:00:00Z', 'title': 'Nasi Gudeg',
            'source': 'MANUAL', 'quantity': 150, 'unit': 'g', 'itemsCount': 1,
            'snapshot': {'energy': 320, 'protein': 12, 'carbohydrate': 45, 'fat': 9, 'sugar': 6, 'sodium': 400},
        }
        op = {'opId': 'op-rec-1', 'entityType': 'CONSUMPTION', 'entityId': 'rec-1', 'op': 'CREATE',
              'baseVersion': 0, 'payload': record}
        status, results = call(self.app, '/api/v1/sync', method='POST', body={'operations': [op]}, token='fit.token')
        self.assertEqual(status, 200)
        self.assertEqual(results, [{'opId': 'op-rec-1', 'status': 'ACCEPTED', 'version': 1}])
        with self.db.connection() as conn:
            row = conn.execute('SELECT status, attempts, last_error FROM partner_outbox WHERE op_id = ?', ('op-rec-1',)).fetchone()
        self.assertEqual((row['status'], row['attempts'], row['last_error']), ('PENDING', 1, 'PARTNER_TIMEOUT'))
        self.fit.responses['/monitoring/entries'] = (200, {'id': 'mon-1', 'recorded_at': '2026-12-06T03:00:00Z'})
        status, pulled = call(self.app, '/api/v1/sync', token='fit.token')
        self.assertEqual(status, 200)
        self.assertEqual(len(pulled['records']), 1)
        sent_call = [opts for path, opts in self.fit.calls if path == '/monitoring/entries'][-1]
        self.assertEqual(sent_call['token'], 'fit.token')
        self.assertEqual(sent_call['body']['meal_logs'][0]['provider_id'], 'ambatunoutrish')
        self.assertEqual(sent_call['body']['meal_logs'][0]['portion_unit'], '150 g')
        self.assertEqual(sent_call['body']['meal_logs'][0]['portions'], 1.0)
        self.assertEqual(sent_call['body']['meal_logs'][0]['calories_kcal'], 320.0)
        with self.db.connection() as conn:
            row = conn.execute('SELECT status, last_error FROM partner_outbox WHERE op_id = ?', ('op-rec-1',)).fetchone()
        self.assertEqual((row['status'], row['last_error']), ('SENT', None))
        update_op = {'opId': 'op-rec-2', 'entityType': 'CONSUMPTION', 'entityId': 'rec-1', 'op': 'UPDATE',
                     'baseVersion': 1, 'payload': {**record, 'title': 'Nasi Gudeg Edit'}}
        self.assertEqual(call(self.app, '/api/v1/sync', method='POST', body={'operations': [update_op]},
                              token='fit.token')[0], 200)
        self.assertEqual(sum(path == '/monitoring/entries' for path, _ in self.fit.calls), 2)

    def test_booking_offer_from_plan_safety_level(self):
        plan = {'id': 'plan-1', 'version': 1, 'status': 'active', 'updated_at': '2026-12-06T02:00:00Z',
                'safety_level': 'none', 'safety_notes': [], 'nutrition': {'targets': None}}
        self.fit.responses['/plans'] = (200, {'items': [plan], 'total': 1})
        self.assertEqual(call(self.app, '/api/v1/nutrition-plan/booking-offer', token='fit.token'), (200, None))
        plan['safety_level'] = 'review_recommended'
        plan['safety_notes'] = ['Perlu evaluasi pola makan bersama ahli gizi.']
        self.fit.responses['/plans'] = (200, {'items': [plan], 'total': 1})
        fit_partner = StubProvider({
            '/partner/professionals': (200, {'items': [
                {'id': 'prof-1', 'display_name': 'dr. Ayu', 'specialty': 'dietitian', 'description': 'Gizi klinik', 'is_active': True},
                {'id': 'prof-2', 'display_name': 'Nonaktif', 'specialty': 'doctor', 'description': '', 'is_active': False},
            ], 'total': 2}),
            '/partner/professionals/prof-1/slots': (200, {'items': [{'id': 'slot-1', 'start_at': '2026-12-10T09:00:00Z'}]}),
            '/partner/professionals/missing/slots': (404, {}),
            '/partner/bookings': (200, {'items': [{'id': 'book-1', 'status': 'confirmed'}]}),
        })
        self.bridge.fit_partner = fit_partner
        status, offer = call(self.app, '/api/v1/nutrition-plan/booking-offer', token='fit.token')
        self.assertEqual(status, 200)
        self.assertTrue(offer['recommended'])
        self.assertEqual(offer['safetyLevel'], 'review_recommended')
        self.assertEqual([p['id'] for p in offer['professionals']], ['prof-1'])
        self.assertEqual(fit_partner.calls[0], ('/partner/professionals', {'query': {'specialty': 'dietitian'}}))

        status, slots = call(self.app, '/api/v1/nutrition-plan/professionals/prof-1/slots?date=2026-12-10', token='fit.token')
        self.assertEqual(status, 200)
        self.assertEqual(slots['items'][0]['id'], 'slot-1')
        self.assertEqual(fit_partner.calls[-1], ('/partner/professionals/prof-1/slots', {'query': {'date': '2026-12-10'}}))
        self.assertEqual(call(self.app, '/api/v1/nutrition-plan/professionals/missing/slots', token='fit.token')[0], 404)

        status, bookings = call(self.app, '/api/v1/nutrition-plan/bookings?status=confirmed', token='fit.token')
        self.assertEqual(status, 200)
        self.assertEqual(bookings['items'][0]['id'], 'book-1')
        self.assertEqual(fit_partner.calls[-1], ('/partner/bookings', {'query': {'status': 'confirmed'}}))

        fit_partner.responses['/partner/bookings'] = (201, {'id': 'book-2', 'status': 'pending'})
        status, created = call(self.app, '/api/v1/nutrition-plan/bookings', method='POST',
                               body={'professional_id': 'prof-1', 'slot_id': 'slot-1'}, token='fit.token')
        self.assertEqual(status, 201)
        self.assertEqual(created['id'], 'book-2')
        self.assertEqual(call(self.app, '/api/v1/nutrition-plan/bookings', method='POST', body={}, token='fit.token')[0], 422)

    def test_restaurant_search_and_location_suggestions_from_walking_trails(self):
        trails = [{
            'id': 'trail-1', 'title': 'Jelajah Yogyakarta', 'area': 'Yogyakarta', 'distance_m': 1250,
            'stops': [
                {'id': 'stop-1', 'place_name': 'Pasar Beringharjo', 'latitude': -7.798, 'longitude': 110.365, 'food_ids': ['gudeg-1']},
                {'id': 'stop-2', 'place_name': 'Alun-alun Kidul', 'latitude': -7.811, 'longitude': 110.363, 'food_ids': []},
            ],
        }]
        self.eat.responses['/walking-trails'] = (200, {'data': trails})
        status, product = call(self.app, '/api/v1/manual-products', method='POST',
                               body={'name': 'Gudeg', 'basis': 'MASS', 'nutrientsPer100': {'energy': 180}},
                               token='test.jwt.token')
        self.assertEqual(status, 201)
        plan_payload = {
            'id': 'plan-eat-1', 'date': '2026-12-06', 'slot': 'MAKAN_SIANG', 'title': 'Gudeg Jogja',
            'items': [{'productId': product['id'], 'productName': 'Gudeg', 'quantity': 100, 'unit': 'g',
                       'source': 'USER_ENTERED'}],
            'version': 0, 'status': 'PLANNED',
        }
        status, sync_res = call(self.app, '/api/v1/sync', method='POST',
                                body={'operations': [{'opId': 'op-plan-eat', 'entityType': 'MEAL_PLAN',
                                                      'entityId': 'plan-eat-1', 'op': 'CREATE', 'baseVersion': 0,
                                                      'payload': plan_payload}]}, token='test.jwt.token')
        self.assertEqual(status, 200)
        self.assertEqual(sync_res[0]['status'], 'ACCEPTED')
        status, suggestions = call(self.app, '/api/v1/restaurants/locations?q=Yog', token='test.jwt.token')
        self.assertEqual(status, 200)
        self.assertEqual(suggestions, [{'title': 'Yogyakarta', 'kind': 'Area AmbatuEat'}])
        status, manual = call(self.app, '/api/v1/restaurants/search', method='POST',
                              body={'planId': 'plan-eat-1', 'location': {'kind': 'MANUAL', 'text': 'Beringharjo'}},
                              token='test.jwt.token')
        self.assertEqual(status, 200)
        self.assertEqual(len(manual), 1)
        self.assertEqual(manual[0]['name'], 'Pasar Beringharjo')
        self.assertEqual(manual[0]['matchedMenu'], 'Gudeg')
        status, gps = call(self.app, '/api/v1/restaurants/search', method='POST',
                           body={'planId': 'plan-eat-1', 'location': {'kind': 'GPS', 'latitude': -7.810, 'longitude': 110.363}},
                           token='test.jwt.token')
        self.assertEqual(status, 200)
        self.assertEqual([item['id'] for item in gps], ['stop-2', 'stop-1'])
        self.assertIn('m', gps[0]['distanceLabel'])
        self.assertEqual(call(self.app, '/api/v1/restaurants/search', method='POST',
                              body={'planId': 'plan-eat-1', 'location': {'kind': 'GPS'}}, token='test.jwt.token')[0], 422)

    def test_local_auth_standalone_and_optional_ambatufit_link(self):
        client = IntegrationClient('http://127.0.0.1:8090', 'service-only-key')
        client.http.request = lambda path, query=None, **opts: call(
            self.bridge, path + ('?' + urlencode(query) if query else ''),
            key=client.http.headers['X-Integration-Key'], **opts,
        )
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        db = Database(Path(temp.name) / 'local.sqlite3')
        app = Application(db, LocalIdentity(db), Catalog(db, None, None),
                          Ambatufit(client), Ambatueat(client), integration=client)
        # Registration and login succeed even if AmbatuFit is failing with 500.
        self.fit.responses['/auth/register'] = (500, {'error': {'code': 'INTERNAL_SERVER_ERROR'}})
        self.fit.responses['/auth/login'] = (500, {})
        status, session = call(app, '/api/v1/auth/register', method='POST',
                               body={'name': 'Sari', 'email': 'sari.local@example.test', 'password': 'Password1'})
        self.assertEqual(status, 201)
        token = session['token']
        self.assertEqual(call(app, '/api/v1/auth/ambatufit', token=token), (200, {'linked': False}))
        self.assertEqual(call(app, '/api/v1/nutrition-plan', token=token), (200, None))
        # Wrong partner credentials return 422 (never 401) so local Nourish session remains intact.
        self.fit.responses['/auth/login'] = (401, {})
        status, wrong = call(app, '/api/v1/auth/ambatufit/link', method='POST', token=token,
                             body={'email': USER['email'], 'password': 'WrongPassword'})
        self.assertEqual(status, 422)
        self.assertIn('password', wrong['data'])
        # Valid partner credentials link AmbatuFit and expose Nutrition Plan.
        self.fit.responses['/auth/login'] = (200, {'access_token': 'linked.fit.jwt', 'token_type': 'bearer', 'user': USER})
        self.fit.responses['/plans'] = (200, {'items': [{
            'id': 'plan-linked', 'version': 1, 'status': 'active', 'updated_at': '2026-12-06T08:00:00Z',
            'nutrition': {'targets': {'daily_calories_kcal': 2000, 'protein_g': 65, 'carbs_g': 250, 'fat_g': 60}},
        }], 'total': 1})
        status, linked = call(app, '/api/v1/auth/ambatufit/link', method='POST', token=token,
                              body={'email': USER['email'], 'password': 'TestOnly123'})
        self.assertEqual(status, 200)
        self.assertTrue(linked['linked'])
        self.assertEqual(linked['email'], USER['email'])
        self.assertNotIn('access_token', linked)
        status, plan = call(app, '/api/v1/nutrition-plan', token=token)
        self.assertEqual((status, plan['planId']), (200, 'plan-linked'))
        # Expired linked partner token turns into 502 PARTNER_UNAVAILABLE instead of logging user out (401).
        self.fit.responses['/plans'] = (401, {})
        status, expired_err = call(app, '/api/v1/nutrition-plan', token=token)
        self.assertEqual((status, expired_err['code']), (502, 'PARTNER_UNAVAILABLE'))
        self.assertEqual(call(app, '/api/v1/auth/me', token=token)[0], 200)
        # Unlink clears the partner link.
        self.fit.responses['/auth/logout'] = (200, {'revoked': True})
        self.assertEqual(call(app, '/api/v1/auth/ambatufit/link', method='DELETE', token=token), (200, {'linked': False}))
        self.assertEqual(call(app, '/api/v1/nutrition-plan', token=token), (200, None))

    def test_partner_generic_estimate(self):
        self.app.partner_key = 'partner-secret-key'
        self.assertEqual(call(self.app, '/api/v1/partner/products/generic-estimate', method='POST',
                              body={'query': 'Mi Instan'})[0], 401)

        def call_partner(body):
            payload = json.dumps(body).encode()
            env = {}
            setup_testing_defaults(env)
            env.update(REQUEST_METHOD='POST', PATH_INFO='/api/v1/partner/products/generic-estimate',
                       QUERY_STRING='', CONTENT_LENGTH=str(len(payload)), CONTENT_TYPE='application/json',
                       HTTP_X_API_KEY='partner-secret-key')
            env['wsgi.input'] = io.BytesIO(payload)
            statuses = []
            resp = b''.join(self.app(env, lambda s, _: statuses.append(int(s.split()[0]))))
            return statuses[0], json.loads(resp) if resp else None

        status, product = call_partner({'query': 'Mi Instan'})
        self.assertEqual(status, 200)
        self.assertEqual(product['basis'], 'MASS')
        self.assertEqual(product['source'], 'GENERIC_ESTIMATE')
        self.assertIn('energy', product['nutrientsPer100'])
        self.assertIn('protein', product['nutrientsPer100'])
        self.assertIn('carbohydrate', product['nutrientsPer100'])
        self.assertIn('fat', product['nutrientsPer100'])
        with self.db.connection() as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM generic_products').fetchone()[0], 0)

        status, not_found = call_partner({'query': 'Makanan Fiktif Xylophone'})
        self.assertEqual(status, 404)
        self.assertEqual(not_found['code'], 'NOT_FOUND')

    def test_partner_nutrition_plan_without_user_login(self):
        client = IntegrationClient('http://127.0.0.1:8090', 'service-only-key')
        client.http.request = lambda path, query=None, **opts: call(
            self.bridge, path + ('?' + urlencode(query) if query else ''),
            key=client.http.headers['X-Integration-Key'], **opts,
        )
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        db = Database(Path(temp.name) / 'partner_plan.sqlite3')
        app = Application(db, LocalIdentity(db), Catalog(db, None, None),
                          Ambatufit(client), Ambatueat(client), integration=client)
        self.fit.responses['/auth/register'] = (500, {})
        _, session = call(app, '/api/v1/auth/register', method='POST',
                          body={'name': 'Budi', 'email': 'budi.local@example.test', 'password': 'Password1'})
        token = session['token']
        self.bridge.fit_partner = StubProvider({
            '/partner/nutrition-plan': (200, {
                'plan_id': 'plan-800e94ffd9eb',
                'user_ref': 'u-demo-001',
                'version': 1,
                'status': 'active',
                'safety_level': 'review_recommended',
                'safety_notes': ['Perlu konsultasi ahli gizi.'],
                'targets': {'daily_calories_kcal': 2000, 'protein_g': 65, 'carbs_g': 260, 'fat_g': 60},
                'recommended_professionals': [{
                    'id': 'pro-diet-001',
                    'display_name': 'Siti Aminah, S.Gz, RD',
                    'specialty': 'dietitian',
                    'description': 'Ahli gizi kebugaran.',
                    'is_active': True,
                }],
                'updated_at': '2026-12-09T15:03:25.069705Z',
            }),
        })
        status, plan = call(app, '/api/v1/nutrition-plan', token=token)
        self.assertEqual(status, 200)
        self.assertEqual(plan['planId'], 'plan-800e94ffd9eb')
        status, targets = call(app, '/api/v1/consumption/daily-targets', token=token)
        self.assertEqual(status, 200)
        self.assertEqual(targets['energy'], {'value': 2000, 'source': 'NUTRITION_PLAN'})
        status, offer = call(app, '/api/v1/nutrition-plan/booking-offer', token=token)
        self.assertEqual(status, 200)
        self.assertTrue(offer['recommended'])
        self.assertEqual(offer['professionals'][0]['id'], 'pro-diet-001')

