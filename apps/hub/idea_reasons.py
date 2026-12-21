"""Short, category-specific prompts for community collaboration pitches."""

REASON_GROUPS = [
    {"kind": "artists", "prompt": "What could these artists make together?", "placeholder": "Add the sound, song or moment you imagine…", "options": [
        ("artists_sound", "A fresh sound", "sound"),
        ("artists_audience", "Fans want both voices", "artists"),
        ("artists_stage", "A live moment", "spark"),
        ("artists_story", "A shared story", "debate"),
    ]},
    {"kind": "brand", "prompt": "Why should this brand work with this talent?", "placeholder": "What campaign or story could they build?", "options": [
        ("brand_fit", "Natural brand fit", "brand"),
        ("brand_audience", "The right audience", "artists"),
        ("brand_story", "A story worth telling", "debate"),
        ("brand_campaign", "A bold campaign", "spark"),
    ]},
    {"kind": "brands", "prompt": "What could these brands build together?", "placeholder": "What shared product, event or campaign do you see?", "options": [
        ("brands_product", "A joint product", "brands"),
        ("brands_audience", "Shared audience", "artists"),
        ("brands_event", "A standout event", "spark"),
        ("brands_purpose", "A shared purpose", "debate"),
    ]},
    {"kind": "fight", "prompt": "What makes this ring matchup compelling?", "placeholder": "Describe the respectful, professionally run event you imagine…", "options": [
        ("fight_rivalry", "A compelling rivalry", "fight"),
        ("fight_fans", "Fans want the matchup", "artists"),
        ("fight_cause", "A fight for a cause", "spark"),
        ("fight_event", "A major live event", "brand"),
    ]},
    {"kind": "podcast", "prompt": "Why should this guest be on this show?", "placeholder": "What would you want them to talk about?", "options": [
        ("podcast_story", "A story worth hearing", "podcast"),
        ("podcast_questions", "Questions fans have", "debate"),
        ("podcast_audience", "The right audience", "artists"),
        ("podcast_perspective", "A new perspective", "spark"),
    ]},
    {"kind": "debate", "prompt": "Why would this exchange matter?", "placeholder": "What perspective or question would make it worth hearing?", "options": [
        ("debate_views", "Different viewpoints", "debate"),
        ("debate_topic", "A timely topic", "spark"),
        ("debate_fans", "Fans want answers", "artists"),
        ("debate_exchange", "A thoughtful exchange", "podcast"),
    ]},
]

REASON_LABELS = {kind: {key: label for key, label, _ in group["options"]} for group in REASON_GROUPS for kind in [group["kind"]]}
REASON_DETAILS = {group["kind"]: {key: {"label": label, "icon": icon} for key, label, icon in group["options"]} for group in REASON_GROUPS}
REASON_CHOICES = [(key, label) for group in REASON_GROUPS for key, label, _ in group["options"]]
