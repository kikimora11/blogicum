from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now

from core.constants import POSTS_BY_PAGE
from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post, User


def posts(owner=None):
    visible = Q(is_published=True, pub_date__lte=now(),
                category__is_published=True)
    if owner and owner.is_authenticated:
        visible |= Q(author=owner)
    return Post.objects.filter(visible).select_related(
        'author', 'category', 'location'
    ).order_by('-pub_date', '-pk')


def page(request, queryset):
    items = queryset.annotate(comment_count=Count('comments'))
    return Paginator(items, POSTS_BY_PAGE).get_page(request.GET.get('page'))


def index(request):
    context = {'page_obj': page(request, posts())}
    return render(request, 'blog/index.html', context)


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': page(request, posts().filter(category=category)),
    })


def profile(request, username):
    author = get_object_or_404(User, username=username)
    return render(request, 'blog/profile.html', {
        'profile': author,
        'page_obj': page(request, posts(request.user).filter(author=author)),
    })


@login_required
def edit_profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if form.is_valid():
        return redirect('blog:profile', form.save().username)
    return render(request, 'blog/user.html', {'form': form})


def show_post(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post, 'form': form,
        'comments': post.comments.select_related('author'),
    })


def post_detail(request, post_id):
    post = get_object_or_404(posts(request.user), pk=post_id)
    return show_post(request, post, CommentForm())


@login_required
def write_post(request, post_id=None, delete=False):
    post = None
    if post_id is not None:
        post = get_object_or_404(Post, pk=post_id)
        if post.author_id != request.user.pk:
            return redirect('blog:post_detail', post_id)
    if delete and request.method == 'POST':
        post.delete()
        return redirect('blog:profile', request.user.username)
    form = PostForm(request.POST or None, request.FILES or None, instance=post)
    if form.is_valid():
        form.instance.author = request.user
        form.save()
        if post_id is None:
            return redirect('blog:profile', request.user.username)
        return redirect('blog:post_detail', post_id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(posts(request.user), pk=post_id)
    form = CommentForm(request.POST or None)
    if form.is_valid():
        form.instance.author = request.user
        form.instance.post = post
        form.save()
        return redirect('blog:post_detail', post_id)
    return show_post(request, post, form)


@login_required
def change_comment(request, post_id, comment_id, delete=False):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id)
    if comment.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id)
    if delete and request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id)
    if delete:
        return render(request, 'blog/comment.html', {'comment': comment})
    form = CommentForm(request.POST or None, instance=comment)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment, 'form': form,
    })
