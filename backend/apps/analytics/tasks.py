from celery import shared_task
from .ml import train_all_models


@shared_task
def refresh_analytics_models():
    return train_all_models(prune_days=180)
