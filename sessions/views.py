
from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from accounts.models import User
from wallet.models import Wallet
from sessions.models import ConsultationSession
from sessions.serializers import SessionSerializer
from sessions.services import process_session_billing


def error_response(message):
    return Response(
        {"error": message},
        status=status.HTTP_400_BAD_REQUEST,
    )


class SessionCreateView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        if request.user.role != User.Role.USER:
            return Response(
                {"error": "Only users can create sessions."},
                status=status.HTTP_403_FORBIDDEN,
            )

        session = ConsultationSession.objects.create(
            user=request.user,
        )

        return Response(
            SessionSerializer(session).data,
            status=status.HTTP_201_CREATED,
        )


class SessionAssignView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):

        if request.user.role != User.Role.USER:
            return Response(
                {"error": "Only users can assign providers."},
                status=status.HTTP_403_FORBIDDEN,
            )

        provider_id = request.data.get("provider_id")
        cost = request.data.get("per_minute_cost")

        if not provider_id or cost is None:
            return Response(
                {"error": "provider_id and per_minute_cost are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            cost = Decimal(str(cost))
        except Exception:
            return Response(
                {"error": "Invalid per-minute cost."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not cost.is_finite() or cost <= 0 or cost.as_tuple().exponent < -2:
            return Response(
                {"error": "Cost must be positive with at most 2 decimal places."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():

            session = get_object_or_404(
                ConsultationSession.objects.select_for_update(),
                pk=pk,
                user=request.user,
            )

            if session.status != ConsultationSession.Status.UNASSIGNED:
                return error_response("Only unassigned sessions can be assigned.")

            provider = get_object_or_404(
                User,
                pk=provider_id,
                role=User.Role.PROVIDER,
            )

            session.provider = provider
            session.per_minute_cost = cost
            session.status = ConsultationSession.Status.ASSIGNED
            session.save()

        return Response(SessionSerializer(session).data)


class SessionAcceptView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):

        with transaction.atomic():

            session = get_object_or_404(
                ConsultationSession.objects.select_for_update(),
                pk=pk,
                provider=request.user,
            )

            if request.user.role != User.Role.PROVIDER:
                return Response(
                    {"error": "Only providers can accept sessions."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if session.status != ConsultationSession.Status.ASSIGNED:
                return error_response("Session is not in assigned state.")

            session.status = ConsultationSession.Status.ACCEPTED
            session.save(update_fields=["status", "updated_at"])

        return Response(SessionSerializer(session).data)


class SessionStartView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):

        with transaction.atomic():

            session = get_object_or_404(
                ConsultationSession.objects.select_for_update(),
                pk=pk,
                user=request.user,
            )

            if request.user.role != User.Role.USER:
                return Response(
                    {"error": "Only users can start sessions."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if session.status != ConsultationSession.Status.ACCEPTED:
                return error_response("Only accepted sessions can start.")

            if not session.per_minute_cost:
                return error_response("Session price is not configured.")

            wallet = get_object_or_404(
                Wallet.objects.select_for_update(),
                user=request.user,
            )

            minimum_balance = session.per_minute_cost * Decimal("5")

            if wallet.balance < minimum_balance:
                return error_response(
                    "Insufficient balance. Minimum balance required is "
                    f"{minimum_balance}."
                )

            session.status = ConsultationSession.Status.IN_PROGRESS
            session.started_at = timezone.now()

            session.save(
                update_fields=["status", "started_at", "updated_at"]
            )

        return Response(SessionSerializer(session).data)



class SessionEndView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):

        session = get_object_or_404(
            ConsultationSession.objects.select_for_update(),
            pk=pk,
        )
        if session.status != ConsultationSession.Status.IN_PROGRESS:
          return error_response("Only active sessions can be ended.")

        if request.user == session.user:
            ended_by = ConsultationSession.EndedBy.USER

        elif request.user == session.provider:
            ended_by = ConsultationSession.EndedBy.PROVIDER

        else:
            return Response(
                {"error": "You cannot end this session."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            session = process_session_billing(
                session.id,
                ended_by=ended_by,
            )

        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(SessionSerializer(session).data)




class SessionBillingView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):

        session = get_object_or_404(
            ConsultationSession,
            pk=pk,
        )

        # Only the session participants can trigger billing.
        if request.user not in [session.user, session.provider]:
            return Response(
                {"error": "You cannot trigger billing for this session."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            session = process_session_billing(session.id)

        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(SessionSerializer(session).data)
