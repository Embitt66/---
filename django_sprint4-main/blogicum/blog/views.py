"""
View-функции для приложения блога.

Содержит функции для отображения страниц и обработки действий:
- Отображение постов, категорий, профилей
- Создание, редактирование, удаление постов и комментариев
- Вспомогательные функции для DRY принципа
"""

from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.decorators import login_required
from .forms import PostForm, CommentForm, UserUpdateForm
from .models import Category, Post, Comment


"""
ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
"""
def get_posts_with_comments():
    """
    Получает все посты с аннотированным количеством комментариев.
    
    Использует select_related для оптимизации запросов к связанным моделям
    и annotate для подсчета комментариев за один запрос.
    
    Returns:
        QuerySet: Посты с дополнительным полем comment_count
    """
    return Post.objects.select_related(
        'category', 'location', 'author'
    ).annotate(
        comment_count=Count('comments')
    ).order_by('-pub_date')


def get_filtered_posts(posts, is_published=True):
    """
    Фильтрует посты по статусу публикации.
    
    Args:
        posts (QuerySet): Набор постов для фильтрации
        is_published (bool): Статус публикации для фильтрации
   
    Returns:
        QuerySet: Отфильтрованные посты
    """
    return posts.filter(is_published=is_published)


def paginate_posts(request, posts, posts_per_page=10):
    """
    Выполняет пагинацию набора постов.

    Args:
        request (HttpRequest): Объект запроса для получения номера страницы
        posts (QuerySet): Набор постов для пагинации
        posts_per_page (int): Количество постов на странице
  
    Returns:
        Page: Объект страницы с постами
    """
    paginator = Paginator(posts, posts_per_page)
    page_number = request.GET.get('page')
    return paginator.get_page(page_number)


# ОСНОВНЫЕ VIEW-ФУНКЦИИ ДЛЯ ОТОБРАЖЕНИЯ


def index(request):
    """
    Отображает главную страницу со списком опубликованных постов.

    Использует пагинацию для отображения постов порциями по 10 штук.

    Args:
        request (HttpRequest): Объект запроса

    Returns:
        HttpResponse: Страница с пагинированным списком постов
    """
    posts = get_posts_with_comments()
    posts = get_filtered_posts(posts, is_published=True)
    page_obj = paginate_posts(request, posts)

    context = {
        'page_obj': page_obj,
        'title': 'Главная страница',
    }
    return render(request, 'blog/index.html', context)


def post_detail(request, id):
    """
    Отображает детальную страницу поста со всеми комментариями.

    Args:
        request (HttpRequest): Объект запроса
        id (int): ID поста для отображения

    Returns:
        HttpResponse: Страница поста с комментариями и формой для нового 
        комментария
    """
    post = get_object_or_404(
        get_posts_with_comments().filter(is_published=True),
        id=id
    )
    comments = post.comments.select_related('author').all()
    form = CommentForm()
    
    context = {
        'post': post,
        'comments': comments,
        'form': form,
    }
    return render(request, 'blog/detail.html', context)


def category_posts(request, category_slug):
    """
    Отображает посты определенной категории.
    
    Args:
        request (HttpRequest): Объект запроса
        category_slug (str): Slug категории для фильтрации постов
        
    Returns:
        HttpResponse: Страница с постами выбранной категории
    """
    category = get_object_or_404(
        Category.objects.filter(is_published=True),
        slug=category_slug
    )
    posts = get_posts_with_comments().filter(
        category=category,
        is_published=True
    )
    page_obj = paginate_posts(request, posts)
    
    context = {
        'category': category,
        'page_obj': page_obj,
        'title': f'Публикации в категории "{category.title}"',
    }
    return render(request, 'blog/category.html', context)


@login_required
def profile(request, username):
    """
    Отображает профиль пользователя с его постами.
    
    Для владельца профиля показываются все посты (опубликованные и нет).
    Для других пользователей - только опубликованные посты.
    
    Args:
        request (HttpRequest): Объект запроса
        username (str): Имя пользователя для отображения профиля
        
    Returns:
        HttpResponse: Страница профиля пользователя
    """
    posts = get_posts_with_comments().filter(author__username=username)
    
    # Разделение опубликованных и неопубликованныъ постов для владельца профиля
    if request.user.username == username:
        published_posts = get_filtered_posts(posts, is_published=True)
        unpublished_posts = get_filtered_posts(posts, is_published=False)
    else:
        published_posts = get_filtered_posts(posts, is_published=True)
        unpublished_posts = None
    
    # Пагинация для опубликованных постов
    page_obj = paginate_posts(request, published_posts)
    
    context = {
        'profile_user': request.user if request.user.username == username else None,
        'page_obj': page_obj,
        'unpublished_posts': unpublished_posts,
    }
    return render(request, 'blog/profile.html', context)


# VIEW-ФУНКЦИИ ДЛЯ РЕДАКТИРОВАНИЯ ПРОФИЛЯ


@login_required
def edit_profile(request):
    """
    Обрабатывает редактирование профиля пользователя.
    
    Позволяет пользователю изменить свои личные данные.
    
    Args:
        request (HttpRequest): Объект запроса
        
    Returns:
        HttpResponse: Форма редактирования профиля или редирект на профиль
    """
    if request.method == 'POST':
        form = UserUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            return redirect('blog:profile', username=request.user.username)
    else:
        form = UserUpdateForm(instance=request.user)
    return render(request, 'blog/user.html', {'form': form})


# VIEW-ФУНКЦИИ ДЛЯ УПРАВЛЕНИЯ ПОСТАМИ


@login_required
def create_post(request):
    """
    Обрабатывает создание нового поста.
    
    Только для аутентифицированных пользователей.
    
    Args:
        request (HttpRequest): Объект запроса
        
    Returns:
        HttpResponse: Форма создания поста или редирект на новый пост
    """
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            return redirect('blog:post_detail', id=post.id)
    else:
        form = PostForm()
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    """
    Обрабатывает редактирование существующего поста.
    
    Только автор поста может редактировать свой пост.
    
    Args:
        request (HttpRequest): Объект запроса
        post_id (int): ID поста для редактирования
        
    Returns:
        HttpResponse: Форма редактирования поста или редирект на пост
    """
    post = get_object_or_404(Post, id=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', id=post_id)
    
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', id=post_id)
    else:
        form = PostForm(instance=post)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    """
    Обрабатывает удаление поста.
    
    Только автор поста может удалить свой пост.
    Требует подтверждения через POST-запрос.
    
    Args:
        request (HttpRequest): Объект запроса
        post_id (int): ID поста для удаления
        
    Returns:
        HttpResponse: Страница подтверждения или редирект на главную
    """
    post = get_object_or_404(Post, id=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', id=post_id)
    
    if request.method == 'POST':
        post.delete()
        return redirect('blog:index')
    
    return render(request, 'blog/create.html', {'post': post})


# VIEW-ФУНКЦИИ ДЛЯ УПРАВЛЕНИЯ КОММЕНТАРИЯМИ


@login_required
def add_comment(request, post_id):
    """
    Обрабатывает добавление комментария к посту.
    
    Только для аутентифицированных пользователей.
    
    Args:
        request (HttpRequest): Объект запроса
        post_id (int): ID поста для добавления комментария
        
    Returns:
        HttpResponse: Редирект на страницу поста
    """
    post = get_object_or_404(Post, id=post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
    return redirect('blog:post_detail', id=post_id)


@login_required
def edit_comment(request, post_id, comment_id):
    """
    Обрабатывает редактирование комментария.
    
    Только автор комментария может редактировать свой комментарий.
    
    Args:
        request (HttpRequest): Объект запроса
        post_id (int): ID поста
        comment_id (int): ID комментария для редактирования
        
    Returns:
        HttpResponse: Форма редактирования комментария или редирект на пост
    """
    comment = get_object_or_404(Comment, id=comment_id)
    if request.user != comment.author:
        return redirect('blog:post_detail', id=post_id)
    
    if request.method == 'POST':
        form = CommentForm(request.POST, instance=comment)
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', id=post_id)
    else:
        form = CommentForm(instance=comment)
    
    context = {
        'form': form,
        'comment': comment,
        'post_id': post_id,
    }
    return render(request, 'blog/comment.html', context)


@login_required
def delete_comment(request, post_id, comment_id):
    """
    Обрабатывает удаление комментария.
    
    Только автор комментария может удалить свой комментарий.
    Требует подтверждения через POST-запрос.
    
    Args:
        request (HttpRequest): Объект запроса
        post_id (int): ID поста
        comment_id (int): ID комментария для удаления
        
    Returns:
        HttpResponse: Страница подтверждения или редирект на пост
    """
    comment = get_object_or_404(Comment, id=comment_id)
    if request.user != comment.author:
        return redirect('blog:post_detail', id=post_id)
    
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', id=post_id)
    
    context = {
        'comment': comment,
        'post_id': post_id,
    }
    return render(request, 'blog/comment.html', context)

