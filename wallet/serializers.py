from rest_framework import serializers

from wallet.models import Wallet


class WalletSerializer(serializers.ModelSerializer):

    class Meta:
        model = Wallet
        fields = [
            'id',
            'balance',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields


from rest_framework import serializers
from wallet.models import Wallet, RechargeTransaction


class RechargeCreateSerializer(serializers.ModelSerializer):

    class Meta:
        model = RechargeTransaction
        fields = ["id", "amount", "reference", "status", "created_at"]
        read_only_fields = ["id", "reference", "status", "created_at"]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Recharge amount must be greater than zero."
            )
        return value


class RechargeTransactionSerializer(serializers.ModelSerializer):

    class Meta:
        model = RechargeTransaction
        fields = ["id", "amount", "reference", "status", "created_at"]
        read_only_fields = fields