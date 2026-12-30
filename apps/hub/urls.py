from django.urls import path

from . import views

app_name = "hub"
urlpatterns = [
    path("internal/stats/", views.usage_stats, name="usage-stats"),
    path("brands/regulatory-guide/", views.regulatory_guide, name="regulatory-guide"),
    path("brands/regulatory-guide/map/", views.regulatory_guide_map, name="regulatory-guide-map"),
    path("brands/regulatory-guide/insight/", views.regulatory_guide_insight, name="regulatory-guide-insight"),
    path("brands/regulatory-guide/ask/", views.regulatory_guide_ask, name="regulatory-guide-ask"),
    path("brands/brief-talent-search/", views.brief_talent_search, name="brief-talent-search"),
    path("collaboration-ideas/search/", views.collaboration_search, name="collaboration-search"),
    path("collaboration-ideas/existing/", views.existing_collaboration_idea, name="existing-collaboration-idea"),
    path("collaboration-ideas/podcasts/", views.podcast_search, name="podcast-search"),
    path("collaboration-ideas/twitch/", views.twitch_search, name="twitch-search"),
    path("collaboration-ideas/youtube/", views.youtube_search, name="youtube-search"),
    path("collaboration-ideas/debate-places/", views.debate_place_search, name="debate-place-search"),
    path("collaboration-ideas/", views.collaboration_idea, name="collaboration-idea"),
    path("collaboration-ideas/mine/", views.my_collaboration_ideas, name="my-collaboration-ideas"),
    path("collaboration-ideas/community/", views.public_collaboration_ideas, name="public-collaboration-ideas"),
    path("collaboration-ideas/community/vote/", views.public_collaboration_vote, name="public-collaboration-vote"),
    path("collaboration-ideas/received/", views.collaboration_idea_received, name="collaboration-idea-received"),
    path("collaboration-ideas/share-card/<uuid:idea_key>/<str:side>/", views.collaboration_share_portrait, name="collaboration-share-portrait"),
    path("collaboration-ideas/share/<uuid:idea_key>/", views.collaboration_share_visit, name="collaboration-share-visit"),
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
