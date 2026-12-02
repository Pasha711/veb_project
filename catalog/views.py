from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, render

from .filters import CHOICE_FILTERS, DEFAULT_ORDERING, ORDERING, filter_teas, get_values
from .models import FlavorNote, Origin, Tea

PAGE_SIZE = 12


def tea_list(request):
    teas = filter_teas(Tea.objects.filter(is_active=True).select_related('origin'), request.GET)
    page = Paginator(teas, PAGE_SIZE).get_page(request.GET.get('page'))

    query = request.GET.copy()
    query.pop('page', None)

    selected = {key: get_values(request.GET, key) for key in CHOICE_FILTERS + ('flavor', 'origin')}
    ordering = request.GET.get('ordering')

    return render(request, 'catalog/tea_list.html', {
        'page': page,
        'query': query.urlencode(),
        'search': request.GET.get('search', ''),
        'selected': selected,
        'ordering': ordering if ordering in ORDERING else DEFAULT_ORDERING,
        'ordering_options': ORDERING.items(),
        'tea_types': Tea.TeaType.choices,
        'processing_choices': Tea.Processing.choices,
        'fermentation_choices': Tea.Fermentation.choices,
        'flavors': FlavorNote.objects.all(),
        'origins': Origin.objects.all(),
    })


def tea_detail(request, pk):
    tea = get_object_or_404(
        Tea.objects.select_related('origin').prefetch_related('flavor_notes'),
        pk=pk, is_active=True,
    )
    return render(request, 'catalog/tea_detail.html', {'tea': tea})


def origin_list(request):
    origins = Origin.objects.annotate(tea_count=Count('teas', filter=Q(teas__is_active=True)))
    return render(request, 'catalog/origin_list.html', {'origins': origins})


def origin_detail(request, pk):
    origin = get_object_or_404(Origin, pk=pk)
    teas = origin.teas.filter(is_active=True).select_related('origin').order_by('-popularity', 'name')
    return render(request, 'catalog/origin_detail.html', {'origin': origin, 'teas': teas})
