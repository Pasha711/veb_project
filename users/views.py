from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import LoginForm, ProfileForm, SignUpForm


def _next_url(request, default='users:profile'):
    nxt = request.POST.get('next') or request.GET.get('next')
    if nxt and url_has_allowed_host_and_scheme(nxt, {request.get_host()}, request.is_secure()):
        return nxt
    return default


def signup(request):
    if request.user.is_authenticated:
        return redirect('users:profile')
    form = SignUpForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        messages.success(request, f'Реєстрацію завершено. Ваш бонусний рахунок: {user.bonus_account.number}')
        return redirect('users:profile')
    return render(request, 'users/signup.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('users:profile')
    form = LoginForm(request, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.user)
        return redirect(_next_url(request))
    return render(request, 'users/login.html', {'form': form, 'next': request.GET.get('next', '')})


@require_POST
def logout_view(request):
    logout(request)
    return redirect('users:login')


@login_required
def profile(request):
    user = request.user
    # orders з'являться, коли в orders буде модель Order з FK на користувача (related_name='orders')
    orders = user.orders.order_by('-created_at') if hasattr(user, 'orders') else []
    return render(request, 'users/profile.html', {
        'bonus': user.bonus_account,
        'orders': orders,
    })


@login_required
def profile_edit(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Дані збережено.')
        return redirect('users:profile')
    return render(request, 'users/profile_edit.html', {'form': form})
