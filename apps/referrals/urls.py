from django.urls import path

from . import views

app_name = "referrals"
urlpatterns = [
    path("", views.home, name="home"),
    path("join/", views.join, name="join"),
    path("withdraw/", views.withdraw, name="withdraw"),
    path("withdraw/<uuid:pk>/cancel/", views.cancel_withdrawal, name="cancel-withdrawal"),
    path("invite/<str:code>/", views.invitation, name="invite"),
    path("fan-scout/<str:code>/", views.fan_scout_invitation, name="fan-scout-invitation"),
]
