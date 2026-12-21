"""Editorially reviewed debate prompts, kept separate from fan-submitted topics."""

TOPICS = (
    ("creativity_ai", "Creativity in the age of AI"),
    ("youth_opportunity", "Opening more doors for young people"),
    ("sport_impact", "The power of sport beyond the game"),
    ("digital_trust", "Trust in a digital world"),
    ("culture_identity", "Culture, identity and global influence"),
    ("future_work", "The future of work and talent"),
)

TOPIC_GROUPS = {
    "general": TOPICS,
    "politics": (
        ("public_trust", "Building trust in public leadership"),
        ("youth_jobs", "More opportunities for young people"),
        ("everyday_costs", "Making everyday life more affordable"),
        ("education_future", "The future of education"),
        ("digital_public", "Technology and public services"),
        ("accountability", "What accountability should look like"),
    ),
    "music": (
        ("artists_ai", "Artists and the age of AI"),
        ("music_ownership", "Who owns the future of music?"),
        ("new_sound", "How new sounds reach the world"),
        ("fan_connection", "What fans want from artists"),
        ("creative_careers", "Making creative careers last"),
        ("music_culture", "Music and cultural identity"),
    ),
    "sports": (
        ("next_athletes", "Opening doors for young athletes"),
        ("sport_communities", "Sport and stronger communities"),
        ("athlete_welfare", "Life beyond competition"),
        ("fair_play", "What fair play means today"),
        ("sport_media", "The future of sport and media"),
        ("sport_opportunity", "Making sport more accessible"),
    ),
    "business": (
        ("founder_trust", "Building brands people trust"),
        ("work_future", "The future of work"),
        ("business_creativity", "Where business meets creativity"),
        ("growth_communities", "Growth that benefits communities"),
        ("young_founders", "Opening doors for young founders"),
        ("responsible_tech", "Using technology responsibly"),
    ),
}


def profession_group(profession):
    value = (profession or "").casefold()
    if any(word in value for word in ("politician", "political", "minister", "legislator", "statesperson", "governor")):
        return "politics"
    if any(word in value for word in ("singer", "musician", "rapper", "songwriter", "composer", "record producer", "disc jockey")):
        return "music"
    if any(word in value for word in ("athlete", "footballer", "boxer", "basketball", "tennis", "sportsperson", "cricketer")):
        return "sports"
    if any(word in value for word in ("businessperson", "entrepreneur", "executive", "founder", "investor")):
        return "business"
    return "general"


TOPIC_LABELS = dict(TOPICS)
CURATED_LABELS = frozenset(label for topics in TOPIC_GROUPS.values() for _, label in topics)
