from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Campaign, Contact, Delivery
from .services import personalize

LOCMEM = {'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}}


class PersonalizeTests(TestCase):
    def test_placeholders_are_replaced(self):
        c = Contact(name='Anna Berzina', email='anna@example.com')
        self.assertEqual(
            personalize('Hi {first_name} ({name}, {email})', c),
            'Hi Anna (Anna Berzina, anna@example.com)',
        )

    def test_other_braces_are_left_alone(self):
        c = Contact(name='Anna', email='anna@example.com')
        # str.format() would crash or leak data on these
        self.assertEqual(personalize('{} {0} {name.__class__}', c), '{} {0} {name.__class__}')


class ContactApiTests(TestCase):
    def test_add_contact(self):
        r = self.client.post(reverse('api_contact_add'), {'name': 'Janis', 'email': 'JANIS@Example.com '})
        self.assertEqual(r.status_code, 201)
        self.assertTrue(Contact.objects.filter(email='janis@example.com').exists())

    def test_invalid_email_is_rejected(self):
        r = self.client.post(reverse('api_contact_add'), {'name': 'X', 'email': 'not-an-email'})
        self.assertEqual(r.status_code, 400)
        self.assertIn('email', r.json()['errors'])

    def test_duplicate_email_is_rejected(self):
        Contact.objects.create(name='A', email='a@example.com')
        r = self.client.post(reverse('api_contact_add'), {'name': 'B', 'email': 'a@example.com'})
        self.assertEqual(r.status_code, 400)

    def test_delete_contact(self):
        c = Contact.objects.create(name='A', email='a@example.com')
        r = self.client.post(reverse('api_contact_delete', args=[c.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Contact.objects.exists())

    def test_csv_import(self):
        csv = b'name,email\nAnna,anna@example.com\nBad,not-an-email\nJanis,janis@example.com\n'
        f = SimpleUploadedFile('list.csv', csv, content_type='text/csv')
        self.client.post(reverse('contacts_import'), {'file': f})
        self.assertEqual(Contact.objects.count(), 2)


@override_settings(MAILERS=LOCMEM)
class SendingTests(TestCase):
    def setUp(self):
        self.anna = Contact.objects.create(name='Anna Berzina', email='anna@example.com')
        self.janis = Contact.objects.create(name='Janis Ozols', email='janis@example.com')

    def test_full_campaign_flow(self):
        r = self.client.post(reverse('api_campaign_create'), {
            'subject': 'Hello {first_name}',
            'body': 'Dear {name}, welcome!',
            'recipients': [self.anna.pk, self.janis.pk],
        })
        self.assertEqual(r.status_code, 201)
        campaign_id = r.json()['campaign']
        for c in (self.anna, self.janis):
            r = self.client.post(reverse('api_campaign_send', args=[campaign_id, c.pk]))
            self.assertTrue(r.json()['ok'])

        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[0].subject, 'Hello Anna')
        self.assertIn('Dear Anna Berzina, welcome!', mail.outbox[0].body)
        self.assertEqual(Delivery.objects.filter(status=Delivery.SENT).count(), 2)

    def test_same_recipient_is_not_sent_twice(self):
        campaign = Campaign.objects.create(subject='S', body='B')
        url = reverse('api_campaign_send', args=[campaign.pk, self.anna.pk])
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(len(mail.outbox), 1)

    def test_campaign_needs_recipients(self):
        r = self.client.post(reverse('api_campaign_create'), {'subject': 'S', 'body': 'B'})
        self.assertEqual(r.status_code, 400)
        self.assertIn('recipients', r.json()['errors'])

    @override_settings(MAILERS={'default': {
        'BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
        'OPTIONS': {'host': '127.0.0.1', 'port': 1, 'timeout': 2},
    }})
    def test_failed_delivery_is_recorded(self):
        campaign = Campaign.objects.create(subject='S', body='B')
        r = self.client.post(reverse('api_campaign_send', args=[campaign.pk, self.anna.pk]))
        self.assertFalse(r.json()['ok'])
        self.assertEqual(Delivery.objects.get().status, Delivery.FAILED)


class OutboxTests(TestCase):
    def test_outbox_reads_file_backend(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, override_settings(MAILERS={'default': {
            'BACKEND': 'django.core.mail.backends.filebased.EmailBackend',
            'OPTIONS': {'file_path': tmp},
        }}):
            campaign = Campaign.objects.create(subject='Hi {first_name}', body='Text for {name}')
            c = Contact.objects.create(name='Anna Berzina', email='anna@example.com')
            self.client.post(reverse('api_campaign_send', args=[campaign.pk, c.pk]))
            r = self.client.get(reverse('outbox'))
            self.assertContains(r, 'Hi Anna')
            self.assertContains(r, 'Text for Anna Berzina')


class DashboardTests(TestCase):
    def test_newest_campaign_is_listed_first(self):
        Campaign.objects.create(subject='Older', body='B')
        Campaign.objects.create(subject='Newer', body='B')
        campaigns = list(self.client.get(reverse('dashboard')).context['campaigns'])
        self.assertEqual([c.subject for c in campaigns], ['Newer', 'Older'])


class PageTests(TestCase):
    def test_pages_render(self):
        Contact.objects.create(name='Anna', email='anna@example.com')
        campaign = Campaign.objects.create(subject='S', body='B')
        for url in ('dashboard', 'contacts', 'compose'):
            self.assertEqual(self.client.get(reverse(url)).status_code, 200, url)
        self.assertEqual(self.client.get(reverse('campaign_detail', args=[campaign.pk])).status_code, 200)
