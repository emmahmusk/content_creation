# Kraftaa Get Started flyer set

Seven social-ready portrait flyers, each 1080 × 1350 pixels. The PNGs are ready for Instagram feed posts and can be cropped for TikTok or Reels covers. The contact sheet previews the complete set.

| Persona | Flyer | Start path |
| --- | --- | --- |
| Rising artists | `kraftaa-get-started-rising-artist.png` | `https://kraftaa.com/creators-brands/creators/` |
| Artists and celebrities | `kraftaa-get-started-established-talent.png` | `https://kraftaa.com/creators-brands/creators/` |
| Fans | `kraftaa-get-started-fan.png` | `https://kraftaa.com/fan-room/` |
| Brands and event organizers | `kraftaa-get-started-brand-event.png` | `https://kraftaa.com/creators-brands/brands/` |
| Streamers and video creators | `kraftaa-get-started-streamer.png` | `https://kraftaa.com/` |
| Fan Scouts | `kraftaa-get-started-fan-scout.png` | `https://kraftaa.com/referrals/#fan-scout` |
| Creator referral partners | `kraftaa-get-started-creator-referral.png` | `https://kraftaa.com/referrals/` |

## Campaign copy notes

- Wikidata is a public search source. A missing result does not say anything about a person's recognition. People can still be suggested by name.
- A fan's idea is a proposal, not a confirmed collaboration or fight. Public ideas are reviewed before publication.
- The flyer does not promise a payout for suggesting an idea. Fan Scout and creator referral rewards use their stated conditions.

## Art direction and source

The seven original, photorealistic background scenes were created with OpenAI image generation, then typeset with the real Kraftaa wordmark and `render_flyers.py`. Each prompt requested a vertical editorial campaign photograph with deep charcoal space, warm practical light, restrained teal highlights, diverse Nigerian or West African subjects, cinematic realism, and no text or logos. Subject direction by flyer:

1. Rising artist recording vocals in a studio.
2. Established performer backstage before a show.
3. Fans immersed in a live concert.
4. Brand strategist planning an entertainment campaign.
5. Streamer recording in a creator studio.
6. Fan Scout at an event connecting talent and brands.
7. Creator referral partners reviewing a creator profile together.

The editable scene files are in `assets/`. Re-render with:

```powershell
venv/Scripts/python.exe deliverables/get-started/render_flyers.py
```
