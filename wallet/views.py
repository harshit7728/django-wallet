from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from accounts.models import User
from wallet.models import Wallet, RechargeTransaction
from wallet.serializers import (
    WalletSerializer,
    RechargeCreateSerializer,
    RechargeTransactionSerializer,
)


class WalletBalanceView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        if request.user.role != "USER":
            return Response(
                {"error": "Only users can access wallets."},
                status=status.HTTP_403_FORBIDDEN,
            )

        wallet = Wallet.objects.get(user=request.user)

        serializer = WalletSerializer(wallet)

        return Response(serializer.data)


class RechargeCreateView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        if request.user.role != User.Role.USER:
            return Response(
                {"error": "Only users can recharge wallets."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = RechargeCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        recharge = serializer.save(user=request.user)

        return Response(
            RechargeTransactionSerializer(recharge).data,
            status=status.HTTP_201_CREATED,
        )


class RechargeCallbackView(APIView):

    # This is a mock callback endpoint for the assignment.
    # A real payment webhook must verify its provider signature.

    def post(self, request):

        reference = request.data.get("reference")
        payment_status = request.data.get("status")

        if payment_status not in [
            RechargeTransaction.Status.SUCCESS,
            RechargeTransaction.Status.FAILED,
        ]:
            return Response(
                {"error": "Invalid payment status."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():

            recharge = get_object_or_404(
                RechargeTransaction.objects.select_for_update(),
                reference=reference,
            )

            # A processed transaction must never be processed again.
            if recharge.status != RechargeTransaction.Status.PENDING:
                return Response({
                    "message": "Transaction already processed.",
                    "status": recharge.status,
                })

            if payment_status == RechargeTransaction.Status.SUCCESS:

                wallet = Wallet.objects.select_for_update().get(
                    user=recharge.user
                )

                wallet.balance += recharge.amount
                wallet.save(update_fields=["balance", "updated_at"])

            recharge.status = payment_status
            recharge.save(update_fields=["status", "updated_at"])

        return Response({
            "message": "Recharge processed successfully.",
            "reference": str(recharge.reference),
            "status": recharge.status,
        })