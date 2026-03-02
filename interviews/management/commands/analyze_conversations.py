from django.core.management.base import BaseCommand, CommandError

from interviews.models import AnalysisSnapshot, Conversation
from interviews.services.analysis import build_recommendation


class Command(BaseCommand):
    help = "Analyze simulated interviews and persist one board-level recommendation."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=100,
            help="Analyze the most recent N conversations.",
        )

    def handle(self, *args, **options):
        limit = max(1, options["limit"])

        conversations = list(Conversation.objects.all()[:limit])
        if not conversations:
            raise CommandError(
                "No conversations found. Run `python manage.py simulate_conversations` first."
            )

        analysis = build_recommendation(conversations)
        snapshot = AnalysisSnapshot.objects.create(**analysis)

        self.stdout.write(self.style.SUCCESS("Analysis complete."))
        self.stdout.write(f"Snapshot ID: {snapshot.id}")
        self.stdout.write(f"Most important thing: {snapshot.recommendation}")
