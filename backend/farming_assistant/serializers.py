from rest_framework import serializers


class FarmingAssistantChatSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=2000, trim_whitespace=True)
    language = serializers.ChoiceField(choices=("en", "kn"), default="en")
    crop = serializers.CharField(max_length=100, required=False, allow_blank=True)
    district = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
    )
    location = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
    )
    symptoms = serializers.CharField(
        max_length=1000,
        required=False,
        allow_blank=True,
    )
