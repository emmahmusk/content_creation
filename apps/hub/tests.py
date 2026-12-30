import uuid
from unittest.mock import patch

from django.contrib.auth.models import Permission, User
from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.orders.models import ContentOrder
from apps.accounts.models import SocialHandle
from .models import BrandBrief, BrandTalentInterest, CreatorProfile, HubSettings, Industry
from .services import community_settings, matching_creators


@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=["testserver"],
    STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
              "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class HubTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("creator", email="creator@example.com")
        cls.other = User.objects.create_user("another", email="another@example.com")
        cls.finance = User.objects.create_superuser("hub-admin", "hub-admin@example.com", "safe-test-pass-874")

    def creator_payload(self, **extra):
        return {"display_name": "Motor Stories", "portfolio_url": "https://example.com/motor",
            "interests": [Industry.AUTOMOBILE, Industry.TECHNOLOGY], "audience": "Nigerian motorists and car buyers",
            "about": "Car ownership stories and practical product demonstrations.", "accepting_briefs": "on", "consent": "on", **extra}

    def brief_payload(self, **extra):
        return {"request_key": str(uuid.uuid4()), "brand_name": "Example Motors", "contact_name": "Brand Team",
            "email": "brand@example.com", "interests": [Industry.AUTOMOBILE], "objective": "Show how our new vehicle suits daily commuting.",
            "audience": ["local"], "budget_currency": "NGN", "budget_amount": "500,000", "talent": BrandBrief.Talent.OPEN,
            "requested_talent": "", "consent": "on", **extra}

    def profile(self, user, interests, status=CreatorProfile.Status.APPROVED, **extra):
        from django.utils import timezone
        return CreatorProfile.objects.create(user=user, display_name=user.username, portfolio_url="https://example.com/creator",
            interests=interests, audience="Nigerian creators", about="Relevant content", consented_at=timezone.now(), status=status, **extra)

    def brief(self, interests=None):
        payload = self.brief_payload(interests=interests or [Industry.AUTOMOBILE])
        payload.pop("consent")
        payload["audience"] = "Local communities"
        payload["budget"] = payload.pop("budget_currency") + " " + payload.pop("budget_amount")
        from django.utils import timezone
        return BrandBrief.objects.create(**payload, consented_at=timezone.now())

    def verify_social(self, user):
        return SocialHandle.objects.create(user=user, platform=SocialHandle.Platform.INSTAGRAM,
            handle=f"https://instagram.com/{user.username}", hub_verified=True)

    def test_primary_project_button_uses_only_the_current_users_projects(self):
        ContentOrder.objects.create(customer=self.other, title="Another account’s project", content_brief="Private")
        self.client.force_login(self.owner)
        response = self.client.get(reverse("home"))
        self.assertContains(response, f'data-project-cta href="{reverse("orders:create")}"><span>New project</span>')
        self.assertNotContains(response, 'data-project-cta href="/credits/')
        ContentOrder.objects.create(customer=self.owner, title="My first project", content_brief="Own project")
        response = self.client.get(reverse("home"))
        self.assertContains(response, f'data-project-cta href="{reverse("orders:dashboard")}"><span>My projects</span>')
        self.assertNotContains(response, 'data-project-cta href="/orders/new/')

    @override_settings(KRAFTAA_SUPPORT_VISIBLE=True)
    def test_public_nav_groups_creator_and_brand_products_and_keeps_all_routes(self):
        response = self.client.get(reverse("home"))
        for route in ("fans", "hub:creators", "video-clipping", "collab-clash-lab"):
            self.assertContains(response, f'href="{reverse(route)}"')
        self.assertContains(response, 'data-nav-dropdown')
        self.assertContains(response, reverse("hub:home"))
        self.assertContains(response, reverse("hub:brands"))
        self.assertContains(response, f'href="{reverse("hub:artist-opportunities")}#talent-search"')
        self.assertContains(response, ">Show interest</a>")
        self.assertContains(response, reverse("hub:support"))
        self.assertContains(response, reverse("creator-partnerships"))
        self.assertContains(response, reverse("referrals:home"))
        self.assertContains(response, "Enter the Fan Room")
        self.assertContains(response, 'class="site-header"', count=1)
        self.assertContains(response, 'class="theme-control"', count=1)
        self.assertContains(response, 'class="mode-options"', count=1)
        self.assertContains(response, 'class="nav-clash-pill"', count=6)
        self.assertContains(response, 'class="nav-clash-disc"', count=6)
        self.assertNotContains(response, "Try for free</span>")

    def test_brand_can_find_an_organization_and_continue_to_interest_form(self):
        self.client.force_login(self.owner)
        brand = {"id": "Q102", "name": "Example Co", "description": "clothing company",
                 "wikidata_url": "https://www.wikidata.org/wiki/Q102", "image": None}
        with patch("apps.hub.views.search_people", return_value=[brand]) as search:
            response = self.client.get(reverse("hub:artist-opportunities"), {"q": "Example Co", "category": "brands"})
        search.assert_called_once_with("Example Co", "brands")
        self.assertContains(response, "Brands and organizations")
        self.assertContains(response, "Example Co")
        self.assertContains(response, 'name=Example%20Co')
        self.assertContains(response, '#interest-form')
        interest_url = reverse("hub:brand-talent-interests")
        response = self.client.get(interest_url, {"key": "wikidata:Q102", "name": "Example Co",
                                                  "category": "clothing company",
                                                  "source": "https://www.wikidata.org/wiki/Q102"})
        self.assertContains(response, "Selected person or brand")
        response = self.client.post(interest_url, {"brand_name": "Buyer Brand", "contact_email": "buyer@example.com",
                                                   "talent_key": "wikidata:Q102", "talent_name": "Example Co",
                                                   "talent_category": "clothing company",
                                                   "source_url": "https://www.wikidata.org/wiki/Q102", "consent": "on"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(BrandTalentInterest.objects.get(submitted_by=self.owner).talent_name, "Example Co")

    def test_account_menu_retains_wallet_purchases_socials_and_post_logout(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("hub:home"))
        self.assertContains(response, 'aria-label="Account options"')
        self.assertContains(response, reverse("credits:pricing"))
        self.assertContains(response, reverse("credits:wallet"))
        self.assertContains(response, 'data-credit-visibility')
        self.assertContains(response, f'method="post" action="{reverse("logout")}"')

    def test_existing_partnership_page_has_project_aware_primary_cta(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("creator-partnerships"))
        self.assertContains(response, f'href="{reverse("orders:create")}">New project</a>')
        ContentOrder.objects.create(customer=self.owner, title="Project", content_brief="A recording")
        response = self.client.get(reverse("creator-partnerships"))
        self.assertContains(response, f'href="{reverse("orders:dashboard")}">My projects</a>')

    def test_community_snapshot_uses_supplied_figures_without_creating_analytics_records(self):
        response = self.client.get(reverse("hub:home"))
        self.assertContains(response, "150")
        self.assertContains(response, "70")
        self.assertContains(response, "10,000")
        self.assertContains(response, "growth targets")
        self.assertContains(response, "Automobile")
        self.assertContains(response, "FMCG")
        self.assertContains(response, "Both sides agree the brief")
        self.assertEqual(HubSettings.objects.count(), 0)
        self.assertEqual(community_settings().brands_onboarded, 70)
        self.assertEqual(community_settings().creators_onboarded, 150)
        self.assertEqual(community_settings().snapshot_date.isoformat(), "2026-12-06")

    def test_supporter_page_uses_the_crowdr_campaign_and_explains_credit_rewards(self):
        response = self.client.get(reverse("hub:support"))
        campaign_url = "https://www.oncrowdr.com/explore/c/help-kraftaa-setup-the-best-technology-for-creators"
        self.assertContains(response, f'href="{campaign_url}"')
        self.assertContains(response, "Support Kraftaa on")
        self.assertContains(response, 'alt="Crowdr"')
        self.assertContains(response, "over 200 users")
        self.assertContains(response, "Crowdr handles your donation")
        self.assertContains(response, "Verified donors qualify for almost unlimited Kraftaa credits")
        self.assertContains(response, "Room for more voices")
        self.assertNotContains(response, "raised so far")
        self.assertNotContains(response, "tax-deductible")

    def test_admin_community_and_checkout_updates_are_used_and_unsafe_urls_rejected(self):
        HubSettings.objects.create(brands_onboarded=175, donation_url="https://www.oncrowdr.com/custom-support-link")
        response = self.client.get(reverse("hub:support"))
        self.assertContains(response, "175")
        self.assertContains(response, "https://www.oncrowdr.com/custom-support-link")
        for url in ("javascript:alert(1)", "http://example.com", "https://name:password@example.com"):
            settings = HubSettings(donation_url=url)
            with self.subTest(url=url), self.assertRaises(ValidationError):
                settings.full_clean()

    def test_creator_profile_requires_login_and_consent_and_saves_current_user_only(self):
        self.assertEqual(self.client.get(reverse("hub:creator-profile")).status_code, 302)
        self.client.force_login(self.owner)
        response = self.client.post(reverse("hub:creator-profile"), self.creator_payload(consent=""))
        self.assertEqual(response.status_code, 400)
        self.assertFalse(CreatorProfile.objects.exists())
        response = self.client.post(reverse("hub:creator-profile"), self.creator_payload())
        self.assertRedirects(response, reverse("hub:creators"))
        profile = CreatorProfile.objects.get()
        self.assertEqual(profile.user, self.owner)
        self.assertEqual(profile.status, CreatorProfile.Status.PENDING)
        self.assertEqual(profile.interests, [Industry.AUTOMOBILE, Industry.TECHNOLOGY])
        self.assertIsNotNone(profile.consented_at)

    def test_creator_changes_reenter_review_and_cannot_edit_other_profiles(self):
        profile = self.profile(self.owner, [Industry.AUTOMOBILE])
        other = self.profile(self.other, [Industry.FMCG])
        self.client.force_login(self.owner)
        self.client.post(reverse("hub:creator-profile"), self.creator_payload(display_name="Updated", user=self.other.pk, status="approved"))
        profile.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(profile.status, CreatorProfile.Status.PENDING)
        self.assertEqual(profile.display_name, "Updated")
        self.assertEqual(other.display_name, self.other.username)

    def test_invalid_interest_values_or_portfolio_schemes_are_rejected(self):
        self.client.force_login(self.owner)
        for extra in ({"interests": ["invented-industry"]}, {"interests": []}, {"portfolio_url": "javascript:alert(1)"}):
            response = self.client.post(reverse("hub:creator-profile"), self.creator_payload(**extra))
            self.assertEqual(response.status_code, 400)
            if "interests" in extra:
                self.assertContains(response, '<details class="creator-profile-interests" open>', status_code=400)
        self.assertFalse(CreatorProfile.objects.exists())

    def test_creator_can_save_three_social_portfolios_without_standalone_link(self):
        self.client.force_login(self.owner)
        payload = self.creator_payload(portfolio_url="", audience="") | {
            "social-TOTAL_FORMS": "3", "social-INITIAL_FORMS": "0",
            "social-MIN_NUM_FORMS": "0", "social-MAX_NUM_FORMS": "7",
            "social-0-platform": "instagram", "social-0-handle": "@motorstories",
            "social-1-platform": "youtube", "social-1-handle": "https://youtube.com/@motorstories",
            "social-2-platform": "tiktok", "social-2-handle": "@motorstories",
        }
        response = self.client.post(reverse("hub:creator-profile"), payload)
        self.assertRedirects(response, reverse("hub:creators"))
        self.assertEqual(CreatorProfile.objects.get(user=self.owner).portfolio_url, "")
        self.assertEqual(CreatorProfile.objects.get(user=self.owner).audience, "")
        self.assertEqual(self.owner.social_handles.count(), 3)
        self.assertEqual(set(self.owner.social_handles.values_list("platform", flat=True)), {"instagram", "youtube", "tiktok"})

    def test_creator_social_profiles_validate_together_and_editing_resets_verification(self):
        social = SocialHandle.objects.create(user=self.owner, platform="instagram", handle="@old", hub_verified=True)
        self.client.force_login(self.owner)
        payload = self.creator_payload(portfolio_url="") | {
            "social-TOTAL_FORMS": "2", "social-INITIAL_FORMS": "1",
            "social-MIN_NUM_FORMS": "0", "social-MAX_NUM_FORMS": "7",
            "social-0-id": str(social.pk), "social-0-platform": "instagram", "social-0-handle": "@new",
            "social-1-platform": "instagram", "social-1-handle": "@duplicate",
        }
        response = self.client.post(reverse("hub:creator-profile"), payload)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(CreatorProfile.objects.exists())
        social.refresh_from_db()
        self.assertEqual(social.handle, "@old")
        payload["social-1-platform"] = "youtube"
        response = self.client.post(reverse("hub:creator-profile"), payload)
        self.assertRedirects(response, reverse("hub:creators"))
        social.refresh_from_db()
        self.assertEqual(social.handle, "@new")
        self.assertFalse(social.hub_verified)
        self.assertEqual(self.owner.social_handles.count(), 2)

    def test_creator_needs_a_work_link_or_active_social_profile(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("hub:creator-profile"), self.creator_payload(portfolio_url=""))
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Add a portfolio link or at least one public social profile.", status_code=400)
        self.assertFalse(CreatorProfile.objects.exists())

    def test_creator_cannot_remove_last_work_link_or_edit_another_users_social(self):
        own = SocialHandle.objects.create(user=self.owner, platform="instagram", handle="@own")
        other = SocialHandle.objects.create(user=self.other, platform="youtube", handle="@other")
        self.client.force_login(self.owner)
        payload = self.creator_payload(portfolio_url="") | {
            "social-TOTAL_FORMS": "1", "social-INITIAL_FORMS": "1",
            "social-MIN_NUM_FORMS": "0", "social-MAX_NUM_FORMS": "7",
            "social-0-id": str(own.pk), "social-0-platform": "instagram", "social-0-handle": "@own",
            "social-0-DELETE": "on",
        }
        response = self.client.post(reverse("hub:creator-profile"), payload)
        self.assertEqual(response.status_code, 400)
        self.assertTrue(SocialHandle.objects.filter(pk=own.pk).exists())
        payload["social-0-id"] = str(other.pk)
        payload.pop("social-0-DELETE")
        payload["social-0-handle"] = "@tampered"
        response = self.client.post(reverse("hub:creator-profile"), payload)
        self.assertEqual(response.status_code, 400)
        other.refresh_from_db()
        self.assertEqual(other.handle, "@other")

    def test_only_public_pairings_can_start_a_brand_brief(self):
        from django.utils import timezone
        from .models import CollaborationIdea

        idea = CollaborationIdea.objects.create(
            kind="artists", first_name="Accra Band", second_name="Nairobi Voices",
            idea="Unpublished text", consented_at=timezone.now(), share_publicly=False,
        )
        url = reverse("hub:brands")
        for key in (idea.pairing_key, "invalid"):
            self.assertNotContains(self.client.get(url, {"idea": key}), "Accra Band")
        idea.share_publicly = idea.public_preview = True
        idea.save()
        response = self.client.get(url, {"idea": idea.pairing_key})
        self.assertContains(response, "Accra Band")
        self.assertNotContains(response, idea.idea)
        response = self.client.post(url, self.brief_payload(budget_currency="KES"))
        self.assertRedirects(response, reverse("hub:brief-received"))
        self.assertEqual(BrandBrief.objects.get().budget, "KES 500,000")

    def test_creator_can_see_link_visits_and_pairing_votes_only_for_public_ideas(self):
        from django.utils import timezone
        from .models import CollaborationIdea, CollaborationIdeaVote

        self.client.force_login(self.owner)
        ideas = [
            CollaborationIdea.objects.create(
                kind="artists", first_name=name, second_name="Accra Band", idea="Session",
                submitted_by=self.owner, consented_at=timezone.now(), share_publicly=public,
                public_approved=public,
            ) for name, public in [("Nairobi Voices", True), ("Private Voices", False)]
        ]
        public, private = ideas
        public_link, private_link = [
            reverse("hub:collaboration-share-visit", args=[idea.request_key]) for idea in ideas
        ]
        visitor = Client()
        self.assertEqual(visitor.get(private_link).status_code, 404)
        for _ in range(2):
            response = visitor.get(public_link, follow=True)
            self.assertContains(response, f'?idea={public.pairing_key}#brand-brief')
            self.assertNotContains(response, private.first_name)
        CollaborationIdeaVote.objects.create(user=self.owner, pairing_key=public.pairing_key, choice=1)
        response = self.client.get(reverse("hub:my-collaboration-ideas"))
        self.assertContains(response, public_link)
        self.assertNotContains(response, private_link)
        self.assertContains(response, "1 up · 0 down")
        self.assertContains(response, "1 visit via your link")

    def test_brand_brief_can_be_submitted_publicly_and_replayed_without_duplicates(self):
        payload = self.brief_payload()
        response = self.client.post(reverse("hub:brands"), payload)
        self.assertRedirects(response, reverse("hub:brief-received"))
        brief = BrandBrief.objects.get()
        self.assertEqual(brief.brand_name, payload["brand_name"])
        self.assertEqual(brief.budget, "NGN 500,000")
        self.assertEqual(brief.interests, [Industry.AUTOMOBILE])
        self.assertIsNone(brief.submitted_by)
        self.assertEqual(brief.status, BrandBrief.Status.NEW)
        self.assertEqual(self.client.post(reverse("hub:brands"), payload).status_code, 302)
        self.assertEqual(BrandBrief.objects.count(), 1)

    def test_authenticated_brand_submission_records_owner_and_requires_explicit_contact_consent(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(reverse("hub:brands"), self.brief_payload(consent="")).status_code, 400)
        self.client.post(reverse("hub:brands"), self.brief_payload(talent=BrandBrief.Talent.CELEBRITY, requested_talent="A suitable public figure", requested_talent_id="Q123"))
        self.assertEqual(BrandBrief.objects.get().submitted_by, self.owner)

    def test_invalid_or_honeypot_submissions_are_not_saved_and_repeat_new_enquiries_are_throttled(self):
        self.assertEqual(self.client.post(reverse("hub:brands"), self.brief_payload(email="invalid")).status_code, 400)
        self.assertEqual(self.client.post(reverse("hub:brands"), self.brief_payload(request_key="bad")).status_code, 400)
        self.client.post(reverse("hub:brands"), self.brief_payload(website_confirmation="bot-filled"))
        self.assertFalse(BrandBrief.objects.exists())
        self.client.post(reverse("hub:brands"), self.brief_payload())
        self.assertEqual(self.client.post(reverse("hub:brands"), self.brief_payload()).status_code, 400)
        self.assertEqual(BrandBrief.objects.count(), 1)

    def test_interest_shortlist_only_includes_approved_available_active_profiles(self):
        profile = self.profile(self.owner, [Industry.AUTOMOBILE, Industry.TECHNOLOGY])
        self.verify_social(self.owner)
        self.profile(self.other, [Industry.FMCG])
        pending_user = User.objects.create_user("pending")
        self.profile(pending_user, [Industry.AUTOMOBILE], status=CreatorProfile.Status.PENDING)
        paused_user = User.objects.create_user("not-available")
        self.profile(paused_user, [Industry.AUTOMOBILE], accepting_briefs=False)
        inactive = User.objects.create_user("inactive", is_active=False)
        self.profile(inactive, [Industry.AUTOMOBILE])
        unverified = User.objects.create_user("unverified")
        self.profile(unverified, [Industry.AUTOMOBILE])
        matches = matching_creators(self.brief([Industry.AUTOMOBILE, Industry.TECHNOLOGY]))
        self.assertEqual([match["profile"] for match in matches], [profile])
        self.assertEqual(matches[0]["score"], 2)

    def test_shortlist_orders_by_shared_interests_and_is_not_public(self):
        first = self.profile(self.owner, [Industry.AUTOMOBILE])
        second = self.profile(self.other, [Industry.AUTOMOBILE, Industry.TECHNOLOGY])
        self.verify_social(self.owner)
        self.verify_social(self.other)
        brief = self.brief([Industry.AUTOMOBILE, Industry.TECHNOLOGY])
        self.assertEqual([item["profile"] for item in matching_creators(brief)], [second, first])
        url = reverse("admin:hub_brandbrief_matches", args=[brief.pk])
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.finance)
        response = self.client.get(url)
        self.assertContains(response, second.display_name)
        self.assertContains(response, "Interest overlap suggests fit")

    def test_match_admin_requires_permission_to_view_both_briefs_and_creator_profiles(self):
        staff = User.objects.create_user("limited-staff", is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename="view_brandbrief"))
        self.client.force_login(staff)
        brief = self.brief()
        self.assertEqual(self.client.get(reverse("admin:hub_brandbrief_matches", args=[brief.pk])).status_code, 403)

    def test_profiles_and_contact_details_do_not_leak_into_public_pages(self):
        self.profile(self.owner, [Industry.AUTOMOBILE])
        brief = self.brief()
        for url in (reverse("hub:home"), reverse("hub:creators"), reverse("hub:brands"), reverse("hub:support")):
            response = self.client.get(url)
            self.assertNotContains(response, self.owner.email)
            self.assertNotContains(response, brief.email)

    def test_post_endpoints_keep_csrf_protection_and_confirmation_is_not_cached(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse("hub:brands"), self.brief_payload()).status_code, 403)
        response = self.client.get(reverse("hub:brief-received"))
        self.assertIn("no-store", response["Cache-Control"])
        self.assertContains(response, 'noindex,nofollow')
