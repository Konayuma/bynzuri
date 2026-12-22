from unittest.mock import patch

import pytest

from apps.orders.models import Order


@pytest.mark.django_db
@pytest.mark.parametrize('enabled', [True, False])
def test_status_notification_is_only_queued_with_a_broker(enabled, settings, django_capture_on_commit_callbacks):
    settings.WHATSAPP_NOTIFICATIONS_ENABLED = enabled
    order = Order.objects.create(status='awaiting_payment', province='Lusaka', town='Lusaka', street_address='1',
                                 phone='0971111111', delivery_method='x', payment_method='mtn_momo')
    with patch('apps.whatsapp.signals.send_whatsapp_notification.delay') as delay:
        with django_capture_on_commit_callbacks(execute=True):
            order.status = 'paid'
            order.save()
    assert delay.called is enabled
