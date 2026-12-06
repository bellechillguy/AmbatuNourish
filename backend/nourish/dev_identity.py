"""Local standalone identity and optional AmbatuFit partner account linking."""
import hashlib
import hmac
import re
import secrets
import sqlite3
import time

from .common import ApiError, invalid, iso, new_id, optional_fields, pending, text
from .db import Database


def unauthorized():
    return ApiError(401, 'UNAUTHORIZED', 'Email, kata sandi, atau sesi tidak valid.')


class _BaseLocalIdentity:
    def __init__(self, db, *, users_table, sessions_table, min_password, session_ttl, store_created_at):
        self.db = db
        self.users_table = users_table
        self.sessions_table = sessions_table
        self.min_password = min_password
        self.session_ttl = session_ttl
        self.store_created_at = store_created_at
        self.dummy_hash = self.password_hash('', secrets.token_hex(16))

    @staticmethod
    def password_hash(password, salt):
        return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()

    @staticmethod
    def token_hash(token):
        return hashlib.sha256(token.encode()).hexdigest()

    def session(self, conn, profile):
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        conn.execute(f'DELETE FROM {self.sessions_table} WHERE expires_at <= ?', (now,))
        conn.execute(
            f'INSERT INTO {self.sessions_table} VALUES (?, ?, ?)',
            (self.token_hash(token), profile['id'], now + self.session_ttl),
        )
        return {'token': token, 'user': profile}

    @staticmethod
    def credentials(body):
        email = text(body.get('email'), 'email', maximum=254).lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
            raise invalid('email', 'Masukkan alamat email yang valid.')
        password = body.get('password')
        if not isinstance(password, str) or not 1 <= len(password) <= 256:
            raise invalid('password')
        return email, password

    def register(self, body):
        email, password = self.credentials(body)
        if len(password) < self.min_password:
            raise invalid('password', f'Gunakan minimal {self.min_password} karakter.')
        profile = {'id': new_id(), 'name': text(body.get('name'), 'name'), 'email': email}
        salt = secrets.token_hex(16)
        digest = self.password_hash(password, salt)
        try:
            with self.db.connection(write=True) as conn:
                if self.store_created_at:
                    conn.execute(
                        f'INSERT INTO {self.users_table} VALUES (?, ?, ?, ?, ?, ?)',
                        (profile['id'], profile['name'], profile['email'], salt, digest, iso()),
                    )
                else:
                    conn.execute(
                        f'INSERT INTO {self.users_table} VALUES (?, ?, ?, ?, ?)',
                        (profile['id'], profile['name'], profile['email'], salt, digest),
                    )
                return self.session(conn, profile)
        except sqlite3.IntegrityError:
            raise invalid('email', 'Email ini sudah terdaftar.') from None

    def login(self, body):
        email, password = self.credentials(body)
        with self.db.connection() as conn:
            row = conn.execute(f'SELECT * FROM {self.users_table} WHERE email = ?', (email,)).fetchone()
        digest = self.password_hash(password, row['salt'] if row else '00' * 16)
        matches = hmac.compare_digest(digest, row['password'] if row else self.dummy_hash)
        if not row or not matches:
            raise unauthorized()
        with self.db.connection(write=True) as conn:
            return self.session(conn, {key: row[key] for key in ('id', 'name', 'email')})

    def profile(self, token):
        if not token:
            raise unauthorized()
        with self.db.connection() as conn:
            result = conn.execute(
                f'''SELECT u.id, u.name, u.email FROM {self.users_table} u
                    JOIN {self.sessions_table} s ON u.id = s.user_id
                    WHERE s.token_hash = ? AND s.expires_at > ?''',
                (self.token_hash(token), int(time.time())),
            ).fetchone()
        if not result:
            raise unauthorized()
        return dict(result)

    def update_profile(self, token, body):
        user = self.profile(token)
        name = text(body.get('name'), 'name')
        with self.db.connection(write=True) as conn:
            conn.execute(f'UPDATE {self.users_table} SET name = ? WHERE id = ?', (name, user['id']))
        return {**user, 'name': name}

    def change_password(self, token, body):
        user = self.profile(token)
        current = body.get('currentPassword')
        if not isinstance(current, str) or not 1 <= len(current) <= 256:
            raise invalid('currentPassword', 'Masukkan kata sandi saat ini.')
        new = body.get('newPassword')
        if not isinstance(new, str) or not self.min_password <= len(new) <= 256:
            raise invalid('newPassword', f'Gunakan minimal {self.min_password} karakter.')
        if current == new:
            raise invalid('newPassword', 'Kata sandi baru harus berbeda dari kata sandi saat ini.')
        with self.db.connection() as conn:
            row = conn.execute(f'SELECT salt, password FROM {self.users_table} WHERE id = ?', (user['id'],)).fetchone()
        digest = self.password_hash(current, row['salt'] if row else '00' * 16)
        if not row or not hmac.compare_digest(digest, row['password']):
            raise invalid('currentPassword', 'Kata sandi saat ini tidak sesuai.')
        salt = secrets.token_hex(16)
        new_digest = self.password_hash(new, salt)
        with self.db.connection(write=True) as conn:
            conn.execute(f'UPDATE {self.users_table} SET salt = ?, password = ? WHERE id = ?', (salt, new_digest, user['id']))
            conn.execute(f'DELETE FROM {self.sessions_table} WHERE user_id = ?', (user['id'],))
        return {'status': 'password_updated', 'message': 'Kata sandi berhasil diperbarui.'}

    def logout(self, token):
        if token:
            with self.db.connection(write=True) as conn:
                conn.execute(f'DELETE FROM {self.sessions_table} WHERE token_hash = ?', (self.token_hash(token),))

    def request_reset(self, body):
        raise pending()


class DevIdentity(_BaseLocalIdentity):
    """Standalone dev identity table stored in a separate SQLite file (used by tests)."""

    def __init__(self, path):
        db = Database(path, migrations=False)
        with db.connection(write=True) as conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
                salt TEXT NOT NULL, password TEXT NOT NULL
            )''')
            conn.execute('''CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), expires_at INTEGER NOT NULL
            )''')
        super().__init__(
            db,
            users_table='users',
            sessions_table='sessions',
            min_password=8,
            session_ttl=86400,
            store_created_at=False,
        )


class LocalIdentity(_BaseLocalIdentity):
    """Primary AmbatuNourish standalone identity in core SQLite + optional AmbatuFit partner link."""

    def __init__(self, db):
        super().__init__(
            db,
            users_table='local_users',
            sessions_table='local_sessions',
            min_password=6,
            session_ttl=86400 * 30,
            store_created_at=True,
        )

    def ambatufit_status(self, owner):
        with self.db.connection() as conn:
            row = conn.execute(
                '''SELECT partner_email, partner_name, linked_at
                   FROM partner_links WHERE owner = ? AND partner = 'ambatufit' ''',
                (owner,),
            ).fetchone()
        if not row:
            return {'linked': False}
        return {
            'linked': True,
            **optional_fields(
                email=row['partner_email'],
                name=row['partner_name'],
                linkedAt=row['linked_at'],
            ),
        }

    def linked_fit_token(self, owner):
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT access_token FROM partner_links WHERE owner = ? AND partner = 'ambatufit'",
                (owner,),
            ).fetchone()
        return row['access_token'] if row else ''

    def link_ambatufit(self, owner, integration, body):
        email, password = self.credentials(body)
        if not integration:
            raise pending()
        try:
            fit_session = integration.request(
                '/identity/login',
                method='POST',
                identity=True,
                body={'email': email, 'password': password},
            )
        except ApiError as error:
            if error.status == 401 or (error.status == 422 and error.code == 'VALIDATION'):
                # Use 422 instead of 401 so a mistyped partner password never logs out the core Nourish session.
                raise invalid('password', 'Email atau kata sandi AmbatuFit tidak cocok.') from None
            raise
        fit_user = fit_session.get('user') or {}
        now = iso()
        with self.db.connection(write=True) as conn:
            conn.execute(
                '''INSERT INTO partner_links (owner, partner, partner_user_id, partner_email, partner_name, access_token, linked_at)
                   VALUES (?, 'ambatufit', ?, ?, ?, ?, ?)
                   ON CONFLICT(owner, partner) DO UPDATE SET
                     partner_user_id=excluded.partner_user_id,
                     partner_email=excluded.partner_email,
                     partner_name=excluded.partner_name,
                     access_token=excluded.access_token,
                     linked_at=excluded.linked_at''',
                (owner, fit_user.get('id'), fit_user.get('email') or email, fit_user.get('name'), fit_session['token'], now),
            )
        return self.ambatufit_status(owner)

    def unlink_ambatufit(self, owner, integration):
        token = self.linked_fit_token(owner)
        if token and integration:
            try:
                integration.request('/identity/logout', method='POST', token=token, identity=True)
            except ApiError:
                pass
        with self.db.connection(write=True) as conn:
            conn.execute("DELETE FROM partner_links WHERE owner = ? AND partner = 'ambatufit'", (owner,))
        return {'linked': False}
