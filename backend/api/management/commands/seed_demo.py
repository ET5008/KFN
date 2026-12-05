"""Seed demo data. Owner: lane C.

    python manage.py seed_demo           # adds 16 people and 3 confirmed rounds
    python manage.py seed_demo --reset   # wipes people and rounds first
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
    help = "Seed 16 demo people and 3 confirmed rounds with k = 3."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete all people and rounds first.")

    @transaction.atomic
    def handle(self, *args, reset: bool, **options):
        if reset:
            Round.objects.all().delete()
            Person.objects.all().delete()
        elif Person.objects.exists():
            raise CommandError("Database already has people; rerun with --reset to replace them.")
        people = Person.objects.bulk_create(Person(name=name) for name in NAMES)
        person_ids = [person.id for person in people]
        k = 3
        for seed in range(3):
            result = group_round(person_ids, w_from_db(), k=k, seed=seed)
            save_round(k, result.groups)
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(NAMES)} people and 3 rounds."))
