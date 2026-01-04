from django.core.management.base import BaseCommand
from core.tasks import finalize_timed_out_attempts

class Command(BaseCommand):
    help = 'Finalize timed out exam attempts (fallback for cron)'

    def handle(self, *args, **options):
        res = finalize_timed_out_attempts.run(None)
        self.stdout.write(self.style.SUCCESS(f"Finalized: {res.get('finalized') if isinstance(res, dict) else res}"))
