from django.urls import path

from wallet.views import (
    WalletBalanceView,
    RechargeCreateView,
    RechargeCallbackView,
)

urlpatterns = [
    path("", WalletBalanceView.as_view(), name="wallet-balance"),

    path(
        "recharge/",
        RechargeCreateView.as_view(),
        name="recharge-create",
    ),

    path(
        "recharge/callback/",
        RechargeCallbackView.as_view(),
        name="recharge-callback",
    ),
]