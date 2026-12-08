from rest_framework import serializers

from .knowledge import PAGE_CONTEXT_LABELS, SUPPORT_KNOWLEDGE


ROLE_CHOICES = tuple((role, role) for role in SUPPORT_KNOWLEDGE)
CONTEXT_CHOICES = tuple(
    (context_id, context_id) for context_id in PAGE_CONTEXT_LABELS
)
TOPIC_CHOICES = tuple(
    (topic_id, topic_id)
    for role_topics in SUPPORT_KNOWLEDGE.values()
    for topic_id in role_topics
)


class SupportQuestionSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=500, allow_blank=False)
    role = serializers.ChoiceField(choices=ROLE_CHOICES)
    context = serializers.ChoiceField(
        choices=CONTEXT_CHOICES,
        allow_null=True,
    )
    topic_ids = serializers.ListField(
        child=serializers.ChoiceField(choices=TOPIC_CHOICES),
        max_length=8,
    )

    def validate(self, attrs):
        unknown_fields = set(self.initial_data) - set(self.fields)
        if unknown_fields:
            raise serializers.ValidationError(
                {"non_field_errors": ["Unsupported request fields."]}
            )

        topic_ids = attrs["topic_ids"]
        if len(topic_ids) != len(set(topic_ids)):
            raise serializers.ValidationError(
                {"topic_ids": ["Duplicate topic identifiers are not allowed."]}
            )

        allowed_topics = SUPPORT_KNOWLEDGE[attrs["role"]]
        if any(topic_id not in allowed_topics for topic_id in topic_ids):
            raise serializers.ValidationError(
                {"topic_ids": ["Topic identifiers must match the selected role."]}
            )

        return attrs
