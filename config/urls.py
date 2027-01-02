from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from django.views.generic import RedirectView, TemplateView

from apps.core.views import home, fans, video_clipping, health, api_docs, creator_partnerships, creator_partnership_upload_signature, clipper_marketplace, edit_distribution_brief, approve_distribution_brief, revoke_distribution_brief, distribution_post, robots_txt, sitemap_xml, llms_txt, collab_clash_lab
from apps.orders.api import ContentOrderViewSet, SourceAssetViewSet
from apps.deliverables.api import DeliverableViewSet
from apps.processing.api import ClipViewSet, ContentIntelligenceViewSet, LearningSignalViewSet, PipelineRunViewSet, PublicationJobViewSet, RepurposeAssetViewSet, TranscriptViewSet
from apps.accounts.api import SocialHandleViewSet
from apps.accounts.forms import WorkspaceAuthenticationForm
from apps.accounts.views import CommunityLoginView
from apps.music.api import AfroStudioProjectViewSet

admin.site.site_header = "Kraftaa Administration"
admin.site.site_title = "Kraftaa Administration"
admin.site.index_title = "Platform operations"

router = DefaultRouter()
router.register("orders", ContentOrderViewSet, basename="order")
router.register("assets", SourceAssetViewSet, basename="asset")
router.register("deliverables", DeliverableViewSet, basename="deliverable")
router.register("pipeline-runs", PipelineRunViewSet, basename="pipeline-run")
router.register("clips", ClipViewSet, basename="clip")
router.register("transcript", TranscriptViewSet, basename="transcript")
router.register("social-handles", SocialHandleViewSet, basename="social-handle")
router.register("content-intelligence",ContentIntelligenceViewSet,basename="content-intelligence")
router.register("repurpose-assets",RepurposeAssetViewSet,basename="repurpose-asset")
router.register("publication-jobs",PublicationJobViewSet,basename="publication-job")
router.register("learning-signals",LearningSignalViewSet,basename="learning-signal")
router.register("music-projects", AfroStudioProjectViewSet, basename="music-project")

policy_context = {"support_email": settings.KRAFTAA_SUPPORT_EMAIL}

urlpatterns = [
    # AdminSite's final catch-all must not shadow this JSON endpoint.
    path("admin/creator-partnerships/upload-signature/", creator_partnership_upload_signature, name="creator-partnership-upload-signature"),
    path("admin/", admin.site.urls), path("", home, name="home"), path("health/", health, name="health"),
    path("developers/api/", api_docs, name="api-docs"),
    path("fans/", fans, name="fans"),
    path("video-clipping/", video_clipping, name="video-clipping"),
    path("email-signature/", TemplateView.as_view(template_name="core/email_signature.html"), name="email-signature"),
    path("about/the-mind-behind-kraftaa/", TemplateView.as_view(template_name="core/about_kraftaa.html"), name="about-kraftaa"),
    path("privacy/", TemplateView.as_view(template_name="core/privacy.html", extra_context=policy_context), name="privacy-policy"),
    path("terms/", TemplateView.as_view(template_name="core/terms.html", extra_context=policy_context), name="terms-of-service"),
    path("creator-partnerships/", creator_partnerships, name="creator-partnerships"),
    path("clipper-marketplace/", clipper_marketplace, name="clipper-marketplace"),
    path("clipper-marketplace/briefs/<int:pk>/edit/", edit_distribution_brief, name="edit-distribution-brief"),
    path("clipper-marketplace/briefs/<int:pk>/approve/", approve_distribution_brief, name="approve-distribution-brief"),
    path("clipper-marketplace/briefs/<int:pk>/revoke/", revoke_distribution_brief, name="revoke-distribution-brief"),
    path("clipper-marketplace/briefs/<int:pk>/posts/new/", distribution_post, name="distribution-post"),
    path("robots.txt", robots_txt, name="robots-txt"), path("sitemap.xml", sitemap_xml, name="sitemap"),
    path("llms.txt", llms_txt, name="llms-txt"),
    path("credits/", include("apps.credits.urls")),
    path("referrals/", include("apps.referrals.urls")),
    path("creators-brands/", include("apps.hub.urls")),
    path("accounts/login/", CommunityLoginView.as_view(template_name="account/login.html", authentication_form=WorkspaceAuthenticationForm), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/", include("apps.accounts.urls")), path("orders/", include("apps.orders.urls")), path("intelligence/",include("apps.processing.urls")), path("music/", include("apps.music.urls")),
    path("api/v1/", include((router.urls, "api"), namespace="v1")), path("api-auth/", include("rest_framework.urls")),
]

urlpatterns += [
    path(
        'googlee24f61a87be3552f.html',
        TemplateView.as_view(
            template_name='googlee24f61a87be3552f.html'
        ),
    ),
]

urlpatterns += [
    path("fan-room/", collab_clash_lab, name="collab-clash-lab"),
    path(
        "labs/collab-clash/",
        RedirectView.as_view(pattern_name="collab-clash-lab", permanent=True, query_string=True),
        name="collab-clash-legacy",
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
