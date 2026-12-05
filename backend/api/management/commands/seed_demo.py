"""Seed demo data. Owner: lane C.

    python manage.py seed_demo           # refuses if the DB already has people
    python manage.py seed_demo --reset   # wipes people and rounds first

Today it adds 16 people. TODO(lane C): also confirm 3 rounds with k = 3 chosen by
grouping.group_round, once confirm is implemented (demo step 3 in SPEC.md section 8).
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from grouping import group_round
from api.models import Person, Round
from api.services import save_round, w_from_db

NAMES = [
    "Ana", "Ben", "Cai", "Dev", "Eli", "Fay", "Gus", "Hana",
    "Ivo", "Jun", "Kai", "Lea", "Max", "Nia", "Omar", "Pia",
]


class Command(BaseCommand):
    help = "Seed 16 demo people."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete all people and rounds first.")

    @transaction.atomic
    def handle(self, *args, reset: bool, **options):
        if reset:
            Round.objects.all().delete()
            Person.objects.all().delete()
        elif Person.objects.exists():
            raise CommandError("Database already has people; rerun with --reset to replace them.")
        people = Person.objects.bulk_create(Person(name=n) for n in NAMES)
        for seed in range(3):
            person_ids = [person.id for person in people]
            result = group_round(person_ids, w_from_db(), k=3, seed=seed)
            save_round(3, result.groups)
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(NAMES)} people and 3 rounds."))
