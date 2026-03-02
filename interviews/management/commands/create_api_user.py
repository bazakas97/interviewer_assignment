from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create or update the API user for Basic Auth."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--password", required=True)

    def handle(self, *args, **options):
        username = options["username"].strip()
        password = options["password"].strip()

        if not username or not password:
            raise CommandError("Both --username and --password are required.")

        User = get_user_model()
        user, created = User.objects.get_or_create(username=username)
        user.set_password(password)
        user.is_active = True
        user.save()

        if created:
            self.stdout.write(self.style.SUCCESS(f"Created API user: {username}"))
        else:
            self.stdout.write(self.style.SUCCESS(f"Updated password for API user: {username}"))
