from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET

from hazards.models import RoadHazard
from thermal.models import DetectionEvent

from .forms import SettingsForm
from .models import SystemSettings
from .runtime import get_runtime


def dashboard(request):
    get_runtime()  # makes sure the sensor loop is running
    return render(request, "core/dashboard.html")


def settings_view(request):
    instance = SystemSettings.load()
    form = SettingsForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        get_runtime().invalidate()
        messages.success(request, "Settings saved. Changes apply within a couple of seconds.")
        return redirect("core:settings")
    return render(request, "core/settings.html", {"form": form, "groups": form.grouped()})


@require_GET
def api_status(request):
    runtime = get_runtime()
    cfg = SystemSettings.load()
    snap = runtime.snapshot()
    thermal = snap["thermal"] or {}
    return JsonResponse({
        "mode": "simulation" if cfg.simulation_mode else "hardware",
        "started": snap["started"],
        "sensors": snap["sensors"],
        "thermal": {k: thermal.get(k) for k in ("alert_active", "beep_seq", "browser_beep", "detections", "target_distance_m")},
        "gps": snap["gps"],
        "latest_events": [e.to_dict() for e in DetectionEvent.objects.all()[:5]],
        "latest_hazards": [h.to_dict() for h in RoadHazard.objects.all()[:5]],
        "hazard_count": RoadHazard.objects.count(),
    })