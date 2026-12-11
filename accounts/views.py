from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _


def register_view(request):
    if request.user.is_authenticated:
        return redirect('courses:course_list')

    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, _('Account created successfully.'))
            return redirect('courses:course_list')
    else:
        form = UserCreationForm()

    return render(request, 'accounts/register.html', {'form': form})
