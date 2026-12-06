import json
from unittest.mock import patch

import cloudinary.utils
from django.contrib.auth.models import Permission, User
from django.test import Client, TestCase, override_settings
from django.urls import resolve, reverse

from .models import CreatorPartnershipMedia
from .partnership_upload import CHUNK_BYTES, PLAYBACK_TRANSFORMATION, VIDEO_EXTENSIONS
from .views import creator_partnership_upload_signature


@override_settings(CLOUDINARY_CLOUD_NAME="test-cloud", CLOUDINARY_API_KEY="public-key",
                   CLOUDINARY_API_SECRET="private-secret", CREATOR_PARTNERSHIP_UPLOAD_MAX_BYTES=10_000_000,
                   SECURE_SSL_REDIRECT=False)
class PartnershipUploadTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("partnership-editor", is_staff=True)
        self.user.user_permissions.add(Permission.objects.get(codename="change_creatorpartnershipmedia"))
        self.client.force_login(self.user)
        self.url = reverse("creator-partnership-upload-signature")

    def prepare(self, **kwargs):
        return self.client.post(self.url, json.dumps({"filename": "video.mp4", "size": 7_000_000, **kwargs}), content_type="application/json")

    def test_actual_admin_url_resolves_to_the_signer_not_the_admin_catch_all(self):
        self.assertIs(resolve(self.url).func, creator_partnership_upload_signature)
        response = self.prepare()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertIn("no-store", response["Cache-Control"])
        ticket = response.json()
        self.assertNotIn("private-secret", response.content.decode())
        self.assertEqual(ticket["chunk_bytes"], CHUNK_BYTES)
        self.assertEqual(ticket["params"]["eager"], PLAYBACK_TRANSFORMATION)
        self.assertEqual(ticket["params"]["overwrite"], "false")
        self.assertEqual(ticket["params"]["eager_async"], "false")
        self.assertEqual(ticket["signature"], cloudinary.utils.api_sign_request(ticket["params"], "private-secret"))

    def test_common_extensions_case_insensitive_and_without_mime_type(self):
        for extension in VIDEO_EXTENSIONS:
            with self.subTest(extension=extension):
                self.assertEqual(self.prepare(filename=f"My film.{extension.upper()}").status_code, 200)

    def test_rejects_bad_metadata_empty_oversized_and_manifest_files(self):
        for metadata in ({"filename": "film.exe"}, {"filename": "film.m3u8"}, {"filename": "film.mpd"},
                         {"filename": ""}, {"filename": None}, {"filename": 4}, {"size": 0}, {"size": -1},
                         {"size": True}, {"size": "8"}, {"size": 1.5}):
            with self.subTest(metadata=metadata):
                self.assertEqual(self.prepare(**metadata).status_code, 400)
        self.assertEqual(self.prepare(size=10_000_001).status_code, 413)
        self.assertEqual(self.prepare(size=10_000_000).status_code, 200)
        for body in ("{", "null", "[]", '"string"', "\ufffd"):
            self.assertEqual(self.client.post(self.url, body, content_type="application/json").status_code, 400)

    def test_anonymous_nonstaff_and_staff_without_permission_receive_json_errors(self):
        self.client.logout()
        self.assertEqual(self.prepare().status_code, 401)
        user = User.objects.create_user("no-upload-permission", is_staff=True)
        self.client.force_login(user)
        self.assertEqual(self.prepare().status_code, 403)
        user.user_permissions.add(Permission.objects.get(codename="change_creatorpartnershipmedia"))
        user.is_staff = False
        user.save()
        self.assertEqual(self.prepare().status_code, 403)

    def test_add_permission_only_allows_initial_upload(self):
        user = User.objects.create_user("initial-uploader", is_staff=True)
        user.user_permissions.add(Permission.objects.get(codename="add_creatorpartnershipmedia"))
        self.client.force_login(user)
        self.assertEqual(self.prepare().status_code, 200)
        CreatorPartnershipMedia.objects.create()
        self.assertEqual(self.prepare().status_code, 403)

    def test_methods_and_csrf_protection(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response["Allow"], "POST")
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        self.assertEqual(csrf_client.post(self.url, '{}', content_type="application/json").status_code, 403)

    @override_settings(CLOUDINARY_API_SECRET="")
    def test_missing_configuration(self):
        response = self.prepare()
        self.assertEqual(response.status_code, 503)
        self.assertIn("not configured", response.json()["error"])

    @patch("apps.core.views.logger.exception")
    @patch("cloudinary.utils.api_sign_request", side_effect=RuntimeError("sensitive details"))
    def test_signing_failure_does_not_expose_internal_errors(self, sign, log):
        response = self.prepare()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("sensitive details", response.content.decode())
        log.assert_called_once()

    def test_upload_ids_are_unique_and_can_be_refreshed_only_by_owner_for_same_file(self):
        first, second = self.prepare().json(), self.prepare().json()
        self.assertNotEqual(first["params"]["public_id"], second["params"]["public_id"])
        refreshed = self.prepare(upload_token=first["upload_token"]).json()
        self.assertEqual(first["params"]["public_id"], refreshed["params"]["public_id"])
        self.assertEqual(self.prepare(size=5, upload_token=first["upload_token"]).status_code, 400)
        self.assertEqual(self.prepare(filename="other.mov", upload_token=first["upload_token"]).status_code, 400)
        self.assertEqual(self.prepare(upload_token=first["upload_token"] + "bad").status_code, 400)
        self.assertEqual(self.prepare(upload_token=["bad"]).status_code, 400)
        other = User.objects.create_user("other-editor", is_staff=True)
        other.user_permissions.add(Permission.objects.get(codename="change_creatorpartnershipmedia"))
        self.client.force_login(other)
        self.assertEqual(self.prepare(upload_token=first["upload_token"]).status_code, 400)

    def test_admin_renders_reversed_endpoint_and_format_policy(self):
        response = self.client.get(reverse("admin:core_creatorpartnershipmedia_add"))
        self.assertEqual(response.status_code, 403)
        self.user.user_permissions.add(Permission.objects.get(codename="add_creatorpartnershipmedia"))
        response = self.client.get(reverse("admin:core_creatorpartnershipmedia_add"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'data-signature-url="{self.url}"')
        self.assertContains(response, '.mkv')
        self.assertContains(response, 'data-max-bytes="10000000"')
        self.assertContains(response, 'partnership-video-cancel')
