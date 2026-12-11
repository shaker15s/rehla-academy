from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _

from .forms import CommentForm
from .models import Comment, Course, Enrollment


def course_list(request):
    courses = Course.objects.filter(is_published=True)
    enrolled_ids = []
    if request.user.is_authenticated:
        enrolled_ids = list(Enrollment.objects.filter(user=request.user).values_list('course_id', flat=True))
    return render(request, 'courses/courses.html', {
        'courses': courses,
        'enrolled_ids': enrolled_ids,
    })


def course_detail(request, slug):
    course = get_object_or_404(Course, slug=slug, is_published=True)

    # Admin/staff or enrolled users can watch the video and comment
    has_access = False
    if request.user.is_authenticated:
        if request.user.is_staff or Enrollment.objects.filter(user=request.user, course=course).exists():
            has_access = True

    form = CommentForm()
    if request.method == 'POST':
        if not has_access:
            messages.error(request, _('You must purchase this course to comment.'))
            return redirect('courses:course_detail', slug=course.slug)

        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.course = course
            comment.user = request.user
            parent_id = request.POST.get('parent_id')
            if parent_id:
                comment.parent = get_object_or_404(Comment, id=parent_id, course=course)
            comment.save()
            messages.success(request, _('Comment posted.'))
            return redirect('courses:course_detail', slug=course.slug)

    comments = course.comments.filter(parent__isnull=True)
    return render(request, 'courses/course_detail.html', {
        'course': course,
        'has_access': has_access,
        'comments': comments,
        'comment_form': form,
    })
