import math
from dataclasses import dataclass
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Optional, Protocol

from .common import choice, number, pending, text


_session = ContextVar('partner_session', default=None)


@contextmanager
def partner_session(owner, token):
    """Keep credentials and fetched plans scoped to one authenticated request."""
    handle = _session.set((owner, token, {}))
    try:
        yield
    finally:
        _session.reset(handle)


class Identity(Protocol):
    def register(self, body: dict) -> dict: ...
    def login(self, body: dict) -> dict: ...
    def profile(self, token: str) -> dict: ...
    def update_profile(self, token: str, body: dict) -> dict: ...
    def change_password(self, token: str, body: dict) -> dict: ...
    def logout(self, token: str) -> None: ...
    def request_reset(self, body: dict) -> None: ...


class SharedIdentity:
    def __init__(self, integration=None):
        self.integration = integration

    def register(self, body):
        if not self.integration:
            raise pending()
        return self.integration.request('/identity/register', method='POST', identity=True, body=body)

    def login(self, body):
        if not self.integration:
            raise pending()
        return self.integration.request('/identity/login', method='POST', identity=True,
                                        body={key: body.get(key) for key in ('email', 'password')})

    def profile(self, token):
        if not self.integration:
            raise pending()
        return self.integration.request('/identity/me', token=token, identity=True)

    def update_profile(self, token, body):
        if not self.integration:
            raise pending()
        return self.integration.request('/identity/me', method='PUT', token=token, identity=True, body=body)

    def change_password(self, token, body):
        if not self.integration:
            raise pending()
        return self.integration.request('/identity/change-password', method='POST', token=token, identity=True, body=body)

    def logout(self, token):
        if not self.integration:
            raise pending()
        self.integration.request('/identity/logout', method='POST', token=token, identity=True)

    def request_reset(self, body):
        # to do: teruskan permintaan reset ke Ambatufit sesuai kontrak recovery.
        raise pending()


@dataclass(frozen=True)
class PlanData:
    display: dict
    rules: tuple
    daily_targets: dict
    conflicts: tuple = ()


class NutritionPartner(Protocol):
    def nutrition_plan(self, owner: str) -> Optional[PlanData]: ...
    def share_consumption(self, owner: str, record: dict, operation: str) -> None: ...
    def booking_offer(self, owner: str) -> Optional[dict]: ...


class Ambatufit:
    def __init__(self, integration=None):
        self.integration = integration

    def nutrition_plan(self, owner):
        session = _session.get()
        if not self.integration or not session or session[0] != owner:
            return None
        _, token, cache = session
        if 'plan' not in cache:
            result = (self.integration.request('/nutrition-plan', token=token, identity=True) if token
                      else self.integration.request('/partner-nutrition-plan'))
            cache['plan'] = PlanData(result['display'], (), result['dailyTargets']) if result else None
        return cache['plan']

    def share_consumption(self, owner, record, operation):
        if not self.integration:
            raise pending()
        session = _session.get()
        if not session or session[0] != owner or not session[1]:
            return False
        if operation != 'CREATE':
            return True
        _, token, _ = session
        snapshot = record.get('snapshot') or {}
        quantity = record.get('quantity') or 1
        unit = record.get('unit') or 'porsi'
        use_unit_portions = unit == 'porsi' and 0 < quantity <= 20
        meal_log = {
            'food_id': (record.get('productId') or record.get('favoriteId') or record['id'])[:64],
            'name': (record.get('title') or 'Konsumsi')[:160],
            'portions': float(quantity) if use_unit_portions else 1.0,
            'portion_unit': 'porsi' if use_unit_portions else f'{quantity:g} {unit}'[:40],
            'provider_id': 'ambatunoutrish',
        }
        for src_key, dst_key in (('energy', 'calories_kcal'), ('protein', 'protein_g'),
                                 ('carbohydrate', 'carbs_g'), ('fat', 'fat_g')):
            value = snapshot.get(src_key)
            if isinstance(value, (int, float)) and value >= 0:
                meal_log[dst_key] = float(value)
        payload = {
            'recorded_at': record['consumedAt'],
            'wellbeing_note': f"Catatan konsumsi AmbatuNourish: {record['title']}"[:2000],
            'symptom_tags': [],
            'meal_logs': [meal_log],
        }
        self.integration.request('/monitoring/entries', method='POST', token=token, identity=True, body=payload)
        return True

    def booking_offer(self, owner):
        session = _session.get()
        if not self.integration or not session or session[0] != owner:
            return None
        _, token, cache = session
        if 'booking_offer' not in cache:
            cache['booking_offer'] = (self.integration.request('/booking-offer', token=token, identity=True) if token
                                      else self.integration.request('/partner-booking-offer'))
        return cache['booking_offer']

    def professional_slots(self, professional_id, query=None):
        if not self.integration:
            raise pending()
        return self.integration.request(f'/professionals/{professional_id}/slots', query=query or None, detail=True)

    def list_bookings(self, query=None):
        if not self.integration:
            raise pending()
        return self.integration.request('/bookings', query=query or None)

    def create_booking(self, body):
        if not self.integration:
            raise pending()
        return self.integration.request('/bookings', method='POST', body=body)


def _haversine_m(lat1, lon1, lat2, lon2):
    radius = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * radius * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _format_distance(meters):
    if meters < 1000:
        return f'{round(meters)} m'
    return f'{meters / 1000:.1f} km'.replace('.', ',')


class RestaurantPartner(Protocol):
    def find(self, owner: str, meal: dict, location: dict) -> list: ...
    def suggest(self, owner: str, query: str) -> list: ...


class Ambatueat:
    def __init__(self, integration=None):
        self.integration = integration

    def find(self, owner, meal, location):
        if not self.integration:
            raise pending()
        kind = choice(location.get('kind'), 'kind', ('GPS', 'MANUAL'))
        if kind == 'GPS':
            lat = number(location.get('latitude'), 'latitude', minimum=-90, maximum=90)
            lon = number(location.get('longitude'), 'longitude', minimum=-180, maximum=180)
            query_text = ''
        else:
            lat = lon = None
            query_text = text(location.get('text'), 'text', maximum=160).casefold()
        trails = self.integration.request('/walking-trails', query={'limit': 100})
        foods = self.integration.request('/regional-foods')
        food_map = {food['id']: food['name'] for food in foods}
        meal_terms = [word for word in (meal.get('title') or '').casefold().split() if len(word) >= 3]
        candidates = []
        seen_stops = set()
        for trail in trails:
            trail_matches = (not query_text or query_text in trail['area'].casefold()
                             or query_text in trail['title'].casefold())
            for stop in trail.get('stops', []):
                if not trail_matches and query_text not in stop['placeName'].casefold():
                    continue
                if stop['id'] in seen_stops:
                    continue
                seen_stops.add(stop['id'])
                names = [food_map[fid] for fid in stop.get('foodIds', []) if fid in food_map]
                matched = [name for name in names if any(term in name.casefold() for term in meal_terms)]
                item = {
                    'id': stop['id'],
                    'name': stop['placeName'],
                    'address': f"{trail['area']} · {trail['title']}",
                    'trailId': trail['id'],
                    'latitude': stop['latitude'],
                    'longitude': stop['longitude'],
                }
                if names:
                    item['matchedMenu'] = ', '.join(matched or names[:3])
                if kind == 'GPS':
                    dist_m = _haversine_m(lat, lon, stop['latitude'], stop['longitude'])
                    item['distanceLabel'] = _format_distance(dist_m)
                    candidates.append(((dist_m, 0 if matched else 1), item))
                else:
                    candidates.append(((0 if matched else 1, trail['distanceM']), item))
        candidates.sort(key=lambda pair: pair[0])
        return [item for _, item in candidates[:20]]

    def suggest(self, owner, query):
        if not self.integration:
            raise pending()
        q = text(query, 'q', maximum=160, optional=True) or ''
        if not q:
            return []
        needle = q.casefold()
        trails = self.integration.request('/walking-trails', query={'limit': 100})
        suggestions, seen = [], set()
        for trail in trails:
            area = trail['area']
            if needle in area.casefold() and area.casefold() not in seen:
                seen.add(area.casefold())
                suggestions.append({'title': area, 'kind': 'Area AmbatuEat'})
            for stop in trail.get('stops', []):
                place = stop['placeName']
                if needle in place.casefold() and place.casefold() not in seen:
                    seen.add(place.casefold())
                    suggestions.append({'title': place, 'kind': f'Titik singgah · {area}'})
            if len(suggestions) >= 15:
                break
        return suggestions[:15]
