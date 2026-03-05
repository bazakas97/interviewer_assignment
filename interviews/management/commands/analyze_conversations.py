from django.core.management.base import BaseCommand, CommandError

from interviews.models import AnalysisSnapshot, Conversation
from interviews.services.analysis import build_recommendation
from interviews.services.board_insights import build_board_report


class Command(BaseCommand):
    help = "Analyze simulated interviews and persist one board-level recommendation."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=100,
            help="Analyze the most recent N conversations.",
        )
        parser.add_argument(
            "--no-llm-insights",
            action="store_true",
            help="Disable LLM enrichment for board report insights.",
        )
        parser.add_argument(
            "--insight-model",
            type=str,
            default="",
            help="Optional model override for the board insight LLM pass.",
        )

    def handle(self, *args, **options):
        limit = max(1, options["limit"])

        conversations = list(Conversation.objects.all()[:limit])
        if not conversations:
            raise CommandError(
                "No conversations found. Run `python manage.py simulate_conversations` first."
            )

        analysis = build_recommendation(conversations)
        board_report = build_board_report(
            conversations=conversations,
            analysis_payload=analysis,
            use_llm=not options["no_llm_insights"],
            model=options["insight_model"] or None,
        )
        analysis.setdefault("details", {})["board_report"] = board_report
        snapshot = AnalysisSnapshot.objects.create(**analysis)

        self.stdout.write(self.style.SUCCESS("Analysis complete."))
        self.stdout.write(f"Snapshot ID: {snapshot.id}")
        self.stdout.write(f"Most important thing: {snapshot.recommendation}")
        self.stdout.write(
            f"Board report mode: {snapshot.details.get('board_report', {}).get('generation_mode', 'unknown')}"
        )
