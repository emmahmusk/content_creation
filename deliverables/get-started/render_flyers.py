"""Render Kraftaa's seven persona flyers at Instagram portrait size.

Run from the repository root with: venv/Scripts/python.exe deliverables/get-started/render_flyers.py
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
SIZE = (1080, 1350)
TEAL = (91, 206, 195)
WHITE = (250, 249, 250)
MUTED = (216, 218, 223)
DARK = (8, 12, 18)
FONT_REGULAR = "C:/Windows/Fonts/segoeui.ttf"
FONT_BOLD = "C:/Windows/Fonts/segoeuib.ttf"

FLYERS = [
    {
        "slug": "rising-artist", "persona": "RISING ARTISTS", "photo": "rising-artist.png",
        "headline": ("Your next fan", "starts here."),
        "body": "Build your creator profile and show your work. No Wikidata match? Fans can still suggest you by name.",
        "cta": "CREATE YOUR PROFILE", "url": "kraftaa.com/creators-brands/creators/",
    },
    {
        "slug": "established-talent", "persona": "ARTISTS & CELEBRITIES", "photo": "established-talent.png",
        "headline": ("Let the room", "see what’s next."),
        "body": "See the pairings fans imagine. Explore brand work with scope, fee and rights agreed up front.",
        "cta": "EXPLORE OPPORTUNITIES", "url": "kraftaa.com/creators-brands/creators/",
    },
    {
        "slug": "fan", "persona": "FANS", "photo": "fan.png",
        "headline": ("Your favourite", "starts a story."),
        "body": "Back a name. Suggest a collaboration or a celebrity ring matchup. See what the community gets behind.",
        "cta": "ENTER THE FAN ROOM", "url": "kraftaa.com/fan-room/",
    },
    {
        "slug": "brand-event", "persona": "BRANDS & EVENT ORGANIZERS", "photo": "brand-event.png",
        "headline": ("Find the face", "for your idea."),
        "body": "Tell us your goal, audience and budget. Kraftaa reviews talent fit and the route to an introduction.",
        "cta": "SHARE A BRIEF", "url": "kraftaa.com/creators-brands/brands/",
    },
    {
        "slug": "streamer", "persona": "STREAMERS & VIDEO CREATORS", "photo": "streamer.png",
        "headline": ("One stream.", "More moments."),
        "body": "Upload your video. Find standout moments. Choose and export clips worth sharing.",
        "cta": "START CLIPPING", "url": "kraftaa.com/",
    },
    {
        "slug": "fan-scout", "persona": "FAN SCOUTS", "photo": "fan-scout.png",
        "headline": ("Know the talent?", "Bring the brand."),
        "body": "Share your Fan Scout link. Earn 20% of Kraftaa’s connection fee after a confirmed introduction.",
        "cta": "BECOME A FAN SCOUT", "url": "kraftaa.com/referrals/#fan-scout",
    },
    {
        "slug": "creator-referral", "persona": "CREATOR REFERRAL PARTNERS", "photo": "creator-referral.png",
        "headline": ("Good referrals.", "Recurring rewards."),
        "body": "Invite a creator. Earn 25% on eligible verified credit purchases for their first 12 months.",
        "cta": "JOIN CREATOR REFERRALS", "url": "kraftaa.com/referrals/",
    },
]


def font(path, size):
    return ImageFont.truetype(path, size)


def fit_photo(photo):
    image = Image.open(photo).convert("RGB")
    width, height = image.size
    scale = max(SIZE[0] / width, SIZE[1] / height)
    resized = image.resize((round(width * scale), round(height * scale)), Image.Resampling.LANCZOS)
    left = (resized.width - SIZE[0]) // 2
    top = (resized.height - SIZE[1]) // 2
    return resized.crop((left, top, left + SIZE[0], top + SIZE[1])).convert("RGBA")


def overlay_gradient(image):
    gradient = Image.new("RGBA", SIZE)
    pixels = gradient.load()
    for y in range(SIZE[1]):
        if y < 650:
            alpha = round(210 - 188 * y / 650)
        elif y < 860:
            alpha = 22
        else:
            alpha = round(22 + 222 * (y - 860) / (SIZE[1] - 860))
        for x in range(SIZE[0]):
            pixels[x, y] = (*DARK, alpha)
    return Image.alpha_composite(image, gradient)


def draw_wrapped(draw, text, xy, max_width, face, fill, line_height):
    x, y = xy
    words = text.split()
    line = ""
    for word in words:
        candidate = f"{line} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=face)[2] > max_width and line:
            draw.text((x, y), line, font=face, fill=fill)
            y += line_height
            line = word
        else:
            line = candidate
    if line:
        draw.text((x, y), line, font=face, fill=fill)
        y += line_height
    return y


def render(spec):
    image = overlay_gradient(fit_photo(ASSETS / spec["photo"]))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((30, 30, 1050, 1320), radius=26, outline=(255, 255, 255, 54), width=2)

    logo = Image.open(ROOT / "static/images/kraftaa-wordmark.png").convert("RGBA")
    logo.thumbnail((286, 72), Image.Resampling.LANCZOS)
    image.alpha_composite(logo, (65, 66))
    draw.rounded_rectangle((817, 75, 1015, 128), radius=26, outline=(*TEAL, 185), width=2)
    draw.text((852, 88), "GET STARTED", font=font(FONT_BOLD, 21), fill=TEAL)
    draw.line((65, 164, 1015, 164), fill=(255, 255, 255, 90), width=2)

    draw.rounded_rectangle((65, 213, 75, 260), radius=4, fill=TEAL)
    draw.text((95, 216), spec["persona"], font=font(FONT_BOLD, 27), fill=TEAL)

    first, second = spec["headline"]
    face = font(FONT_BOLD, 76)
    for line in (first, second):
        while draw.textbbox((0, 0), line, font=face)[2] > 915:
            face = font(FONT_BOLD, face.size - 2)
    draw.text((65, 297), first, font=face, fill=WHITE, stroke_width=1, stroke_fill=(5, 8, 12))
    draw.text((65, 389), second, font=face, fill=TEAL, stroke_width=1, stroke_fill=(5, 8, 12))

    draw.line((65, 1014, 1015, 1014), fill=(*TEAL, 170), width=3)
    draw.text((65, 1040), "YOUR FIRST MOVE", font=font(FONT_BOLD, 22), fill=TEAL)
    end = draw_wrapped(draw, spec["body"], (65, 1080), 950, font(FONT_REGULAR, 28), WHITE, 38)
    if end > 1190:
        raise ValueError(f"Body copy overlaps call to action: {spec['slug']}")

    draw.rounded_rectangle((65, 1215, 650, 1281), radius=16, fill=TEAL)
    draw.text((92, 1231), spec["cta"], font=font(FONT_BOLD, 24), fill=DARK)
    draw.line((596, 1258, 620, 1234), fill=DARK, width=4)
    draw.line((606, 1234, 620, 1234, 620, 1248), fill=DARK, width=4)
    url_size = 20
    while draw.textbbox((0, 0), spec["url"], font=font(FONT_REGULAR, url_size))[2] > 339:
        url_size -= 1
    draw.text((676, 1238), spec["url"], font=font(FONT_REGULAR, url_size), fill=MUTED)

    path = HERE / f"kraftaa-get-started-{spec['slug']}.png"
    image.convert("RGB").save(path, optimize=True)
    return path


if __name__ == "__main__":
    for flyer in FLYERS:
        print(render(flyer))
