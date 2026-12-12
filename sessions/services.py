
from django.db import transaction
from django.utils import timezone

from wallet.models import Wallet
from sessions.models import (
    ConsultationSession,
    BillingTransaction,
)


def process_session_billing(session_id, ended_by=None):

    with transaction.atomic():

        # Lock session to prevent concurrent billing.
        session = ConsultationSession.objects.select_for_update().get(
            id=session_id
        )

        if session.status != ConsultationSession.Status.IN_PROGRESS:
            raise ValueError("Only active sessions can be billed.")

        # Lock wallet to prevent concurrent balance modifications.
        wallet = Wallet.objects.select_for_update().get(
            user=session.user
        )

        now = timezone.now()

        # Calculate actual elapsed time.
        elapsed_seconds = max(
            0,
            int((now - session.started_at).total_seconds())
        )

        # Charge only completed whole minutes.
        elapsed_minutes = elapsed_seconds // 60

        amount_per_minute = session.per_minute_cost

        charged = False

        # Process only minutes not previously billed.
        while session.billed_minutes < elapsed_minutes:

            next_minute = session.billed_minutes + 1

            # Cannot afford the next minute.
            if wallet.balance < amount_per_minute:

                session.status = ConsultationSession.Status.COMPLETED
                session.ended_at = now
                session.ended_by = ConsultationSession.EndedBy.SYSTEM
                session.end_reason = "insufficient_balance"
                session.actual_duration_seconds = elapsed_seconds

                break

            # Deduct one minute.
            wallet.balance -= amount_per_minute

            # Record the billing transaction.
            BillingTransaction.objects.create(
                session=session,
                minute_number=next_minute,
                amount=amount_per_minute,
            )

            session.billed_minutes = next_minute

            session.total_amount += amount_per_minute

            charged = True

        # Save wallet only if money was deducted.
        if charged:
            wallet.save(
                update_fields=["balance", "updated_at"]
            )

        # Manual ending by USER or PROVIDER.
        if ended_by and session.status == ConsultationSession.Status.IN_PROGRESS:

            session.status = ConsultationSession.Status.COMPLETED
            session.ended_at = now
            session.ended_by = ended_by
            session.end_reason = "session_ended_by_participant"
            session.actual_duration_seconds = elapsed_seconds

        session.save()

        return session
