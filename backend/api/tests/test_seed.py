import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from api.models import Person, Round


@pytest.mark.django_db
def test_seed_demo_adds_16_people_and_refuses_twice():
    call_command("seed_demo")
    assert Person.objects.count() == 16
    assert Round.objects.count() == 3
    assert Round.objects.filter(k=3, confirmed=True).count() == 3
    with pytest.raises(CommandError):
        call_command("seed_demo")
    call_command("seed_demo", "--reset")
    assert Person.objects.count() == 16
    assert Round.objects.count() == 3
