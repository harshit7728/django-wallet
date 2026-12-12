from decimal import Decimal

from rest_framework.test import APITestCase

from accounts.models import User
from wallet.models import Wallet, RechargeTransaction


class WalletRechargeTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="wallet_user",
            password="test123",
            role=User.Role.USER,
        )

        self.wallet = Wallet.objects.get(user=self.user)
        self.client.force_authenticate(user=self.user)

    def test_duplicate_recharge_callback_credits_once(self):
        # Initiate recharge
        response = self.client.post(
            "/api/wallet/recharge/",
            {"amount": "500.00"},
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        reference = response.data["reference"]

        # First successful callback
        callback_data = {
            "reference": reference,
            "status": "success",
        }

        first_response = self.client.post(
            "/api/wallet/recharge/callback/",
            callback_data,
            format="json",
        )

        self.assertEqual(first_response.status_code, 200)

        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal("500.00"))

        # Same callback arrives again
        second_response = self.client.post(
            "/api/wallet/recharge/callback/",
            callback_data,
            format="json",
        )

        self.assertEqual(second_response.status_code, 200)

        self.wallet.refresh_from_db()

        # Wallet must still contain only 500
        self.assertEqual(self.wallet.balance, Decimal("500.00"))

        transaction = RechargeTransaction.objects.get(
            reference=reference
        )

        self.assertEqual(transaction.status, "success")