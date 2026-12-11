import json

from django.core.exceptions import ValidationError
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from core.runtime import get_runtime

from .models import RoadHazard


@ensure_csrf_cookie
def index(request):
    get_runtime()
    return render(request, "hazards/index.html", {"types": RoadHazard.HazardType.choices})


@require_GET
def api_list(request):
    qs = RoadHazard.objects.all()
    hazard_type = request.GET.get("type")
    if hazard_type:
        if hazard_type not in RoadHazard.HazardType.values:
            return JsonResponse({"error": "Unknown hazard type"}, status=400)
        qs = qs.filter(hazard_type=hazard_type)
    counts = dict(RoadHazard.objects.order_by().values_list("hazard_type").annotate(n=Count("id")))
    return JsonResponse({"results": [h.to_dict() for h in qs[:500]], "counts": counts})


@require_POST
def api_manual(request):
    """Record a hazard reported by the user. Uses the current GPS fix unless coordinates are given."""
    try:
        data = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    lat, lon = data.get("latitude"), data.get("longitude")
    speed = None
    if lat is None or lon is None:
        runtime = get_runtime()
        fix = runtime.hazards.current_fix() if runtime.hazards else None
        if fix is None:
            return JsonResponse({"error": "No GPS fix available. Provide latitude and longitude."}, status=400)
        lat, lon, speed = fix.latitude, fix.longitude, fix.speed_kmh

    hazard = RoadHazard(
        hazard_type=data.get("hazard_type", ""), latitude=lat, longitude=lon, speed_kmh=speed,
        confidence=1.0, source=RoadHazard.Source.MANUAL, sensor_data={"reported_by": "user"},
    )
    try:
        hazard.full_clean()
    except ValidationError as exc:
        return JsonResponse({"error": exc.message_dict}, status=400)
    hazard.save()
    return JsonResponse(hazard.to_dict(), status=201)
