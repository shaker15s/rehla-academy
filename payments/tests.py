from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from courses.models import Course, Enrollment
from payments.models import Payment

User = get_user_model()


class PaymentFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='student1', password='password123')
        self.course = Course.objects.create(
            title='Test Course',
            slug='test-course',
            description='Course description',
            price='25.00',
            video=SimpleUploadedFile('test.mp4', b'fake-mp4-data', content_type='video/mp4'),
            is_published=True,
        )

    @override_settings(STRIPE_SECRET_KEY='sk_test_dummy')
    @patch('payments.views.stripe.checkout.Session.retrieve')
    @patch('payments.views.stripe.checkout.Session.create')
    def test_stripe_checkout_unlocks_course(self, mock_create, mock_retrieve):
        mock_create.return_value = SimpleNamespace(
            id='cs_test_123',
            url='https://checkout.stripe.com/c/pay/cs_test_123',
        )
        mock_retrieve.return_value = SimpleNamespace(
            id='cs_test_123',
            payment_status='paid',
            payment_intent='pi_test_123',
        )

        self.client.login(username='student1', password='password123')

        resp = self.client.post(reverse('payments:checkout', args=[self.course.id]))
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, 'https://checkout.stripe.com/c/pay/cs_test_123')

        payment = Payment.objects.get(user=self.user, course=self.course)
        self.assertEqual(payment.status, Payment.STATUS_PENDING)

        success_resp = self.client.get(reverse('payments:success') + '?session_id=cs_test_123')
        self.assertEqual(success_resp.status_code, 200)

        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.STATUS_PAID)
        self.assertTrue(Enrollment.objects.filter(user=self.user, course=self.course).exists())
