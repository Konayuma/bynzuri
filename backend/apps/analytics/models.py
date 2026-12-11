import uuid
from django.conf import settings
from django.db import models


class UserEvent(models.Model):
    """Compact append-only clickstream and behavior log."""

    EVENT_CHOICES = [
        ('product_impression', 'Product Impression'),
        ('product_click', 'Product Click'),
        ('product_view', 'Product View'),
        ('add_to_cart', 'Add to Cart'),
        ('remove_from_cart', 'Remove from Cart'),
        ('wishlist_add', 'Wishlist Add'),
        ('search', 'Search'),
        ('checkout_start', 'Checkout Start'),
        ('purchase', 'Purchase'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session_id = models.CharField(max_length=64, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='analytics_events',
    )
    event_type = models.CharField(max_length=32, choices=EVENT_CHOICES)
    product = models.ForeignKey(
        'products.Product',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='analytics_events',
    )
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'analytics_user_events'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['event_type', '-created_at'], name='analytics_evt_type_ts_idx'),
            models.Index(fields=['session_id', 'created_at'], name='analytics_evt_sess_ts_idx'),
            models.Index(fields=['product', 'event_type'], name='analytics_evt_prod_type_idx'),
            models.Index(fields=['user', '-created_at'], name='analytics_evt_user_ts_idx'),
        ]

    def __str__(self):
        return f'{self.event_type} ({self.session_id[:12]})'


class ProductBanditStat(models.Model):
    """Per-product Thompson Sampling Multi-Armed Bandit counters."""

    product = models.OneToOneField(
        'products.Product',
        on_delete=models.CASCADE,
        related_name='bandit_stat',
    )
    impressions = models.PositiveIntegerField(default=0)
    clicks = models.PositiveIntegerField(default=0)
    views = models.PositiveIntegerField(default=0)
    cart_adds = models.PositiveIntegerField(default=0)
    purchases = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'analytics_product_bandit_stats'

    def __str__(self):
        return f'Bandit stats for {self.product_id}'


class ProductSimilarity(models.Model):
    """Precomputed weighted item-item cosine similarity neighbors."""

    source = models.ForeignKey(
        'products.Product',
        on_delete=models.CASCADE,
        related_name='similar_out',
    )
    target = models.ForeignKey(
        'products.Product',
        on_delete=models.CASCADE,
        related_name='similar_in',
    )
    score = models.FloatField(default=0.0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'analytics_product_similarities'
        ordering = ['-score']
        constraints = [
            models.UniqueConstraint(fields=['source', 'target'], name='unique_product_similarity'),
        ]
        indexes = [
            models.Index(fields=['source', '-score'], name='analytics_sim_src_score_idx'),
        ]

    def __str__(self):
        return f'{self.source_id} -> {self.target_id} ({self.score:.3f})'


class CustomerSegment(models.Model):
    """RFM + behavioral K-Means++ customer segment assignment."""

    SEGMENT_CHOICES = [
        ('vip', 'VIP High Spender'),
        ('loyal', 'Loyal Regular'),
        ('new_buyer', 'Promising New Buyer'),
        ('at_risk', 'At-Risk / Lapsed'),
        ('window_shopper', 'High-Intent Window Shopper'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='ml_segment',
    )
    segment = models.CharField(max_length=32, choices=SEGMENT_CHOICES, db_index=True)
    recency_days = models.PositiveIntegerField(default=365)
    frequency = models.PositiveIntegerField(default=0)
    monetary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    clicks_count = models.PositiveIntegerField(default=0)
    browse_to_buy_ratio = models.FloatField(default=0.0)
    cluster_id = models.PositiveSmallIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'analytics_customer_segments'

    def __str__(self):
        return f'{self.user_id}: {self.segment}'


class PropensityModelState(models.Model):
    """Singleton state for pure-Python L2-regularized Logistic Regression."""

    feature_names = models.JSONField(default=list)
    weights = models.JSONField(default=list)
    bias = models.FloatField(default=0.0)
    means = models.JSONField(default=list)
    stds = models.JSONField(default=list)
    sample_count = models.PositiveIntegerField(default=0)
    accuracy = models.FloatField(default=0.0)
    trained_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'analytics_propensity_model_state'

    def __str__(self):
        return f'Propensity model (n={self.sample_count}, acc={self.accuracy:.2f})'
