from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .models import Tea


@require_GET
def tea_list(request):
    search = request.GET.get("search", "").strip()
    teas = Tea.objects.all()

    if search:
        teas = teas.filter(name__icontains=search)

    result = list(teas.values("id", "name", "tea_type", "country", "price"))
    return JsonResponse(result, safe=False)