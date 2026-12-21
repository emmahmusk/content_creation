from itertools import permutations

from django.db import migrations


# Frozen labels from the original reason picker. Keep this independent of UI copy changes.
REASONS = {
    "artists": (("artists_sound", "A fresh sound"), ("artists_audience", "Fans want both voices"), ("artists_stage", "A live moment"), ("artists_story", "A shared story")),
    "brand": (("brand_fit", "Natural brand fit"), ("brand_audience", "The right audience"), ("brand_story", "A story worth telling"), ("brand_campaign", "A bold campaign")),
    "brands": (("brands_product", "A joint product"), ("brands_audience", "Shared audience"), ("brands_event", "A standout event"), ("brands_purpose", "A shared purpose")),
    "fight": (("fight_rivalry", "A compelling rivalry"), ("fight_fans", "Fans want the matchup"), ("fight_cause", "A fight for a cause"), ("fight_event", "A major live event")),
    "podcast": (("podcast_story", "A story worth hearing"), ("podcast_questions", "Questions fans have"), ("podcast_audience", "The right audience"), ("podcast_perspective", "A new perspective")),
    "debate": (("debate_views", "Different viewpoints"), ("debate_topic", "A timely topic"), ("debate_fans", "Fans want answers"), ("debate_exchange", "A thoughtful exchange")),
}


def backfill_reasons(apps, schema_editor):
    Idea = apps.get_model("hub", "CollaborationIdea")
    for idea in Idea.objects.all().iterator():
        if idea.reason_keys:
            continue
        choices = REASONS.get(idea.kind, ())
        candidates = [option for size in (1, 2) for option in permutations(choices, size)]
        candidates.sort(key=lambda option: len("; ".join(label for _, label in option)), reverse=True)
        for candidate in candidates:
            prefix = "; ".join(label for _, label in candidate) + "."
            if idea.idea == prefix or idea.idea.startswith(prefix + " "):
                idea.reason_keys = [key for key, _ in candidate]
                idea.idea_detail = idea.idea[len(prefix):].strip()
                idea.save(update_fields=["reason_keys", "idea_detail"])
                break


class Migration(migrations.Migration):
    dependencies = [("hub", "0021_collaborationidea_reasons")]

    operations = [migrations.RunPython(backfill_reasons, migrations.RunPython.noop)]
