
from rest_framework import serializers

from sessions.models import ConsultationSession


class SessionCreateSerializer(serializers.ModelSerializer):

    class Meta:
        model = ConsultationSession
        fields = ["id", "status", "created_at"]
        read_only_fields = fields


# class SessionSerializer(serializers.ModelSerializer):

#     class Meta:
#         model = ConsultationSession
#         fields = "__all__"
#         read_only_fields = fields

class SessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConsultationSession
        fields = "__all__"  # or your explicit field list
        # Change from ("id") or "__all__" (a str) to a list or trailing-comma tuple:
        read_only_fields = ["id", "created_at", "updated_at"]  # or ("id",)