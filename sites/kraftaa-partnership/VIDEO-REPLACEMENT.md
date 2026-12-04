# Replacing the Creator Partnerships video

The public playbook serves its video from `dist/assets/kraftaa-partnership-intro.mp4` and English captions from `dist/assets/intro.vtt`. The poster image is `dist/assets/film-poster.jpg`. The page expects a 16:9 MP4 (H.264 video with AAC audio) and WebVTT captions.

## Use your own screen recording

1. Record your real Kraftaa workflow and summarize the key benefits and how a creator can activate a partnership. Use a 16:9 canvas at 1280×720 or 1920×1080. Keep the introduction around two minutes.
2. Export an MP4 with H.264 video and AAC audio. Avoid exposing personal account information, internal dashboards or unreleased features.
3. Replace `dist/assets/kraftaa-partnership-intro.mp4` with your approved recording, keeping that filename.
4. Replace `dist/assets/intro.vtt` with captions synchronized to your recording. Save as UTF-8 WebVTT. A basic cue looks like:

   ```text
   WEBVTT

   00:00:00.000 --> 00:00:04.000
   Welcome to Kraftaa Creator Partnerships.
   ```

5. Replace `dist/assets/film-poster.jpg` with a 16:9 thumbnail from the new recording.
6. Update the accessible transcript in `dist/assets/video-script.json` and `dist/assets/video-script.txt`, then check the captions, transcript and poster agree with the video.

The build script `make_video.py` can regenerate the current sample animation and narration. Running it overwrites the MP4, poster, caption and script assets. Keep your screen recording separately and do not run the sample build after replacing them unless you intend to restore the sample.
