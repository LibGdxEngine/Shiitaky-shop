from unittest import mock

from django.test import TestCase

from apps.accounts.models import SocialAccount, User
from apps.accounts.services.email_verification import issue_email_challenge
from apps.accounts.services.social import SocialIdentity
from apps.accounts.services.social.link import confirm_link, make_link_ticket
from apps.accounts.services.verification import compute_code_digest
from product.store.models import CustomerProfile
from product.store.tests.factories import egypt, giza


class ReclaimClearsStoreContactDataTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_customer_user('social@example.com', 'Squatter123')
        CustomerProfile.objects.create(
            user=self.user, mobile='+201012345678', country=egypt(), city=giza(), address='عنوان المنتحل',
        )
        identity = SocialIdentity(provider='google', provider_user_id='sub-1', email='social@example.com')
        self.ticket = make_link_ticket(self.user, identity)
        with mock.patch('apps.notifications.tasks.send_email.delay'):
            challenge = issue_email_challenge(self.user)
        challenge.code_digest = compute_code_digest('123456')
        challenge.save(update_fields=['code_digest'])

    def test_reclaim_clears_the_profile_contact_data(self):
        confirm_link(self.ticket, '123456', 'reclaim')
        profile = CustomerProfile.objects.get(user=self.user)
        self.assertEqual((profile.mobile, profile.country, profile.city, profile.address), ('', None, None, ''))
        self.assertTrue(SocialAccount.objects.filter(user=self.user).exists())

    def test_link_keeps_the_profile(self):
        confirm_link(self.ticket, '123456', 'link')
        profile = CustomerProfile.objects.get(user=self.user)
        self.assertEqual(profile.mobile, '+201012345678')
        self.assertTrue(profile.is_complete)

    def test_a_failing_profile_clear_rolls_the_whole_reclaim_back(self):
        with mock.patch('product.store.signals.CustomerProfile') as broken:
            broken.objects.filter.side_effect = RuntimeError('database unavailable')
            with self.assertRaises(RuntimeError):
                confirm_link(self.ticket, '123456', 'reclaim')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Squatter123'))
        self.assertEqual(self.user.token_version, 1)
        self.assertIsNone(self.user.email_verified_at)
        self.assertFalse(SocialAccount.objects.exists())
        self.assertEqual(CustomerProfile.objects.get(user=self.user).mobile, '+201012345678')
