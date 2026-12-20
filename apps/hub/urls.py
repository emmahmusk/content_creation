from django.urls import path

from . import views

app_name = "hub"
urlpatterns = [
    path("collaboration-ideas/search/", views.collaboration_search, name="collaboration-search"),
    path("collaboration-ideas/", views.collaboration_idea, name="collaboration-idea"),
    path("collaboration-ideas/received/", views.collaboration_idea_received, name="collaboration-idea-received"),
    path("", views.home, name="home"),
    path("creators/", views.creators, name="creators"),
    path("creators/profile/", views.creator_profile, name="creator-profile"),
    path("brands/", views.brands, name="brands"),
    path("brands/artists/", views.artist_opportunities, name="artist-opportunities"),
    path("brands/interests/", views.brand_talent_interests, name="brand-talent-interests"),
    path("brands/interests/<int:interest_id>/withdraw/", views.withdraw_brand_talent_interest, name="withdraw-brand-talent-interest"),
    path("agreement/", views.partnership_agreement, name="partnership-agreement"),
    path("agreement/download/", views.download_partnership_agreement, name="partnership-agreement-download"),
    path("admin/artist-image-upload-signature/", views.artist_image_upload_signature, name="artist-image-upload-signature"),
    path("brands/received/", views.brief_received, name="brief-received"),
    path("partners/", views.partners, name="partners"),
    path("support/", views.support, name="support"),
]
