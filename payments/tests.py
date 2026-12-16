from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from courses.models import Course, Enrollment
from payments.models import Payment

User = get_user_model()


@override_settings(STRIPE_SECRET_KEY='sk_test_dummy', LANGUAGE_CODE='en')
class PaymentFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='student1', password='password123')
        self.course = Course.objects.create(
            title='Test Course',
            slug='test-course',
            description='Course description',
            price='25.00',
        )
        self.client.login(username='student1', password='password123')

    def create_payment(self):
        return Payment.objects.create(
            user=self.user,
            course=self.course,
            amount=self.course.price,
            stripe_session_id='cs_test_123',
        )

    def success_url(self):
        return reverse('payments:success') + '?session_id=cs_test_123'

    @patch('payments.views.stripe.checkout.Session.retrieve')
    @patch('payments.views.stripe.checkout.Session.create')
    def test_stripe_checkout_unlocks_course(self, mock_create, mock_retrieve):
        mock_create.return_value = SimpleNamespace(
            id='cs_test_123',
            url='https://checkout.stripe.com/c/pay/cs_test_123',
        )
        mock_retrieve.return_value = SimpleNamespace(payment_status='paid', payment_intent='pi_test_123')

        response = self.client.post(reverse('payments:checkout', args=[self.course.id]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, 'https://checkout.stripe.com/c/pay/cs_test_123')

        payment = Payment.objects.get(user=self.user, course=self.course)
        self.assertEqual(payment.status, Payment.STATUS_PENDING)

        response = self.client.get(self.success_url())
        self.assertContains(response, 'Payment Successful')

        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.STATUS_PAID)
        self.assertEqual(payment.stripe_payment_intent, 'pi_test_123')
        self.assertTrue(Enrollment.objects.filter(user=self.user, course=self.course).exists())

    @patch('payments.views.stripe.checkout.Session.retrieve')
    def test_unpaid_session_does_not_unlock_course(self, mock_retrieve):
        self.create_payment()
        mock_retrieve.return_value = SimpleNamespace(payment_status='unpaid', payment_intent=None)

        response = self.client.get(self.success_url())

        self.assertContains(response, 'Payment Pending')
        self.assertNotContains(response, 'Payment Successful')
        self.assertFalse(Enrollment.objects.filter(user=self.user, course=self.course).exists())

    @patch('payments.views.stripe.checkout.Session.retrieve')
    def test_stripe_error_does_not_unlock_course(self, mock_retrieve):
        self.create_payment()
        import stripe
        mock_retrieve.side_effect = stripe.error.APIConnectionError('Network error')

        self.client.get(self.success_url())

        self.assertFalse(Enrollment.objects.filter(user=self.user, course=self.course).exists())

    def test_failed_payment_shows_failed_message(self):
        payment = self.create_payment()
        payment.status = Payment.STATUS_FAILED
        payment.save()

        response = self.client.get(self.success_url())

        self.assertContains(response, 'Payment Failed')
        self.assertFalse(Enrollment.objects.filter(user=self.user, course=self.course).exists())

    def test_unknown_session_shows_not_found(self):
        response = self.client.get(self.success_url())
        self.assertContains(response, 'Payment not found')

    def test_user_cannot_use_another_users_session(self):
        other_user = User.objects.create_user(username='other', password='password123')
        Payment.objects.create(user=other_user, course=self.course, amount='25.00', stripe_session_id='cs_test_123')

        response = self.client.get(self.success_url())

        self.assertContains(response, 'Payment not found')
        self.assertFalse(Enrollment.objects.filter(course=self.course).exists())

    def test_checkout_needs_login(self):
        self.client.logout()
        response = self.client.post(reverse('payments:checkout', args=[self.course.id]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response.url)
        self.assertEqual(Payment.objects.count(), 0)


class MarkAsPaidTests(TestCase):
    def test_mark_as_paid_twice_creates_one_enrollment(self):
        user = User.objects.create_user(username='student', password='password123')
        course = Course.objects.create(title='Course', description='x', price='10.00')
        payment = Payment.objects.create(user=user, course=course, amount='10.00', stripe_session_id='cs_1')

        payment.mark_as_paid('pi_1')
        payment.mark_as_paid('pi_1')

        self.assertEqual(Enrollment.objects.filter(user=user, course=course).count(), 1)
        self.assertEqual(payment.status, Payment.STATUS_PAID)


@override_settings(STRIPE_WEBHOOK_SECRET='whsec_test')
class StripeWebhookTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='student', password='password123')
        self.course = Course.objects.create(title='Course', description='x', price='10.00')
        self.payment = Payment.objects.create(
            user=self.user, course=self.course, amount='10.00', stripe_session_id='cs_1',
        )
        self.url = reverse('payments:webhook')

    def send_event(self, event_type, payment_status):
        event = {
            'type': event_type,
            'data': {'object': {'id': 'cs_1', 'payment_status': payment_status, 'payment_intent': 'pi_1'}},
        }
        with patch('payments.views.stripe.Webhook.construct_event', return_value=event):
            return self.client.post(self.url, data='{}', content_type='application/json', HTTP_STRIPE_SIGNATURE='sig')

    def test_webhook_without_valid_signature_is_rejected(self):
        response = self.client.post(self.url, data='{}', content_type='application/json', HTTP_STRIPE_SIGNATURE='bad')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Enrollment.objects.exists())

    def test_completed_paid_session_unlocks_course(self):
        response = self.send_event('checkout.session.completed', 'paid')
        self.assertEqual(response.status_code, 200)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.STATUS_PAID)
        self.assertTrue(Enrollment.objects.filter(user=self.user, course=self.course).exists())

    def test_completed_unpaid_session_does_not_unlock_course(self):
        self.send_event('checkout.session.completed', 'unpaid')
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.STATUS_PENDING)
        self.assertFalse(Enrollment.objects.exists())

    def test_failed_async_payment_is_marked_failed(self):
        self.send_event('checkout.session.async_payment_failed', 'unpaid')
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.STATUS_FAILED)
        self.assertFalse(Enrollment.objects.exists())

    def test_expired_session_is_marked_cancelled(self):
        self.send_event('checkout.session.expired', 'unpaid')
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.STATUS_CANCELLED)
