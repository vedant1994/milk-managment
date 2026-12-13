from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
import sqlite3
import tempfile
from unittest.mock import patch
import json
import re
import uuid

from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from .models import MilkEntry, UserMilkSettings


class AuthAndPasswordResetTests(TestCase):
    def test_register_creates_user_and_milk_settings(self):
        resp = self.client.post(reverse('register'), {
            'username': 'dairyuser',
            'first_name': 'Aarav',
            'email': 'aarav@example.com',
            'password1': 'StrongMilkPass123!',
            'password2': 'StrongMilkPass123!',
        })
        self.assertRedirects(resp, reverse('dashboard'))
        user = User.objects.get(username='dairyuser')
        self.assertTrue(UserMilkSettings.objects.filter(user=user).exists())

    def test_duplicate_username_and_race_integrity_error_handled_cleanly(self):
        User.objects.create_user(username='Shiv', email='shiv@example.com', password='Password123!')
        resp = self.client.post(reverse('register'), {
            'username': 'shiv',
            'first_name': 'Shiv',
            'email': 'other@example.com',
            'password1': 'StrongMilkPass123!',
            'password2': 'StrongMilkPass123!',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'already exists')

        with patch('tracker.forms.RegisterForm.save', side_effect=IntegrityError('UNIQUE constraint failed')):
            race_resp = self.client.post(reverse('register'), {
                'username': 'newuser_race',
                'first_name': 'Race',
                'email': 'race@example.com',
                'password1': 'StrongMilkPass123!',
                'password2': 'StrongMilkPass123!',
            })
        self.assertEqual(race_resp.status_code, 200)
        self.assertContains(race_resp, 'already exists')

    def test_login_logout_and_forgot_password_flow(self):
        user = User.objects.create_user(
            username='resetuser',
            email='reset@example.com',
            password='OldPassword123!',
        )
        # Logout requires POST
        self.client.force_login(user)
        logout_resp = self.client.post(reverse('logout'))
        self.assertRedirects(logout_resp, reverse('login'))

        # Forgot password sends email with reset link
        reset_resp = self.client.post(reverse('password_reset'), {'email': 'reset@example.com'})
        self.assertRedirects(reset_resp, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].body
        match = re.search(r'(/accounts/reset/[^/\s]+/[^/\s]+/)', body)
        self.assertIsNotNone(match)

        # Follow reset link and confirm new password
        confirm_url = match.group(1)
        get_confirm = self.client.get(confirm_url, follow=True)
        self.assertEqual(get_confirm.status_code, 200)
        set_resp = self.client.post(get_confirm.request['PATH_INFO'], {
            'new_password1': 'NewMilkPass456!',
            'new_password2': 'NewMilkPass456!',
        })
        self.assertRedirects(set_resp, reverse('password_reset_complete'))

        self.assertTrue(self.client.login(username='resetuser', password='NewMilkPass456!'))


class SyncApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='alice', email='alice@example.com', password='Password123!')
        self.other = User.objects.create_user(username='bob', email='bob@example.com', password='Password123!')

    def test_unauthenticated_api_returns_401_json(self):
        resp = self.client.get(reverse('api_entries'))
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.json()['error'], 'Authentication required')

    def test_batch_sync_upsert_idempotency_and_delete(self):
        self.client.force_login(self.user)
        entry_uuid = str(uuid.uuid4())
        op_id_1 = str(uuid.uuid4())

        # Create via sync
        resp = self.client.post(
            reverse('api_sync'),
            data=json.dumps({
                'operations': [
                    {
                        'op_id': op_id_1,
                        'action': 'upsert',
                        'client_uuid': entry_uuid,
                        'payload': {
                            'date': '2026-12-10',
                            'session': 'morning',
                            'milk_type': 'Buffalo',
                            'quantity_liters': '1.50',
                            'rate_per_liter': '70.00',
                            'total_amount': '105.00',
                            'is_paid': False,
                            'notes': 'Offline entry',
                        },
                    }
                ]
            }),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn(op_id_1, data['synced_op_ids'])
        self.assertEqual(len(data['entries']), 1)
        self.assertEqual(data['entries'][0]['total_amount'], 105.0)

        # Replay update with same client_uuid (idempotent)
        op_id_2 = str(uuid.uuid4())
        resp2 = self.client.post(
            reverse('api_sync'),
            data=json.dumps({
                'operations': [
                    {
                        'op_id': op_id_2,
                        'action': 'upsert',
                        'client_uuid': entry_uuid,
                        'payload': {
                            'date': '2026-12-10',
                            'session': 'morning',
                            'milk_type': 'Buffalo',
                            'quantity_liters': '2.00',
                            'rate_per_liter': '70.00',
                            'total_amount': '140.00',
                            'is_paid': True,
                            'notes': 'Updated offline',
                        },
                    }
                ]
            }),
            content_type='application/json',
        )
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(MilkEntry.objects.filter(user=self.user, is_deleted=False).count(), 1)
        self.assertEqual(MilkEntry.objects.get(client_uuid=entry_uuid).total_amount, Decimal('140.00'))

        # Another user cannot overwrite Alice's client_uuid
        self.client.force_login(self.other)
        op_id_bob = str(uuid.uuid4())
        resp_bob = self.client.post(
            reverse('api_sync'),
            data=json.dumps({
                'operations': [{
                    'op_id': op_id_bob,
                    'action': 'upsert',
                    'client_uuid': entry_uuid,
                    'payload': {'date': '2026-12-10', 'quantity_liters': '1', 'rate_per_liter': '50'},
                }]
            }),
            content_type='application/json',
        )
        self.assertEqual(resp_bob.status_code, 200)
        self.assertEqual(resp_bob.json()['synced_op_ids'], [])
        self.assertEqual(len(resp_bob.json()['errors']), 1)

        # Alice deletes entry via sync
        self.client.force_login(self.user)
        op_id_3 = str(uuid.uuid4())
        resp3 = self.client.post(
            reverse('api_sync'),
            data=json.dumps({
                'operations': [{'op_id': op_id_3, 'action': 'delete', 'client_uuid': entry_uuid}]
            }),
            content_type='application/json',
        )
        self.assertEqual(resp3.status_code, 200)
        self.assertEqual(len(resp3.json()['entries']), 0)
        self.assertTrue(MilkEntry.objects.get(client_uuid=entry_uuid).is_deleted)

    def test_duplicate_slot_prevents_duplicate_records(self):
        self.client.force_login(self.user)
        uuid1 = str(uuid.uuid4())
        uuid2 = str(uuid.uuid4())

        self.client.post(
            reverse('api_sync'),
            data=json.dumps({
                'operations': [{
                    'op_id': str(uuid.uuid4()),
                    'action': 'upsert',
                    'client_uuid': uuid1,
                    'payload': {
                        'date': '2026-12-12',
                        'session': 'morning',
                        'milk_type': 'Cow',
                        'quantity_liters': '1.00',
                        'rate_per_liter': '60.00',
                        'total_amount': '60.00',
                    },
                }]
            }),
            content_type='application/json',
        )
        # Second sync with a different UUID for the same (user, date, session, milk_type)
        # updates the existing slot cleanly without creating a duplicate row.
        resp = self.client.post(
            reverse('api_sync'),
            data=json.dumps({
                'operations': [{
                    'op_id': str(uuid.uuid4()),
                    'action': 'upsert',
                    'client_uuid': uuid2,
                    'payload': {
                        'date': '2026-12-12',
                        'session': 'morning',
                        'milk_type': 'Cow',
                        'quantity_liters': '1.50',
                        'rate_per_liter': '60.00',
                        'total_amount': '90.00',
                    },
                }]
            }),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200)
        active = MilkEntry.objects.filter(user=self.user, is_deleted=False)
        self.assertEqual(active.count(), 1)
        self.assertEqual(active.first().quantity_liters, Decimal('1.50'))


class ExportAndPwaTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='exporter', email='exp@example.com', password='Password123!')
        self.client.force_login(self.user)
        MilkEntry.objects.create(
            user=self.user,
            date=date(2026, 12, 1),
            session='morning',
            milk_type='Cow',
            quantity_liters=Decimal('1.50'),
            rate_per_liter=Decimal('60.00'),
            total_amount=Decimal('90.00'),
            is_paid=True,
            notes='Morning delivery',
        )
        MilkEntry.objects.create(
            user=self.user,
            date=date(2026, 12, 2),
            session='evening',
            milk_type='Buffalo',
            quantity_liters=Decimal('1.00'),
            rate_per_liter=Decimal('70.00'),
            total_amount=Decimal('70.00'),
            is_paid=False,
            notes='Evening extra',
        )

    def test_excel_export_returns_valid_workbook(self):
        resp = self.client.get(reverse('export_excel'), {'month': '2026-12'})
        self.assertEqual(resp.status_code, 200)
        self.assertIn('spreadsheetml.sheet', resp['Content-Type'])
        wb = load_workbook(BytesIO(resp.content))
        ws = wb.active
        self.assertIn('December 2026', ws['A1'].value)
        self.assertEqual(ws['D4'].value, 2.5)
        self.assertEqual(ws['F4'].value, 160.0)
        self.assertEqual(ws['A9'].value, 'TOTAL')

    def test_pdf_export_returns_valid_pdf(self):
        resp = self.client.get(reverse('export_pdf'), {'month': '2026-12'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'application/pdf')
        self.assertTrue(resp.content.startswith(b'%PDF-'))
        self.assertGreater(len(resp.content), 1000)

    def test_pwa_manifest_service_worker_and_offline_route(self):
        manifest_resp = self.client.get(reverse('manifest'))
        self.assertEqual(manifest_resp.status_code, 200)
        self.assertIn('application/manifest+json', manifest_resp['Content-Type'])
        manifest_data = json.loads(manifest_resp.content.decode('utf-8'))
        self.assertEqual(manifest_data['display'], 'standalone')
        self.assertGreaterEqual(len(manifest_data['icons']), 1)
        self.assertEqual(manifest_data['icons'][0]['type'], 'image/svg+xml')

        sw_resp = self.client.get(reverse('service_worker'))
        self.assertEqual(sw_resp.status_code, 200)
        self.assertEqual(sw_resp['Service-Worker-Allowed'], '/')
        self.assertIn('milk-hisab-static-v3', sw_resp.content.decode('utf-8'))

        offline_resp = self.client.get(reverse('offline'))
        self.assertEqual(offline_resp.status_code, 200)

        health_resp = self.client.get(reverse('api_health'), {'db': '1'})
        self.assertEqual(health_resp.status_code, 200)
        self.assertTrue(health_resp.json()['db_ok'])


class SecurityAuditTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username='secuser',
            email='sec@example.com',
            password='StrongPassword123!',
        )

    def tearDown(self):
        cache.clear()

    def test_weak_password_rejected_and_password_is_hashed(self):
        resp = self.client.post(reverse('register'), {
            'username': 'weakuser',
            'email': 'weak@example.com',
            'password1': '123456',
            'password2': '123456',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username='weakuser').exists())
        self.assertNotEqual(self.user.password, 'StrongPassword123!')
        self.assertTrue(self.user.password.startswith('pbkdf2_sha256$'))

    def test_login_lockout_after_repeated_failures(self):
        for _ in range(5):
            r = self.client.post(reverse('login'), {
                'username': 'secuser',
                'password': 'WrongPassword!',
            })
            self.assertEqual(r.status_code, 200)

        blocked = self.client.post(reverse('login'), {
            'username': 'secuser',
            'password': 'StrongPassword123!',
        })
        self.assertEqual(blocked.status_code, 429)
        self.assertContains(blocked, 'Too many failed login attempts', status_code=429)

    def test_private_pages_no_store_and_db_not_public_and_admin_blocked(self):
        # Anonymous users cannot access private pages
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 302)
        self.assertEqual(self.client.get(reverse('settings')).status_code, 302)
        self.assertEqual(self.client.get(reverse('export_excel')).status_code, 302)
        self.assertEqual(self.client.get(reverse('export_pdf')).status_code, 302)

        # Direct database file access returns 404
        self.assertEqual(self.client.get('/db.sqlite3').status_code, 404)

        # Normal user blocked from Django admin
        self.client.force_login(self.user)
        admin_resp = self.client.get('/admin/')
        self.assertEqual(admin_resp.status_code, 302)

        # Authenticated HTML sets no-store header for back-button safety
        dash_resp = self.client.get(reverse('dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertIn('no-store', dash_resp['Cache-Control'])

    def test_csrf_enforced_and_sql_injection_inputs_safe(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        csrf_resp = csrf_client.post(
            reverse('api_sync'),
            data=json.dumps({'operations': []}),
            content_type='application/json',
        )
        self.assertEqual(csrf_resp.status_code, 403)

        # SQL injection string in month/export parameters does not crash or leak data
        self.client.force_login(self.user)
        sqli_resp = self.client.get(reverse('api_entries'), {'month': "2026-12' OR '1'='1"})
        self.assertEqual(sqli_resp.status_code, 200)

    def test_sync_conflict_resolution_keeps_newer_server_record(self):
        entry_uuid = uuid.uuid4()
        entry = MilkEntry.objects.create(
            user=self.user,
            client_uuid=entry_uuid,
            date=date(2026, 12, 11),
            session='morning',
            milk_type='Cow',
            quantity_liters=Decimal('2.00'),
            rate_per_liter=Decimal('60.00'),
            total_amount=Decimal('120.00'),
            notes='Newer server edit',
        )
        stale_ts = (entry.updated_at - timedelta(minutes=10)).isoformat()

        self.client.force_login(self.user)
        op_id = str(uuid.uuid4())
        resp = self.client.post(
            reverse('api_sync'),
            data=json.dumps({
                'operations': [{
                    'op_id': op_id,
                    'action': 'upsert',
                    'client_uuid': str(entry_uuid),
                    'updated_at': stale_ts,
                    'payload': {
                        'date': '2026-12-11',
                        'quantity_liters': '1.00',
                        'rate_per_liter': '60.00',
                        'total_amount': '60.00',
                        'notes': 'Stale offline edit',
                    },
                }]
            }),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn(op_id, body['synced_op_ids'])
        self.assertEqual(len(body['conflicts']), 1)
        entry.refresh_from_db()
        self.assertEqual(entry.quantity_liters, Decimal('2.00'))
        self.assertEqual(entry.notes, 'Newer server edit')

    def test_api_rate_limiting_blocks_excessive_requests(self):
        self.client.force_login(self.user)
        for _ in range(60):
            r = self.client.get(reverse('api_entries'))
            self.assertEqual(r.status_code, 200)
        throttled = self.client.get(reverse('api_entries'))
        self.assertEqual(throttled.status_code, 429)

    def test_revoke_other_sessions_logs_out_other_devices(self):
        device1 = Client()
        device2 = Client()
        self.assertTrue(device1.login(username='secuser', password='StrongPassword123!'))
        self.assertTrue(device2.login(username='secuser', password='StrongPassword123!'))

        resp = device1.post(reverse('revoke_other_sessions'))
        self.assertRedirects(resp, reverse('settings'))

        # device1 stays logged in; device2 is logged out
        self.assertEqual(device1.get(reverse('dashboard')).status_code, 200)
        self.assertEqual(device2.get(reverse('dashboard')).status_code, 302)

    def test_backup_db_command_creates_valid_sqlite_backup(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with self.settings(DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': str(Path(tmpdir) / 'src.sqlite3')}}):
                src_path = Path(tmpdir) / 'src.sqlite3'
                conn = sqlite3.connect(str(src_path))
                conn.execute('CREATE TABLE test_t (id INTEGER PRIMARY KEY, val TEXT)')
                conn.execute("INSERT INTO test_t (val) VALUES ('milk_ok')")
                conn.commit()
                conn.close()

                out_dir = Path(tmpdir) / 'backups'
                call_command('backup_db', output_dir=str(out_dir), keep=2)
                backups = list(out_dir.glob('milk_hisab_*.sqlite3'))
                self.assertEqual(len(backups), 1)
                bconn = sqlite3.connect(str(backups[0]))
                row = bconn.execute('SELECT val FROM test_t').fetchone()
                bconn.close()
                self.assertEqual(row[0], 'milk_ok')


class LanguageAndResponsiveTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='languser',
            email='lang@example.com',
            password='Password123!',
        )

    def test_switch_language_gujarati_hindi_english_and_open_redirect_protection(self):
        # Switch to Gujarati
        resp_gu = self.client.post(reverse('set_language'), {
            'lang': 'gu',
            'next': reverse('login'),
        })
        self.assertRedirects(resp_gu, reverse('login'))
        self.assertEqual(resp_gu.cookies['milk_hisab_lang'].value, 'gu')
        login_gu = self.client.get(reverse('login'))
        self.assertContains(login_gu, 'દૂધ હિસાબ')
        self.assertContains(login_gu, 'lang="gu"')

        # Switch to Hindi while logged in and check dashboard mobile + desktop markup
        self.client.force_login(self.user)
        resp_hi = self.client.post(reverse('set_language'), {
            'lang': 'hi',
            'next': reverse('dashboard'),
        })
        self.assertRedirects(resp_hi, reverse('dashboard'))
        dash_hi = self.client.get(reverse('dashboard'))
        self.assertContains(dash_hi, 'दूध हिसाब')
        self.assertContains(dash_hi, 'entriesMobileList')
        self.assertContains(dash_hi, 'mobile-action-bar')

        # Open redirect URL is rejected cleanly and invalid lang falls back to English
        resp_evil = self.client.post(reverse('set_language'), {
            'lang': 'xx',
            'next': 'https://evil.example/steal',
        })
        self.assertEqual(resp_evil.status_code, 302)
        self.assertEqual(resp_evil['Location'], '/')
        self.assertEqual(resp_evil.cookies['milk_hisab_lang'].value, 'en')


class QueryOptimizationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='optuser', email='opt@example.com', password='Password123!')
        for day in range(1, 36):
            MilkEntry.objects.create(
                user=self.user,
                date=date(2026, 11, day) if day <= 30 else date(2026, 12, day - 30),
                session='morning',
                milk_type='Cow',
                quantity_liters=Decimal('1.00'),
                rate_per_liter=Decimal('60.00'),
                total_amount=Decimal('60.00'),
                is_paid=(day % 2 == 0),
            )

    def test_sql_aggregation_summary_and_pagination_and_explain(self):
        from .services import build_entries_queryset, get_period_summary

        # Dashboard loads summary with a single SQL aggregate() query
        with self.assertNumQueries(1):
            summary = get_period_summary(self.user, month_str='2026-11')
        self.assertEqual(summary['entry_count'], 30)
        self.assertEqual(summary['total_liters'], Decimal('30.00'))
        self.assertEqual(summary['total_amount'], Decimal('1800.00'))
        self.assertEqual(summary['paid_amount'], Decimal('900.00'))
        self.assertEqual(summary['unpaid_amount'], Decimal('900.00'))

        # Query plan inspection runs cleanly
        qs, _, _, _ = build_entries_queryset(self.user, month_str='2026-11')
        plan = qs.explain()
        self.assertTrue(len(plan) > 0)

        # API pagination returns 30 records per page
        self.client.force_login(self.user)
        resp = self.client.get(reverse('api_entries'), {'month': 'all', 'page': '1', 'page_size': '30'})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data['entries']), 30)
        self.assertEqual(data['pagination']['total_count'], 35)
        self.assertEqual(data['pagination']['num_pages'], 2)
        self.assertTrue(data['pagination']['has_next'])


class LandingPageTests(TestCase):
    def test_landing_page_zero_images_multilang_and_auth_redirect(self):
        # Anonymous visitor sees public landing page with zero <img> tags
        resp = self.client.get(reverse('home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Track Your Daily Milk Usage')
        self.assertNotContains(resp, '<img')

        # Gujarati & Hindi landing pages render cleanly
        self.client.post(reverse('set_language'), {'lang': 'gu', 'next': reverse('home')})
        gu_resp = self.client.get(reverse('home'))
        self.assertContains(gu_resp, 'કાગળ વગર રોજનું દૂધ')
        self.assertNotContains(gu_resp, '<img')

        self.client.post(reverse('set_language'), {'lang': 'hi', 'next': reverse('home')})
        hi_resp = self.client.get(reverse('home'))
        self.assertContains(hi_resp, 'कागज़ के बिना रोज़ का दूध')
        self.assertNotContains(hi_resp, '<img')

        # Signed-in users visiting '/' redirect straight to /dashboard/
        user = User.objects.create_user(username='landuser', email='land@example.com', password='Password123!')
        self.client.force_login(user)
        auth_resp = self.client.get(reverse('home'))
        self.assertRedirects(auth_resp, reverse('dashboard'))


class PublicPagesAndGuidesTests(TestCase):
    def test_all_public_approval_pages_render_without_images_or_broken_links(self):
        from .guides_data import ARTICLES

        routes = [
            reverse('home'),
            reverse('features'),
            reverse('guides'),
            reverse('about'),
            reverse('contact'),
            reverse('privacy_policy'),
            reverse('terms'),
            reverse('login'),
            reverse('register'),
        ]
        for article in ARTICLES:
            routes.append(reverse('guide_detail', kwargs={'slug': article['slug']}))

        for url in routes:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'Route failed: {url}')
            self.assertNotContains(resp, '<img', msg_prefix=f'Unexpected <img> on {url}')

        # Verify every internal link rendered on home resolves with status 200
        home_html = self.client.get(reverse('home')).content.decode('utf-8')
        internal_hrefs = set(re.findall(r'href="(/[^"]*)"', home_html))
        for href in internal_hrefs:
            if href.startswith('/static/') or href == '/manifest.webmanifest':
                continue
            r = self.client.get(href)
            self.assertEqual(r.status_code, 200, f'Broken internal link: {href}')

        # Unknown guide returns 404
        self.assertEqual(self.client.get(reverse('guide_detail', kwargs={'slug': 'does-not-exist'})).status_code, 404)

    def test_contact_page_shows_direct_email_without_form(self):
        resp = self.client.get(reverse('contact'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'dudhehisab@gmail.com')
        self.assertContains(resp, 'mailto:dudhehisab@gmail.com')
        self.assertNotContains(resp, 'Get in Touch')
        self.assertNotContains(resp, 'Send Message')
        self.assertNotContains(resp, 'name="message"')

    def test_adsense_on_public_content_pages_only_and_ads_txt(self):
        from django.contrib.auth.models import User
        from .guides_data import ARTICLES

        adsense_src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6532475472595741'
        content_urls = [
            reverse('home'),
            reverse('features'),
            reverse('guides'),
            reverse('guide_detail', kwargs={'slug': ARTICLES[0]['slug']}),
            reverse('about'),
        ]
        for url in content_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, adsense_src)

        no_ad_public_urls = [
            reverse('contact'),
            reverse('privacy_policy'),
            reverse('terms'),
            reverse('login'),
            reverse('register'),
            reverse('offline'),
        ]
        for url in no_ad_public_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertNotContains(resp, adsense_src)

        user = User.objects.create_user(username='adcheck', password='Password123!')
        self.client.force_login(user)
        for url in [reverse('dashboard'), reverse('settings')]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertNotContains(resp, adsense_src)

        ads_txt = self.client.get(reverse('ads_txt'))
        self.assertEqual(ads_txt.status_code, 200)
        self.assertIn('text/plain', ads_txt['Content-Type'])
        self.assertContains(ads_txt, 'google.com, pub-6532475472595741, DIRECT, f08c47fec0942fa0')

    def test_no_multiline_template_tags_and_pdf_xml_escape_and_email_setting(self):
        from pathlib import Path
        from django.conf import settings
        from django.contrib.auth.models import User
        from .models import UserMilkSettings

        # Ensure no Prettier/formatter line-wrapped Django template tags break rendering
        pattern = re.compile(r'\{\{[^}]*\n[^}]*\}\}|\{%[^%]*\n[^%]*%\}')
        for tpl in sorted(Path(settings.BASE_DIR, 'templates').rglob('*')):
            if tpl.is_file():
                content = tpl.read_text(encoding='utf-8')
                self.assertIsNone(
                    pattern.search(content),
                    f'Multi-line Django template tag found in {tpl}',
                )

        # Standard Django EMAIL_BACKEND must be configured (not invalid MAILERS)
        self.assertTrue(bool(settings.EMAIL_BACKEND))

        # Rendered dashboard & landing contain zero raw Django braces '{{' or '}}' outside JSON script
        def assert_no_raw_django_tags(html_bytes):
            cleaned = re.sub(
                r'<script id="milkI18nData" type="application/json">.*?</script>',
                '',
                html_bytes.decode('utf-8'),
                flags=re.S,
            )
            self.assertNotIn('{{', cleaned)
            self.assertNotIn('}}', cleaned)

        home_resp = self.client.get(reverse('home'))
        assert_no_raw_django_tags(home_resp.content)

        user = User.objects.create_user(
            username='vedant_test',
            first_name='Ram & Sons <Dairy>',
            email='ram@example.com',
            password='Password123!',
        )
        UserMilkSettings.objects.filter(user=user).update(vendor_name='Patel & Co <Milk>')
        self.client.force_login(user)

        dash_resp = self.client.get(reverse('dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, 'Ram &amp; Sons &lt;Dairy&gt;')
        assert_no_raw_django_tags(dash_resp.content)

        # PDF export handles '&', '<', '>' safely and invalid date_from doesn't crash
        pdf_resp = self.client.get(reverse('export_pdf'), {'date_from': 'bad-date'})
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
