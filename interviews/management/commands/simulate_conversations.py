import time

from django.core.management.base import BaseCommand, CommandError

from interviews.models import Conversation
from interviews.services.openai_client import OpenAITextClient
from interviews.services.simulation import simulate_conversation


class Command(BaseCommand):
    help = "Run multi-agent interview simulation and save conversations."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=100)
        parser.add_argument("--questions", type=int, default=6)
        parser.add_argument("--max-retries", type=int, default=3)
        parser.add_argument(
            "--organization",
            type=str,
            default="Northstar Manufacturing Group",
        )
        parser.add_argument(
            "--interviewer-model",
            type=str,
            default="gpt-4.1-nano",
        )
        parser.add_argument(
            "--employee-model",
            type=str,
            default="gpt-4.1-nano",
        )

    def handle(self, *args, **options):
        count = max(1, options["count"])
        questions = min(max(5, options["questions"]), 10)
        max_retries = max(1, options["max_retries"])
        organization = options["organization"].strip()

        self.stdout.write(
            f"Simulating {count} conversations with {questions} questions each for '{organization}'..."
        )

        try:
            client = OpenAITextClient()
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        for idx in range(1, count + 1):
            result = None
            last_exception = None

            for attempt in range(1, max_retries + 1):
                try:
                    result = simulate_conversation(
                        client=client,
                        organization_name=organization,
                        conversation_index=idx,
                        question_count=questions,
                        interviewer_model=options["interviewer_model"],
                        employee_model=options["employee_model"],
                    )
                    break
                except Exception as exc:  # noqa: BLE001
                    last_exception = exc
                    self.stdout.write(
                        self.style.WARNING(
                            f"[{idx}/{count}] attempt {attempt}/{max_retries} failed: {exc}"
                        )
                    )
                    if attempt < max_retries:
                        time.sleep(min(2**attempt, 8))

            if result is None:
                raise CommandError(
                    f"Conversation {idx} failed after {max_retries} attempts. "
                    f"Partial run stopped. Last error: {last_exception}"
                )

            conversation = Conversation.objects.create(**result)
            self.stdout.write(
                self.style.SUCCESS(
                    f"[{idx}/{count}] saved conversation {conversation.conversation_uid}"
                )
            )

        self.stdout.write(self.style.SUCCESS("Simulation complete."))
