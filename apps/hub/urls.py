from django.urls import path

from . import views

app_name = "hub"
urlpatterns = [
    path("", views.home, name="home"),
    path("creators/", views.creators, name="creators"),
    path("creators/profile/", views.creator_profile, name="creator-profile"),
    path("brands/", views.brands, name="brands"),
    path("brands/received/", views.brief_received, name="brief-received"),
    path("partners/", views.partners, name="partners"),
    path("support/", views.support, name="support"),
]
