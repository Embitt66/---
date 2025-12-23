from django.shortcuts import render, get_object_or_404
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import Post, Category
from django.core.paginator import Paginator
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from .forms import PostForm
from .models import Comment
from .forms import CommentForm
from .forms import UserUpdateForm
from .services import published_posts, with_comments_count, paginate


User = get_user_model()


def index(request):
    posts = Post.objects.select_related(
        'category', 'location', 'author'
    )
    posts = published_posts(posts)
    posts = with_comments_count(posts).order_by('-pub_date')

    page_obj = paginate(request, posts)
    return render(request, 'blog/index.html', {'page_obj': page_obj})


def post_detail(request, id):
    post = get_object_or_404(Post.objects.select_related(
        'category', 'location', 'author'), id=id)
    is_author = request.user.is_authenticated and request.user == post.author
    if not is_author:
        if (not post.is_published or not post.category.is_published
           or post.pub_date > timezone.now()):
            from django.http import Http404
            raise Http404("Пост не найден")
    comments = post.comments.all()
    form = CommentForm() if request.user.is_authenticated else None
    return render(request, 'blog/detail.html', {
        'post': post,
        'comments': comments,
        'form': form,
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True
    )
    posts = Post.objects.select_related(
        'category', 'location', 'author'
    ).filter(category=category)

    posts = published_posts(posts)
    posts = with_comments_count(posts).order_by('-pub_date')

    page_obj = paginate(request, posts)
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': page_obj
    })



def profile(request, username):
    profile = get_object_or_404(User, username=username)
    is_owner = request.user.is_authenticated and request.user == profile

    posts = Post.objects.filter(author=profile)

    if not is_owner:
        posts = published_posts(posts)

    posts = with_comments_count(posts).order_by('-pub_date')
    page_obj = paginate(request, posts)

    return render(request, 'blog/profile.html', {
        'profile': profile,
        'page_obj': page_obj,
    })



@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            return redirect('blog:profile', username=request.user.username)
    else:
        form = PostForm()
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if post.author != request.user:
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
def add_comment(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.author = request.user
            comment.post = post
            comment.save()
    return redirect('blog:post_detail', id=post_id)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, id=comment_id, post_id=post_id)
    if comment.author != request.user:
        return redirect('blog:post_detail', id=post_id)
    if request.method == 'POST':
        form = CommentForm(request.POST, instance=comment)
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', id=post_id)
    else:
        form = CommentForm(instance=comment)
    return render(request, 'blog/comment.html', {
        'form': form,
        'comment': comment,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, id=comment_id, post_id=post_id)
    if comment.author != request.user:
        return redirect('blog:post_detail', id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', id=post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment,
        'is_delete': True,
    })


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if post.author != request.user:
        return redirect('blog:post_detail', id=post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    form = PostForm(instance=post)
    return render(request, 'blog/create.html', {
        'form': form,
        'is_delete': True,
    })


@login_required
def edit_profile(request):
    if request.method == 'POST':
        form = UserUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            return redirect('blog:profile', username=request.user.username)
    else:
        form = UserUpdateForm(instance=request.user)
    return render(request, 'blog/user.html', {'form': form})
