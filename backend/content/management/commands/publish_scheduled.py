from django.core.management.base import BaseCommand

from content.services import publish_due


class Command(BaseCommand):
    help = "Publish scheduled posts that are due. Run every minute from cron or a task runner."

    def handle(self, *args, **options):
        self.stdout.write(f"Published {publish_due()} scheduled post(s).")
