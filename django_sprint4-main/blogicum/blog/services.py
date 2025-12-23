from django.core.paginator import Paginator
from django.db.models import Count
from django.utils import timezone


def published_posts(queryset):
    """
    Фильтрация опубликованных постов с учётом даты и категории.
    """
    return queryset.filter(
        is_published=True,
        category__is_published=True,
        pub_date__lte=timezone.now()
    )


def with_comments_count(queryset):
    """
    Добавляет количество комментариев к каждому посту.
    """
    return queryset.annotate(comment_count=Count('comments'))


def paginate(request, queryset, per_page=10):
    """
    Универсальная пагинация.
    """
    paginator = Paginator(queryset, per_page)
    page_number = request.GET.get('page')
    return paginator.get_page(page_number)
