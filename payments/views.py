import stripe
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from courses.models import Course, Enrollment

from .models import Payment

stripe.api_key = settings.STRIPE_SECRET_KEY


@login_required
@require_POST
def create_checkout_session(request, course_id):
    course = get_object_or_404(Course, pk=course_id, is_published=True)

    if Enrollment.objects.filter(user=request.user, course=course).exists():
        messages.info(request, _('You already have access to this course.'))
        return redirect('courses:course_detail', slug=course.slug)

    if not settings.STRIPE_SECRET_KEY:
        messages.error(request, _('Stripe is not configured yet.'))
        return redirect('courses:course_detail', slug=course.slug)

    success_url = request.build_absolute_uri(reverse('payments:success')) + '?session_id={CHECKOUT_SESSION_ID}'
    cancel_url = request.build_absolute_uri(reverse('payments:cancel')) + f'?course={course.slug}'

    # Create Stripe checkout session
    try:
        session = stripe.checkout.Session.create(
            mode='payment',
            line_items=[{
                'price_data': {
                    'currency': settings.STRIPE_CURRENCY,
                    'unit_amount': int(course.price * 100),  # Stripe expects amount in cents
                    'product_data': {
                        'name': course.title,
                    },
                },
                'quantity': 1,
            }],
            metadata={
                'user_id': request.user.id,
                'course_id': course.id,
            },
            success_url=success_url,
            cancel_url=cancel_url,
        )
    except stripe.error.StripeError as err:
        messages.error(request, _('Could not start Stripe checkout: ') + str(getattr(err, 'user_message', None) or err))
        return redirect('courses:course_detail', slug=course.slug)

    Payment.objects.create(
        user=request.user,
        course=course,
        amount=course.price,
        currency=settings.STRIPE_CURRENCY,
        stripe_session_id=session.id,
        status=Payment.STATUS_PENDING,
    )
    return redirect(session.url)


@login_required
def payment_success(request):
    session_id = request.GET.get('session_id')
    payment = None
    if session_id:
        payment = Payment.objects.filter(stripe_session_id=session_id, user=request.user).first()

    # Ask Stripe about the real status instead of trusting the redirect
    if payment and payment.status == Payment.STATUS_PENDING:
        try:
            session = stripe.checkout.Session.retrieve(session_id)
        except stripe.error.StripeError:
            session = None

        if session and session.payment_status == 'paid':
            payment.mark_as_paid(session.payment_intent)

    return render(request, 'payments/success.html', {'payment': payment})


def payment_cancel(request):
    course_slug = request.GET.get('course')
    course = Course.objects.filter(slug=course_slug).first() if course_slug else None
    return render(request, 'payments/cancel.html', {'course': course})


# Webhook to confirm payment even if user closes the browser before redirect
@csrf_exempt
@require_POST
def stripe_webhook(request):
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE', '')

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
    except (ValueError, stripe.error.SignatureVerificationError):
        return HttpResponse(status=400)

    session = event['data']['object']
    payment = Payment.objects.filter(stripe_session_id=session['id']).first()

    if payment and event['type'] == 'checkout.session.completed':
        if session.get('payment_status') == 'paid':
            payment.mark_as_paid(session.get('payment_intent'))

    if payment and event['type'] == 'checkout.session.expired':
        if payment.status == Payment.STATUS_PENDING:
            payment.status = Payment.STATUS_CANCELLED
            payment.save()

    if payment and event['type'] == 'checkout.session.async_payment_failed':
        payment.status = Payment.STATUS_FAILED
        payment.save()

    return HttpResponse(status=200)
