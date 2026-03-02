from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Run full assignment flow: simulate conversations, then analyze them."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=100)
        parser.add_argument("--questions", type=int, default=6)
        parser.add_argument("--max-retries", type=int, default=3)
        parser.add_argument(
            "--organization",
            type=str,
            default="Northstar Manufacturing Group",
        )
        parser.add_argument("--interviewer-model", type=str, default="gpt-4.1-nano")
        parser.add_argument("--employee-model", type=str, default="gpt-4.1-nano")

    def handle(self, *args, **options):
        call_command(
            "simulate_conversations",
            count=options["count"],
            questions=options["questions"],
            max_retries=options["max_retries"],
            organization=options["organization"],
            interviewer_model=options["interviewer_model"],
            employee_model=options["employee_model"],
        )

        call_command("analyze_conversations", limit=options["count"])

        self.stdout.write(
            self.style.SUCCESS("End-to-end pipeline finished successfully.")
        )
