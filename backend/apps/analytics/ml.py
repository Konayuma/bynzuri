"""Featherweight, zero-dependency ML algorithms for By Nzuri.

Implements four models in pure Python stdlib (`math`, `random`, `collections`)
so deployments avoid ~120MB of C-extension dependencies and extra worker RAM:
1. RFM + Browse-to-Buy K-Means++ Customer Segmentation
2. Weighted Item-Item Cosine Similarity Collaborative Filtering
3. Thompson Sampling Multi-Armed Bandit Product Ranking
4. L2-Regularized Logistic Regression (SGD) Conversion Propensity
"""

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
import math
import random

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F, Max, Min, Sum
from django.utils import timezone

from apps.orders.models import Order, OrderItem
from apps.products.models import Product
from .models import (
    CustomerSegment,
    ProductBanditStat,
    ProductSimilarity,
    PropensityModelState,
    UserEvent,
)

ELIGIBLE_ORDER_STATUSES = ('paid', 'processing', 'dispatched', 'delivered')

EVENT_WEIGHTS = {
    'product_impression': 0.2,
    'product_click': 1.0,
    'product_view': 1.5,
    'wishlist_add': 2.5,
    'add_to_cart': 3.5,
    'purchase': 5.0,
}

PROPENSITY_FEATURES = [
    'views',
    'clicks',
    'cart_adds',
    'cart_removes',
    'searches',
    'checkout_started',
    'duration_min',
    'is_authenticated',
]

# Calibrated cold-start parameters before sufficient historical sessions exist.
DEFAULT_PROPENSITY = {
    'feature_names': PROPENSITY_FEATURES,
    'means': [2.0, 2.0, 0.8, 0.2, 0.5, 0.2, 4.0, 0.3],
    'stds': [2.0, 2.0, 1.0, 0.5, 1.0, 0.4, 6.0, 0.5],
    'weights': [0.25, 0.20, 0.85, -0.55, 0.15, 1.10, -0.20, 0.45],
    'bias': -0.90,
}


def _sigmoid(z: float) -> float:
    if z >= 0:
        ez = math.exp(-min(z, 500.0))
        return 1.0 / (1.0 + ez)
    ez = math.exp(max(z, -500.0))
    return ez / (1.0 + ez)


def _sq_dist(a: list[float], b: list[float]) -> float:
    return sum((x - y) * (x - y) for x, y in zip(a, b))


def standardize_matrix(rows: list[list[float]]) -> tuple[list[list[float]], list[float], list[float]]:
    if not rows:
        return [], [], []
    n = len(rows)
    dims = len(rows[0])
    means = [sum(row[d] for row in rows) / n for d in range(dims)]
    stds = []
    for d in range(dims):
        variance = sum((row[d] - means[d]) ** 2 for row in rows) / n
        stds.append(math.sqrt(variance) if variance > 1e-12 else 1.0)
    scaled = [[(row[d] - means[d]) / stds[d] for d in range(dims)] for row in rows]
    return scaled, means, stds


def kmeans_plusplus(
    points: list[list[float]],
    k: int,
    max_iter: int = 30,
    seed: int = 42,
) -> tuple[list[int], list[list[float]]]:
    """Pure-Python K-Means++ clustering returning (assignments, centroids)."""
    if not points:
        return [], []
    distinct = []
    seen = set()
    for pt in points:
        key = tuple(round(v, 8) for v in pt)
        if key not in seen:
            seen.add(key)
            distinct.append(list(pt))

    k = max(1, min(k, len(distinct)))
    if k == 1:
        dims = len(points[0])
        centroid = [sum(p[d] for p in points) / len(points) for d in range(dims)]
        return [0] * len(points), [centroid]

    rng = random.Random(seed)
    centroids = [list(distinct[rng.randrange(len(distinct))])]

    while len(centroids) < k:
        d2 = [min(_sq_dist(pt, c) for c in centroids) for pt in distinct]
        total = sum(d2)
        if total <= 1e-12:
            for candidate in distinct:
                if all(_sq_dist(candidate, c) > 1e-12 for c in centroids):
                    centroids.append(list(candidate))
                    break
            else:
                break
            continue
        threshold = rng.random() * total
        cumulative = 0.0
        chosen = distinct[-1]
        for pt, weight in zip(distinct, d2):
            cumulative += weight
            if cumulative >= threshold:
                chosen = pt
                break
        centroids.append(list(chosen))

    dims = len(points[0])
    assignments = [0] * len(points)
    for _ in range(max_iter):
        new_assignments = [
            min(range(len(centroids)), key=lambda idx: _sq_dist(pt, centroids[idx]))
            for pt in points
        ]
        if new_assignments == assignments and _ > 0:
            break
        assignments = new_assignments

        grouped: list[list[list[float]]] = [[] for _ in range(len(centroids))]
        for pt, cluster_idx in zip(points, assignments):
            grouped[cluster_idx].append(pt)

        for idx, members in enumerate(grouped):
            if members:
                centroids[idx] = [
                    sum(m[d] for m in members) / len(members)
                    for d in range(dims)
                ]

    return assignments, centroids


def _classify_single_buyer(recency_days: int, frequency: int, monetary: float) -> str:
    if monetary >= 500.0 or frequency >= 3:
        return 'vip'
    if recency_days > 60:
        return 'at_risk'
    if frequency >= 2:
        return 'loyal'
    return 'new_buyer'


def train_customer_segments() -> dict:
    """Cluster customers by RFM spending habits and click/browsing intensity."""
    User = get_user_model()
    now = timezone.now()

    order_rows = (
        Order.objects.filter(status__in=ELIGIBLE_ORDER_STATUSES, user_id__isnull=False)
        .values('user_id')
        .annotate(
            frequency=Count('id'),
            monetary=Sum('grand_total'),
            last_order=Max('created_at'),
        )
    )
    orders_by_user = {row['user_id']: row for row in order_rows}

    # Link anonymous session events to users whenever the session also authenticated.
    session_user_rows = (
        UserEvent.objects.filter(user_id__isnull=False)
        .values_list('session_id', 'user_id')
        .distinct()
    )
    session_to_user = {sid: uid for sid, uid in session_user_rows if sid}

    engagement_types = ('product_click', 'product_view', 'add_to_cart', 'wishlist_add')
    clicks_by_user: dict = defaultdict(int)
    for sid, uid, count in (
        UserEvent.objects.filter(event_type__in=engagement_types)
        .values_list('session_id', 'user_id')
        .annotate(c=Count('id'))
    ):
        resolved_uid = uid or session_to_user.get(sid)
        if resolved_uid:
            clicks_by_user[resolved_uid] += count

    candidate_ids = set(orders_by_user.keys()) | set(clicks_by_user.keys())
    valid_user_ids = set(
        User.objects.filter(id__in=candidate_ids, is_active=True).values_list('id', flat=True)
    )

    records_to_create: list[CustomerSegment] = []
    buyers = []

    for uid in valid_user_ids:
        order_info = orders_by_user.get(uid)
        clicks = int(clicks_by_user.get(uid, 0))
        if not order_info:
            if clicks > 0:
                records_to_create.append(
                    CustomerSegment(
                        user_id=uid,
                        segment='window_shopper',
                        recency_days=365,
                        frequency=0,
                        monetary=Decimal('0.00'),
                        clicks_count=clicks,
                        browse_to_buy_ratio=float(clicks),
                        cluster_id=0,
                    )
                )
            continue

        freq = int(order_info['frequency'] or 0)
        monetary_dec = order_info['monetary'] or Decimal('0.00')
        monetary_float = float(monetary_dec)
        last_order = order_info['last_order']
        recency_days = max(0, (now - last_order).days) if last_order else 0
        ratio = round(clicks / (freq + 1.0), 3)
        buyers.append({
            'user_id': uid,
            'recency_days': recency_days,
            'frequency': freq,
            'monetary_dec': monetary_dec,
            'monetary_float': monetary_float,
            'clicks_count': clicks,
            'ratio': ratio,
            'features': [
                float(recency_days),
                math.log1p(freq),
                math.log1p(max(0.0, monetary_float)),
                math.log1p(ratio),
            ],
        })

    if buyers:
        raw_features = [b['features'] for b in buyers]
        scaled, _, _ = standardize_matrix(raw_features)
        assignments, centroids = kmeans_plusplus(scaled, k=min(4, len(buyers)), seed=42)
        k_actual = len(centroids)

        if k_actual <= 1:
            for b in buyers:
                seg = _classify_single_buyer(b['recency_days'], b['frequency'], b['monetary_float'])
                records_to_create.append(
                    CustomerSegment(
                        user_id=b['user_id'],
                        segment=seg,
                        recency_days=b['recency_days'],
                        frequency=b['frequency'],
                        monetary=b['monetary_dec'],
                        clicks_count=b['clicks_count'],
                        browse_to_buy_ratio=b['ratio'],
                        cluster_id=1,
                    )
                )
        else:
            # Compute unscaled cluster summaries for interpretable segment naming.
            cluster_members: dict[int, list[dict]] = defaultdict(list)
            for b, cid in zip(buyers, assignments):
                cluster_members[cid].append(b)

            cluster_labels: dict[int, str] = {}
            remaining = set(range(k_actual))

            # 1. Highest value centroid (monetary + frequency - recency) -> VIP
            vip_cid = max(
                remaining,
                key=lambda cid: centroids[cid][2] + centroids[cid][1] - 0.5 * centroids[cid][0],
            )
            cluster_labels[vip_cid] = 'vip'
            remaining.remove(vip_cid)

            # 2. Lapsed / highest recency centroid -> At-Risk (when k >= 3 or clearly stale)
            if remaining:
                stale_cid = max(remaining, key=lambda cid: centroids[cid][0])
                avg_recency = sum(m['recency_days'] for m in cluster_members[stale_cid]) / len(cluster_members[stale_cid])
                if k_actual >= 3 or avg_recency >= 45:
                    cluster_labels[stale_cid] = 'at_risk'
                    remaining.remove(stale_cid)

            # 3. Highest repeat frequency among remaining -> Loyal Regular
            if remaining:
                loyal_cid = max(remaining, key=lambda cid: centroids[cid][1] + 0.5 * centroids[cid][2])
                avg_freq = sum(m['frequency'] for m in cluster_members[loyal_cid]) / len(cluster_members[loyal_cid])
                if k_actual >= 3 or avg_freq >= 2.0:
                    cluster_labels[loyal_cid] = 'loyal'
                    remaining.remove(loyal_cid)

            # 4. Remaining -> Promising New Buyer
            for cid in remaining:
                cluster_labels[cid] = 'new_buyer'

            for b, cid in zip(buyers, assignments):
                records_to_create.append(
                    CustomerSegment(
                        user_id=b['user_id'],
                        segment=cluster_labels[cid],
                        recency_days=b['recency_days'],
                        frequency=b['frequency'],
                        monetary=b['monetary_dec'],
                        clicks_count=b['clicks_count'],
                        browse_to_buy_ratio=b['ratio'],
                        cluster_id=cid + 1,
                    )
                )

    with transaction.atomic():
        CustomerSegment.objects.all().delete()
        if records_to_create:
            CustomerSegment.objects.bulk_create(records_to_create, batch_size=500)

    counts: dict[str, int] = defaultdict(int)
    for rec in records_to_create:
        counts[rec.segment] += 1
    return {'segmented_users': len(records_to_create), 'segments': dict(counts)}


def train_product_similarities(top_k: int = 6) -> dict:
    """Compute weighted item-item cosine similarity from clicks, carts, and orders."""
    active_products = list(
        Product.objects.filter(is_active=True).values('id', 'category_id')
    )
    if len(active_products) < 2:
        ProductSimilarity.objects.all().delete()
        return {'pairs': 0}

    active_ids = {p['id'] for p in active_products}
    category_by_product = {p['id']: p['category_id'] for p in active_products}

    session_to_user = {
        sid: uid
        for sid, uid in UserEvent.objects.filter(user_id__isnull=False)
        .values_list('session_id', 'user_id')
        .distinct()
        if sid
    }

    cutoff = timezone.now() - timedelta(days=180)
    actor_items: dict[str, dict] = defaultdict(lambda: defaultdict(float))

    recent_events = (
        UserEvent.objects.filter(
            product_id__in=active_ids,
            event_type__in= tuple(EVENT_WEIGHTS.keys()),
            created_at__gte=cutoff,
        )
        .order_by('-created_at')
        .values_list('session_id', 'user_id', 'product_id', 'event_type')[:25000]
    )
    for sid, uid, pid, etype in recent_events:
        resolved_uid = uid or session_to_user.get(sid)
        actor = f'u:{resolved_uid}' if resolved_uid else f's:{sid}'
        weight = EVENT_WEIGHTS.get(etype, 0.0)
        if weight > 0:
            actor_items[actor][pid] = min(12.0, actor_items[actor][pid] + weight)

    paid_items = (
        OrderItem.objects.filter(
            product_id__in=active_ids,
            order__status__in=ELIGIBLE_ORDER_STATUSES,
        )
        .values_list('order_id', 'order__user_id', 'product_id', 'quantity')[:25000]
    )
    for oid, uid, pid, qty in paid_items:
        actor = f'u:{uid}' if uid else f'o:{oid}'
        actor_items[actor][pid] = min(12.0, actor_items[actor][pid] + 5.0 * min(int(qty or 1), 3))

    norms_sq: dict = defaultdict(float)
    dot_products: dict = defaultdict(lambda: defaultdict(float))

    for items_map in actor_items.values():
        entries = list(items_map.items())
        for pid, w in entries:
            norms_sq[pid] += w * w
        if len(entries) < 2:
            continue
        for i in range(len(entries)):
            pid_a, w_a = entries[i]
            for j in range(i + 1, len(entries)):
                pid_b, w_b = entries[j]
                prod = w_a * w_b
                dot_products[pid_a][pid_b] += prod
                dot_products[pid_b][pid_a] += prod

    norms = {pid: math.sqrt(val) for pid, val in norms_sq.items() if val > 0}
    similarity_rows: list[ProductSimilarity] = []

    for pid_a in active_ids:
        cat_a = category_by_product.get(pid_a)
        scored: list[tuple[float, object]] = []
        norm_a = norms.get(pid_a, 0.0)

        candidates = set(dot_products.get(pid_a, {}).keys())
        # Include same-category items with a mild cold-start affinity bonus.
        if cat_a:
            for p in active_products:
                if p['category_id'] == cat_a and p['id'] != pid_a:
                    candidates.add(p['id'])

        for pid_b in candidates:
            if pid_b == pid_a:
                continue
            cos = 0.0
            if norm_a > 0 and norms.get(pid_b, 0.0) > 0:
                cos = dot_products[pid_a].get(pid_b, 0.0) / (norm_a * norms[pid_b])
            cat_bonus = 0.08 if (cat_a and cat_a == category_by_product.get(pid_b)) else 0.0
            total_score = round(min(1.0, cos + cat_bonus), 4)
            if total_score > 0:
                scored.append((total_score, pid_b))

        scored.sort(key=lambda item: (-item[0], str(item[1])))
        for score_val, pid_b in scored[:top_k]:
            similarity_rows.append(
                ProductSimilarity(source_id=pid_a, target_id=pid_b, score=score_val)
            )

    with transaction.atomic():
        ProductSimilarity.objects.all().delete()
        if similarity_rows:
            ProductSimilarity.objects.bulk_create(similarity_rows, batch_size=500)

    return {'pairs': len(similarity_rows)}


def increment_bandit_counters(events: list[UserEvent]) -> None:
    """Atomically increment product bandit counters on event ingestion."""
    deltas: dict = defaultdict(lambda: defaultdict(int))
    field_map = {
        'product_impression': 'impressions',
        'product_click': 'clicks',
        'product_view': 'views',
        'add_to_cart': 'cart_adds',
        'purchase': 'purchases',
    }
    for evt in events:
        if not evt.product_id:
            continue
        col = field_map.get(evt.event_type)
        if col:
            deltas[evt.product_id][col] += 1

    if not deltas:
        return

    existing_ids = set(
        ProductBanditStat.objects.filter(product_id__in=deltas.keys())
        .values_list('product_id', flat=True)
    )
    missing = [
        ProductBanditStat(product_id=pid)
        for pid in deltas.keys()
        if pid not in existing_ids
    ]
    if missing:
        ProductBanditStat.objects.bulk_create(missing, ignore_conflicts=True)

    for pid, counts in deltas.items():
        update_kwargs = {col: F(col) + val for col, val in counts.items()}
        ProductBanditStat.objects.filter(product_id=pid).update(**update_kwargs)


def record_paid_order(order: Order) -> None:
    """Increment bandit purchase counters when an order is confirmed paid."""
    items = list(order.items.exclude(product_id=None).values_list('product_id', 'quantity'))
    if not items:
        return
    pids = {pid for pid, _ in items}
    existing = set(
        ProductBanditStat.objects.filter(product_id__in=pids).values_list('product_id', flat=True)
    )
    missing = [ProductBanditStat(product_id=pid) for pid in pids if pid not in existing]
    if missing:
        ProductBanditStat.objects.bulk_create(missing, ignore_conflicts=True)
    for pid, qty in items:
        ProductBanditStat.objects.filter(product_id=pid).update(
            purchases=F('purchases') + max(1, int(qty or 1))
        )


def sync_bandit_stats() -> dict:
    """Reconcile ProductBanditStat from historical events and paid orders."""
    active_ids = list(Product.objects.filter(is_active=True).values_list('id', flat=True))
    if not active_ids:
        return {'products': 0}

    grouped_events = (
        UserEvent.objects.filter(product_id__in=active_ids)
        .values('product_id', 'event_type')
        .annotate(c=Count('id'))
    )
    stats_map: dict = {
        pid: {'impressions': 0, 'clicks': 0, 'views': 0, 'cart_adds': 0, 'purchases': 0}
        for pid in active_ids
    }
    field_map = {
        'product_impression': 'impressions',
        'product_click': 'clicks',
        'product_view': 'views',
        'add_to_cart': 'cart_adds',
        'purchase': 'purchases',
    }
    for row in grouped_events:
        col = field_map.get(row['event_type'])
        if col and row['product_id'] in stats_map:
            stats_map[row['product_id']][col] += int(row['c'])

    paid_purchases = (
        OrderItem.objects.filter(
            product_id__in=active_ids,
            order__status__in=ELIGIBLE_ORDER_STATUSES,
        )
        .values('product_id')
        .annotate(units=Sum('quantity'))
    )
    for row in paid_purchases:
        pid = row['product_id']
        if pid in stats_map:
            stats_map[pid]['purchases'] = max(stats_map[pid]['purchases'], int(row['units'] or 0))

    rows = [
        ProductBanditStat(product_id=pid, **vals)
        for pid, vals in stats_map.items()
    ]
    with transaction.atomic():
        ProductBanditStat.objects.filter(product_id__in=active_ids).delete()
        ProductBanditStat.objects.bulk_create(rows, batch_size=500)

    return {'products': len(rows)}


def bandit_score(
    stat: ProductBanditStat | None,
    rng: random.Random | None = None,
    deterministic: bool = False,
) -> float:
    """Sample Thompson Sampling Beta posterior for a product's conversion utility."""
    impressions = stat.impressions if stat else 0
    clicks = stat.clicks if stat else 0
    views = stat.views if stat else 0
    cart_adds = stat.cart_adds if stat else 0
    purchases = stat.purchases if stat else 0

    trials = float(max(impressions, views + clicks, 1))
    reward = min(
        trials,
        0.25 * clicks + 0.35 * views + 1.5 * cart_adds + 3.0 * purchases,
    )
    # Sliding-window damping so newer items can still compete via exploration.
    if trials > 150.0:
        scale = 150.0 / trials
        trials = 150.0
        reward *= scale

    alpha = 1.5 + reward
    beta = 3.5 + max(0.0, trials - reward)
    if deterministic:
        return alpha / (alpha + beta)
    generator = rng or random
    return generator.betavariate(alpha, beta)


def rank_products_bandit(products: list, seed: int | None = None, deterministic: bool = False) -> list:
    """Rank products using Thompson Sampling while keeping in-stock products first."""
    if not products:
        return []
    product_list = list(products)
    stats_by_pid = {
        s.product_id: s
        for s in ProductBanditStat.objects.filter(product_id__in=[p.id for p in product_list])
    }
    rng = random.Random(seed) if seed is not None else random.Random()
    scored = [
        (
            1 if p.is_in_stock else 0,
            bandit_score(stats_by_pid.get(p.id), rng=rng, deterministic=deterministic),
            p,
        )
        for p in product_list
    ]
    scored.sort(key=lambda item: (-item[0], -item[1]))
    return [item[2] for item in scored]


def _extract_session_features(events_for_session: list[dict]) -> tuple[list[float], int]:
    counts: dict[str, int] = defaultdict(int)
    first_ts = None
    last_ts = None
    is_auth = 0.0
    for e in events_for_session:
        counts[e['event_type']] += 1
        ts = e['created_at']
        if first_ts is None or ts < first_ts:
            first_ts = ts
        if last_ts is None or ts > last_ts:
            last_ts = ts
        if e['user_id'] is not None:
            is_auth = 1.0

    duration_min = 0.0
    if first_ts and last_ts:
        duration_min = min(120.0, max(0.0, (last_ts - first_ts).total_seconds() / 60.0))

    label = 1 if counts['purchase'] > 0 else 0
    features = [
        float(counts['product_view']),
        float(counts['product_click']),
        float(counts['add_to_cart']),
        float(counts['remove_from_cart']),
        float(counts['search']),
        1.0 if counts['checkout_start'] > 0 else 0.0,
        round(duration_min, 3),
        is_auth,
    ]
    return features, label


def train_conversion_propensity() -> dict:
    """Train pure-Python L2-regularized Logistic Regression via SGD on sessions."""
    cutoff = timezone.now() - timedelta(days=90)
    raw_events = list(
        UserEvent.objects.filter(created_at__gte=cutoff)
        .order_by('created_at')
        .values('session_id', 'user_id', 'event_type', 'created_at')[:30000]
    )

    sessions: dict[str, list[dict]] = defaultdict(list)
    for e in raw_events:
        if e['session_id']:
            sessions[e['session_id']].append(e)

    # Also mark sessions belonging to users who completed a paid order shortly after browsing.
    paid_user_ids = set(
        Order.objects.filter(status__in=ELIGIBLE_ORDER_STATUSES, created_at__gte=cutoff, user_id__isnull=False)
        .values_list('user_id', flat=True)
    )

    X_raw: list[list[float]] = []
    y_labels: list[int] = []
    for sid, evts in sessions.items():
        feats, label = _extract_session_features(evts)
        if label == 0 and any(e['user_id'] in paid_user_ids for e in evts if e['user_id']):
            if feats[2] > 0 or feats[5] > 0:
                label = 1
        X_raw.append(feats)
        y_labels.append(label)

    n_samples = len(X_raw)
    n_pos = sum(y_labels)
    n_neg = n_samples - n_pos

    if n_samples < 10 or n_pos == 0 or n_neg == 0:
        state, _ = PropensityModelState.objects.update_or_create(
            pk=1,
            defaults={
                **DEFAULT_PROPENSITY,
                'sample_count': n_samples,
                'accuracy': 1.0 if n_samples == 0 else round(max(n_pos, n_neg) / n_samples, 4),
            },
        )
        return {'sample_count': state.sample_count, 'mode': 'calibrated_prior', 'accuracy': state.accuracy}

    X_scaled, means, stds = standardize_matrix(X_raw)
    dims = len(PROPENSITY_FEATURES)
    weights = [0.0] * dims
    bias = 0.0

    # Balanced class weights keep minority conversion events informative.
    w_pos = n_samples / (2.0 * n_pos)
    w_neg = n_samples / (2.0 * n_neg)
    rng = random.Random(42)
    indices = list(range(n_samples))

    for epoch in range(60):
        lr = 0.08 / (1.0 + 0.03 * epoch)
        rng.shuffle(indices)
        for idx in indices:
            x = X_scaled[idx]
            y = y_labels[idx]
            sample_w = w_pos if y == 1 else w_neg
            z = bias + sum(w * xi for w, xi in zip(weights, x))
            pred = _sigmoid(z)
            err = (pred - y) * sample_w
            for d in range(dims):
                grad = err * x[d] + 0.02 * weights[d]
                weights[d] -= lr * grad
            bias -= lr * err

    correct = 0
    for x, y in zip(X_scaled, y_labels):
        pred_cls = 1 if _sigmoid(bias + sum(w * xi for w, xi in zip(weights, x))) >= 0.5 else 0
        if pred_cls == y:
            correct += 1
    accuracy = round(correct / n_samples, 4)

    state, _ = PropensityModelState.objects.update_or_create(
        pk=1,
        defaults={
            'feature_names': PROPENSITY_FEATURES,
            'weights': [round(w, 6) for w in weights],
            'bias': round(bias, 6),
            'means': [round(m, 6) for m in means],
            'stds': [round(s, 6) for s in stds],
            'sample_count': n_samples,
            'accuracy': accuracy,
        },
    )
    return {'sample_count': state.sample_count, 'mode': 'trained_sgd', 'accuracy': state.accuracy}


def predict_session_propensity(session_id: str, user=None) -> dict:
    """Score a live shopping session's conversion likelihood in <1ms."""
    evts = []
    if session_id:
        evts = list(
            UserEvent.objects.filter(session_id=session_id)
            .order_by('created_at')
            .values('event_type', 'created_at', 'user_id')[:200]
        )
    if user and getattr(user, 'is_authenticated', False):
        for e in evts:
            if e['user_id'] is None:
                e['user_id'] = user.id

    features, converted = _extract_session_features(evts)
    if user and getattr(user, 'is_authenticated', False):
        features[7] = 1.0

    state = PropensityModelState.objects.filter(pk=1).first()
    weights = state.weights if (state and len(state.weights) == len(PROPENSITY_FEATURES)) else DEFAULT_PROPENSITY['weights']
    means = state.means if (state and len(state.means) == len(PROPENSITY_FEATURES)) else DEFAULT_PROPENSITY['means']
    stds = state.stds if (state and len(state.stds) == len(PROPENSITY_FEATURES)) else DEFAULT_PROPENSITY['stds']
    bias = state.bias if state else DEFAULT_PROPENSITY['bias']

    scaled = [(x - m) / (s if s > 1e-12 else 1.0) for x, m, s in zip(features, means, stds)]
    prob = round(_sigmoid(bias + sum(w * xi for w, xi in zip(weights, scaled))), 4)

    views, clicks, cart_adds, cart_removes, _, checkout_started, duration_min, _ = features
    if prob >= 0.65:
        intent = 'high'
    elif prob >= 0.35 or cart_adds >= 1:
        intent = 'medium'
    else:
        intent = 'low'

    # Recommend a calm, non-spammy nudge only when hesitation signals appear with items in bag.
    nudge = 'none'
    if not converted and cart_adds >= 1:
        if cart_removes >= 1 or (views >= 3 and checkout_started == 0):
            nudge = 'checkout_assistance'
        elif checkout_started == 0 and (prob < 0.55 or duration_min >= 2.0):
            nudge = 'delivery_reassurance'

    return {
        'conversion_probability': prob,
        'intent_level': intent,
        'recommended_nudge': nudge,
        'signals': {
            'views': int(views),
            'clicks': int(clicks),
            'cart_adds': int(cart_adds),
            'cart_removes': int(cart_removes),
        },
    }


def recommend_product_ids(
    queryset,
    *,
    product_slug: str | None = None,
    session_id: str | None = None,
    user=None,
    limit: int = 4,
) -> list:
    """Return personalized or item-to-item ML-ranked Product instances."""
    limit = max(1, min(int(limit), 12))

    # 1. Item-to-item mode (Product Detail Page: Frequently Viewed & Bought Together)
    if product_slug:
        source = Product.objects.filter(slug=product_slug, is_active=True).only('id', 'category_id').first()
        if not source:
            return []
        sim_ids = list(
            ProductSimilarity.objects.filter(source_id=source.id, target__is_active=True)
            .order_by('-score')
            .values_list('target_id', flat=True)[:limit * 2]
        )
        candidates = list(queryset.filter(id__in=sim_ids))
        score_order = {pid: idx for idx, pid in enumerate(sim_ids)}
        candidates.sort(key=lambda p: (0 if p.is_in_stock else 1, score_order.get(p.id, 999)))

        if len(candidates) < limit:
            exclude_ids = {source.id} | {p.id for p in candidates}
            extra_qs = queryset.exclude(id__in=exclude_ids)
            if source.category_id:
                same_cat = list(extra_qs.filter(category_id=source.category_id)[:limit])
                candidates.extend(rank_products_bandit(same_cat))
            if len(candidates) < limit:
                exclude_ids = {source.id} | {p.id for p in candidates}
                fallback = list(queryset.exclude(id__in=exclude_ids)[:limit * 2])
                candidates.extend(rank_products_bandit(fallback))
        return candidates[:limit]

    # 2. Personalized session/user collaborative filtering + Thompson Sampling bandit fallback
    seed_product_ids: list = []
    if user and getattr(user, 'is_authenticated', False):
        seed_product_ids.extend(
            UserEvent.objects.filter(user_id=user.id, product_id__isnull=False)
            .order_by('-created_at')
            .values_list('product_id', flat=True)[:8]
        )
    if session_id:
        seed_product_ids.extend(
            UserEvent.objects.filter(session_id=session_id, product_id__isnull=False)
            .order_by('-created_at')
            .values_list('product_id', flat=True)[:8]
        )

    dedup_seeds = list(dict.fromkeys(seed_product_ids))
    results = []
    if dedup_seeds:
        neighbor_scores: dict = defaultdict(float)
        sims = ProductSimilarity.objects.filter(
            source_id__in=dedup_seeds,
            target__is_active=True,
        ).values_list('source_id', 'target_id', 'score')
        seed_set = set(dedup_seeds)
        for _, target_id, score in sims:
            if target_id not in seed_set:
                neighbor_scores[target_id] += score

        if neighbor_scores:
            ranked_ids = [
                pid for pid, _ in sorted(neighbor_scores.items(), key=lambda kv: -kv[1])[:limit * 2]
            ]
            by_id = {p.id: p for p in queryset.filter(id__in=ranked_ids)}
            results = [by_id[pid] for pid in ranked_ids if pid in by_id]
            results.sort(key=lambda p: (0 if p.is_in_stock else 1, -neighbor_scores[p.id]))

    if len(results) < limit:
        existing_ids = {p.id for p in results}
        pool = list(queryset.exclude(id__in=existing_ids)[:24])
        results.extend(rank_products_bandit(pool))

    return results[:limit]


def train_all_models(prune_days: int | None = None) -> dict:
    """Run all lightweight ML training passes and optional event pruning."""
    pruned = 0
    if prune_days and prune_days > 0:
        cutoff = timezone.now() - timedelta(days=prune_days)
        pruned, _ = UserEvent.objects.filter(created_at__lt=cutoff).delete()

    bandit = sync_bandit_stats()
    similarities = train_product_similarities()
    segments = train_customer_segments()
    propensity = train_conversion_propensity()
    return {
        'pruned_events': pruned,
        'bandit': bandit,
        'similarities': similarities,
        'segments': segments,
        'propensity': propensity,
    }
