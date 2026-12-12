from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User
from wallet.models import Wallet
from sessions.models import ConsultationSession, BillingTransaction


class ConsultationSessionTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="customer",
            password="test123",
            role=User.Role.USER,
        )

        self.provider = User.objects.create_user(
            username="provider",
            password="test123",
            role=User.Role.PROVIDER,
        )

        self.wallet = Wallet.objects.get(user=self.user)

    def set_user(self):
        self.client.force_authenticate(user=self.user)

    def set_provider(self):
        self.client.force_authenticate(user=self.provider)

    def create_accepted_session(self, balance="300.00"):
        """
        Helper:
        Create session -> Assign provider -> Provider accepts.
        """
        self.wallet.balance = Decimal(balance)
        self.wallet.save()

        self.set_user()

        response = self.client.post(
            "/api/sessions/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 201)

        session_id = response.data["id"]

        response = self.client.post(
            f"/api/sessions/{session_id}/assign/",
            {
                "provider_id": self.provider.id,
                "per_minute_cost": "50.00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)

        self.set_provider()

        response = self.client.post(
            f"/api/sessions/{session_id}/accept/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 200)

        return session_id

    def start_session(self, session_id):
        self.set_user()

        return self.client.post(
            f"/api/sessions/{session_id}/start/",
            {},
            format="json",
        )

    def test_insufficient_balance_cannot_start_session(self):
        # Minimum required = 5 × 50 = 250
        session_id = self.create_accepted_session(
            balance="249.00"
        )

        response = self.start_session(session_id)

        self.assertEqual(response.status_code, 400)

        session = ConsultationSession.objects.get(id=session_id)
        self.assertEqual(
            session.status,
            ConsultationSession.Status.ACCEPTED_BY_PROVIDER,
        )

    def test_happy_path_recharge_and_bill_two_minutes(self):
        # Recharge wallet through mock callback
        self.set_user()

        recharge_response = self.client.post(
            "/api/wallet/recharge/",
            {"amount": "300.00"},
            format="json",
        )
        self.assertEqual(recharge_response.status_code, 201)

        reference = recharge_response.data["reference"]

        callback_response = self.client.post(
            "/api/wallet/recharge/callback/",
            {
                "reference": reference,
                "status": "success",
            },
            format="json",
        )
        self.assertEqual(callback_response.status_code, 200)

        # Create and accept session
        self.set_user()

        response = self.client.post(
            "/api/sessions/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 201)

        session_id = response.data["id"]

        response = self.client.post(
            f"/api/sessions/{session_id}/assign/",
            {
                "provider_id": self.provider.id,
                "per_minute_cost": "50.00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)

        self.set_provider()

        response = self.client.post(
            f"/api/sessions/{session_id}/accept/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 200)

        # User starts session
        self.start_session(session_id)

        # Simulate two minutes having elapsed
        fixed_now = timezone.now()

        ConsultationSession.objects.filter(id=session_id).update(
            started_at=fixed_now - timedelta(minutes=2)
        )

        # Trigger billing
        self.set_user()

        with patch("sessions.services.timezone.now", return_value=fixed_now):
            response = self.client.post(
                f"/api/sessions/{session_id}/bill/",
                {},
                format="json",
            )

            self.assertEqual(response.status_code, 200)

            # User ends session
            response = self.client.post(
                f"/api/sessions/{session_id}/end/",
                {},
                format="json",
            )

            self.assertEqual(response.status_code, 200)

        # Verify wallet and session
        self.wallet.refresh_from_db()

        session = ConsultationSession.objects.get(id=session_id)

        self.assertEqual(self.wallet.balance, Decimal("200.00"))
        self.assertEqual(session.billed_minutes, 2)
        self.assertEqual(session.total_amount, Decimal("100.00"))
        self.assertEqual(
            session.status,
            ConsultationSession.Status.COMPLETED,
        )

    def test_session_ends_when_wallet_cannot_pay_next_minute(self):
        session_id = self.create_accepted_session(
            balance="300.00"
        )

        self.start_session(session_id)

        # Simulate wallet balance running low during the session
        self.wallet.balance = Decimal("40.00")
        self.wallet.save()

        fixed_now = timezone.now()

        ConsultationSession.objects.filter(id=session_id).update(
            started_at=fixed_now - timedelta(minutes=2)
        )

        self.set_user()

        with patch("sessions.services.timezone.now", return_value=fixed_now):
            response = self.client.post(
                f"/api/sessions/{session_id}/bill/",
                {},
                format="json",
            )

        self.assertEqual(response.status_code, 200)

        self.wallet.refresh_from_db()
        session = ConsultationSession.objects.get(id=session_id)

        self.assertEqual(self.wallet.balance, Decimal("40.00"))
        self.assertEqual(
            session.status,
            ConsultationSession.Status.COMPLETED,
        )
        self.assertEqual(session.ended_by, "system")
        self.assertEqual(session.end_reason, "insufficient_balance")
        self.assertEqual(session.billed_minutes, 0)
        self.assertEqual(session.actual_duration_seconds, 120)

    def test_invalid_transition_returns_400(self):
        self.set_user()

        response = self.client.post(
            "/api/sessions/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 201)

        session_id = response.data["id"]

        # Cannot end a session that has not started
        response = self.client.post(
            f"/api/sessions/{session_id}/end/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_duplicate_billing_does_not_charge_twice(self):
        session_id = self.create_accepted_session(
            balance="300.00"
        )

        self.start_session(session_id)

        fixed_now = timezone.now()

        ConsultationSession.objects.filter(id=session_id).update(
            started_at=fixed_now - timedelta(minutes=2)
        )

        self.set_user()

        with patch("sessions.services.timezone.now", return_value=fixed_now):
            first_response = self.client.post(
                f"/api/sessions/{session_id}/bill/",
                {},
                format="json",
            )

            second_response = self.client.post(
                f"/api/sessions/{session_id}/bill/",
                {},
                format="json",
            )

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 200)

        self.wallet.refresh_from_db()

        session = ConsultationSession.objects.get(id=session_id)

        self.assertEqual(self.wallet.balance, Decimal("200.00"))
        self.assertEqual(session.billed_minutes, 2)
        self.assertEqual(session.total_amount, Decimal("100.00"))

        self.assertEqual(
            BillingTransaction.objects.filter(
                session=session
            ).count(),
            2,
        )