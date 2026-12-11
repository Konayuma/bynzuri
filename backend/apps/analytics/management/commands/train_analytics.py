from django.core.management.base import BaseCommand
from apps.analytics.ml import train_all_models


class Command(BaseCommand):
    help = 'Train lightweight ML models (RFM K-Means++, item similarity, Thompson bandit, SGD propensity).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--prune-days',
            type=int,
            default=180,
            help='Delete raw UserEvent rows older than this many days (0 to disable).',
        )

    def handle(self, *args, **options):
        prune_days = options['prune_days'] or None
        summary = train_all_models(prune_days=prune_days)
        self.stdout.write(
            self.style.SUCCESS(
                f"Trained lightweight ML models: "
                f"segments={summary['segments']['segmented_users']}, "
                f"similarity_pairs={summary['similarities']['pairs']}, "
                f"propensity_samples={summary['propensity']['sample_count']} "
                f"({summary['propensity']['mode']})"
            )
        )
