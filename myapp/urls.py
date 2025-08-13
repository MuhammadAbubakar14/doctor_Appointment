# myapp/urls.py
from django.urls import path
from django.contrib.auth.views import LoginView
from myapp.views import (
    dashboard, book_appointment, cancel_appointment,
    register, doctor_list, profile, custom_logout
)

urlpatterns = [
    path('', dashboard, name='dashboard'),
    path('doctors/', doctor_list, name='doctor_list'),
    path('book/', book_appointment, name='book_appointment'),
    path('cancel/<int:appointment_id>/', cancel_appointment, name='cancel_appointment'),
    path('profile/', profile, name='profile'),
    path('register/', register, name='register'),
    path('login/', LoginView.as_view(template_name='login.html'), name='login'),
    path('logout/', custom_logout, name='logout'),
]