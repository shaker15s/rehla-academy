from django.urls import path

from . import views

app_name = 'courses'

urlpatterns = [
    path('', views.course_list, name='course_list'),
    path('<str:slug>/', views.course_detail, name='course_detail'),
    path('<str:slug>/video/', views.course_video, name='course_video'),
]
