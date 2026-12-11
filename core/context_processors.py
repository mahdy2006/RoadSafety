from django.db import DatabaseError

from .models import SystemSettings


def system(request):
    """Expose the simulation flag to every template (drives the mode badge)."""
    try:
        return {"sim_mode": SystemSettings.load().simulation_mode}
    except DatabaseError:  # e.g. before the first migrate
        return {"sim_mode": True}