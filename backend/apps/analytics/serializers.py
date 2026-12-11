import uuid
from rest_framework import serializers
from .models import UserEvent

VALID_EVENT_TYPES = {choice[0] for choice in UserEvent.EVENT_CHOICES}


def sanitize_metadata(raw) -> dict:
    if not isinstance(raw, dict):
        return {}
    cleaned = {}
    for key, val in list(raw.items())[:8]:
        k = str(key)[:32]
        if isinstance(val, (bool, int, float)) or val is None:
            cleaned[k] = val
        elif isinstance(val, str):
            cleaned[k] = val.strip()[:120]
    return cleaned


class SingleEventItemSerializer(serializers.Serializer):
    event_type = serializers.ChoiceField(choices=UserEvent.EVENT_CHOICES)
    session_id = serializers.CharField(max_length=64, required=False, allow_blank=False)
    product_id = serializers.UUIDField(required=False, allow_null=True)
    product_slug = serializers.SlugField(max_length=250, required=False, allow_blank=True)
    metadata = serializers.JSONField(required=False, default=dict)

    def validate_metadata(self, value):
        return sanitize_metadata(value)


class EventBatchSerializer(serializers.Serializer):
    """Accepts either `{session_id, events: [...]}` or a single event object."""

    session_id = serializers.CharField(max_length=64, required=False)
    events = SingleEventItemSerializer(many=True, required=False, max_length=25)
    # Single-event shorthand fields
    event_type = serializers.ChoiceField(choices=UserEvent.EVENT_CHOICES, required=False)
    product_id = serializers.UUIDField(required=False, allow_null=True)
    product_slug = serializers.SlugField(max_length=250, required=False, allow_blank=True)
    metadata = serializers.JSONField(required=False, default=dict)

    def validate(self, attrs):
        default_sid = (attrs.get('session_id') or '').strip()
        if 'events' in attrs:
            raw_events = attrs['events']
            if not raw_events:
                raise serializers.ValidationError({'events': 'Provide at least one event.'})
        elif 'event_type' in attrs:
            raw_events = [{
                'event_type': attrs['event_type'],
                'session_id': default_sid,
                'product_id': attrs.get('product_id'),
                'product_slug': attrs.get('product_slug'),
                'metadata': sanitize_metadata(attrs.get('metadata', {})),
            }]
        else:
            raise serializers.ValidationError('Provide either `events` list or `event_type`.')

        normalized = []
        for item in raw_events:
            sid = (item.get('session_id') or default_sid or uuid.uuid4().hex).strip()[:64]
            normalized.append({
                'session_id': sid,
                'event_type': item['event_type'],
                'product_id': item.get('product_id'),
                'product_slug': (item.get('product_slug') or '').strip(),
                'metadata': sanitize_metadata(item.get('metadata', {})),
            })
        return {'events': normalized}
