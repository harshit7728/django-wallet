from django.apps import AppConfig


class BillingSessionsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "sessions"  # Keep this matching your actual Python import path (e.g., 'apps.sessions')
    label = "billing_sessions"  # Unique label used by Django's app registry