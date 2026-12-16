from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _

from .forms import CommentForm
from .models import Comment, Course, Enrollment


def user_has_access(user, course):
    # Staff can see every course, students only see courses they bought
    if not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return Enrollment.objects.filter(user=user, course=course).exists()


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
    has_access = user_has_access(request.user, course)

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

    comments = course.comments.filter(parent__isnull=True).select_related('user').prefetch_related('replies__user')
    return render(request, 'courses/course_detail.html', {
        'course': course,
        'has_access': has_access,
        'comments': comments,
        'comment_form': form,
    })


def course_video(request, slug):
    # The video file is sent from here, so only buyers can watch it
    # even if someone copies the link.
    course = get_object_or_404(Course, slug=slug, is_published=True)
    if not user_has_access(request.user, course):
        raise PermissionDenied
    if not course.video:
        raise Http404
    return FileResponse(course.video.open('rb'), content_type='video/mp4')
