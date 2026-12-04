from django.urls import path
from .views import profile, register, tiktok_callback, tiktok_connect, tiktok_creator_info, tiktok_disconnect, tiktok_media, youtube_callback, youtube_connect, youtube_disconnect
urlpatterns = [
    path("register/", register, name="register"),
    path("profile/", profile, name="profile"),
    path("youtube/connect/", youtube_connect, name="youtube-connect"),
    path("youtube/callback/", youtube_callback, name="youtube-callback"),
    path("youtube/disconnect/", youtube_disconnect, name="youtube-disconnect"),
    path("tiktok/connect/", tiktok_connect, name="tiktok-connect"),
    path("tiktok/callback/", tiktok_callback, name="tiktok-callback"),
    path("tiktok/disconnect/", tiktok_disconnect, name="tiktok-disconnect"),
    path("tiktok/creator-info/", tiktok_creator_info, name="tiktok-creator-info"),
    path("tiktok/media/", tiktok_media, name="tiktok-media"),
]
