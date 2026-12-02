"""Пошук, фільтри та сортування каталогу. Спільні для REST API і HTML-сторінок.

Параметри запиту (усі необов'язкові):
    search        — частина назви, країни або регіону
    tea_type      — green, black, oolong, white, puerh, herbal
    processing    — спосіб обробки (Tea.Processing)
    fermentation  — ступінь ферментації (Tea.Fermentation)
    flavor        — назва смакової ноти
    origin        — id регіону походження
    ordering      — -popularity (за замовчуванням), price, -price, name

Для фільтрів можна передати кілька значень: ?tea_type=green,black або ?tea_type=green&tea_type=black.
"""

ORDERING = {
    '-popularity': 'Спочатку популярні',
    'price': 'Спочатку дешевші',
    '-price': 'Спочатку дорожчі',
    'name': 'За назвою',
}
DEFAULT_ORDERING = '-popularity'

CHOICE_FILTERS = ('tea_type', 'processing', 'fermentation')


def get_values(params, key):
    raw = params.getlist(key) if hasattr(params, 'getlist') else [params.get(key, '')]
    values = []
    for item in raw:
        values += [v.strip() for v in str(item).split(',') if v.strip()]
    return values


def search_teas(queryset, text):
    text = (text or '').strip().lower()
    if not text:
        return queryset
    rows = queryset.prefetch_related(None).values_list('id', 'name', 'origin__country', 'origin__region')
    ids = {row[0] for row in rows if any(text in (value or '').lower() for value in row[1:])}
    return queryset.filter(id__in=ids)


def filter_teas(queryset, params):
    queryset = search_teas(queryset, params.get('search', ''))

    for field in CHOICE_FILTERS:
        values = get_values(params, field)
        if values:
            queryset = queryset.filter(**{f'{field}__in': values})

    origins = [v for v in get_values(params, 'origin') if v.isdigit()]
    if origins:
        queryset = queryset.filter(origin_id__in=origins)

    flavors = get_values(params, 'flavor')
    if flavors:
        queryset = queryset.filter(flavor_notes__name__in=flavors).distinct()

    ordering = params.get('ordering')
    if ordering not in ORDERING:
        ordering = DEFAULT_ORDERING
    return queryset.order_by(ordering, 'name', 'id')
