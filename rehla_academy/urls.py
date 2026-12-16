"""
URL configuration for rehla_academy project.
"""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from django.views.static import serve

urlpatterns = [
    path('admin/', admin.site.urls),
    path('i18n/', include('django.conf.urls.i18n')),
    path('', RedirectView.as_view(pattern_name='courses:course_list', permanent=False), name='home'),
    path('accounts/', include('accounts.urls')),
    path('courses/', include('courses.urls')),
    path('payments/', include('payments.urls')),
    path('blog/', include('blog.urls')),

    # Only images are public. Course videos go through courses:course_video
    re_path(
        r'^media/(?P<path>(courses/thumbnails|blog/images)/.+)$',
        serve,
        {'document_root': settings.MEDIA_ROOT},
    ),
]
