"""Shared policy for direct creator-partnership video uploads."""

VIDEO_EXTENSIONS = (
    "mp4", "m4v", "mov", "webm", "mkv", "avi", "wmv", "flv",
    "mpeg", "mpg", "mpe", "m2v", "ts", "m2ts", "mts", "mxf", "ogv", "3gp", "3g2",
)
CHUNK_BYTES = 6_000_000  # Cloudinary requires at least 5 MB except for the last chunk.
# Generate this eagerly: upload-only containers and HEVC sources need a browser-safe rendition.
PLAYBACK_TRANSFORMATION = "ac_aac,f_mp4,vc_h264"
