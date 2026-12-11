from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from core.runtime import get_runtime

from .models import DetectionEvent


def index(request):
    get_runtime()
    return render(request, "thermal/index.html")


@require_GET
def api_state(request):
    runtime = get_runtime()
    snap = runtime.thermal.snapshot() if runtime.thermal else {"camera": {"state": "disabled", "message": "Not started"}}
    snap["sensor"] = runtime.sensor_status.get("thermal")
    return JsonResponse(snap)


@require_GET
def api_events(request):
    events = DetectionEvent.objects.all()[:50]
    return JsonResponse({"results": [e.to_dict() for e in events]})