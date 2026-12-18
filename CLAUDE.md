# Biệt Đội Bản Đồ Việt — daily production

YouTube channel **Biệt Đội Bản Đồ Việt** (@bietdoibandoviet, channel id UC3iWd8s4haRBiHhkTNDXovg, Google account qkrwnals359@gmail.com).
Vietnamese-language Shorts on Vietnamese history, told with animated maps, in strict chronological order (plan.json).
One Short goes public every day at **08:00 (UTC+7)**. When an era in plan.json is finished, its Shorts are joined into one long 16:9 video (engine/build_long.py).
The owner speaks Korean: report to them in short, plain Korean.

## Daily run (produce the episode for TOMORROW 08:00)
1. `cd engine && ./setup.sh` (downloads map data, fonts and the Vietnamese voice model; builds textures, ~1–2 min). It must print "voice ok" and no WARNING; if the voice model could not be downloaded, say so in the report.
2. Next episode = the first entry of `plan.json` `episodes` whose slug is not in `episodes.json` (never take from `backlog`). If none is left, produce nothing: report in Korean that the series is finished and the owner should pick the next topics. Previous spec = highest-numbered file in `engine/specs/`.
   - The owner wants every episode to feel different in CONTENT (same visual template is fine): each one answers its own question with its own angle (a place, a route, a number, an object, one scene). Do not repeat the previous episode's story or structure; vary the hook type and the map actions.
   - 20th-century wars: use Vietnamese mainstream terms ("Kháng chiến chống Mỹ", "giải phóng miền Nam, thống nhất đất nước"), stay factual and neutral, no casualty-shock imagery, no contemporary politics.
3. Research the facts with WebSearch (Vietnamese sources: nhandan.vn, Wikipedia vi, textbooks). Accuracy first. Legends are told as legends ("Theo truyền thuyết…"), uncertain dates as "Khoảng năm …".
4. Write `engine/specs/NNN.json` following `engine/SPEC.md`:
   - `start_cam` and the hook's `cam_from` = previous spec's last beat `cam` (the long video must flow).
   - 9–12 beats, 4.0–4.6 s each, Short total 55–60 s. Hook = a curious question.
   - NO next-episode teaser (the owner forbids it): `next.text` must never name or hint at the next topic ("Tiếp theo…" is banned). Use a subscribe/comment call instead, e.g. `"text": "*Đăng ký* để xem thêm lịch sử Việt Nam qua bản đồ"`, with an optional `outro` question that invites comments. Same in descriptions: no "Tiếp theo" line.
   - `era` = the plan entry's era.
   - Narration: every hook/beat/next is read aloud by the VAIS1000 voice from its caption (engine stretches a beat when the voice is longer). Write captions that sound natural when spoken. Use an optional `"say"` field when the spoken text must differ (pronunciation, abbreviations). Numbers and "TCN" are converted to words automatically.
5. Check frames: `python3 engine.py test specs/NNN.json short <6–10 times>` then Read `test.jpg`. Fix overlaps, off-screen pins, wrong places. Also check `long` once.
6. Render: `python3 engine.py short specs/NNN.json out/NNN_short.mp4` (≈6 min). Long segments are NOT stored; they are re-rendered from specs by build_long.py.
7. Publish the file at a public URL (orphan branch `media`, force-pushed, only today's file):
   ```
   rm -rf /tmp/media && mkdir -p /tmp/media/videos && cd /tmp/media && git init -q -b media
   git remote add origin https://github.com/bjhpig2-hub/ban-do-su-viet
   cp <repo>/engine/out/NNN_short.mp4 videos/NNN.mp4 && git add . && git -c user.name=bjhpig2-hub -c user.email=bjhpig2-hub@users.noreply.github.com commit -qm "media NNN" && git push -f origin media
   SHA=$(git rev-parse HEAD)   # URL: https://raw.githubusercontent.com/bjhpig2-hub/ban-do-su-viet/$SHA/videos/NNN.mp4
   ```
8. Upload with Windsor.ai (connector `youtube`, account `168765`, action `upload_video`):
   `privacy_status: "private"`, `publish_at: "<tomorrow>T08:00:00+07:00"`, `made_for_kids: false`, `category_id: "27"`,
   title `"<hook question> | <topic>"` (≤100 chars, Vietnamese, NO episode number),
   description: 2–3 Vietnamese lines about the episode (+ the estimate/legend note when relevant) + blank line +
   "🗺️ Biệt Đội Bản Đồ Việt – lịch sử Việt Nam qua từng tấm bản đồ.\n📅 Video mới lúc 8 giờ sáng mỗi ngày." + blank line + 3–4 hashtags incl. #lichsuvietnam #shorts,
   tags: 8–10 Vietnamese keywords (plain words, no "#").
   - If Windsor answers that the daily upload limit is reached (team limit: 1 upload/day, resets 00:00 Pacific = 15:00 UTC+7): if the built-in browser tools (`Claude_Browser__*`) are available and signed in to the channel, upload in YouTube Studio instead (open `studio.youtube.com/channel/UC3iWd8s4haRBiHhkTNDXovg/videos/upload?d=ud`, then in the page: `fetch(rawURL)` → `new File([blob], …)` → `DataTransfer` → set `input[name=Filedata].files` and dispatch `change`; fill title/description, "not made for kids", Visibility → Schedule tomorrow 오전 8:00, local time GMT+7). Otherwise send the mp4 to the owner with the title/description/tags and say plainly that the upload limit blocked it.
8b. **AI disclosure — ALWAYS, for every upload (the owner insists):** Windsor cannot set it, so open `https://studio.youtube.com/video/<VIDEO_ID>/edit` in the built-in browser, click "자세히 보기", in the section "AI 사용" select **예**, click **저장**, and verify the 예 radio is checked and Save is greyed out. If the browser is not available, tell the owner clearly in the report that the AI box for this video still has to be checked by hand (give the Studio link). In Studio uploads, set it on the details step before scheduling.
9. Append `{"slug","publish","video_id","via"}` to `episodes.json`; commit spec + episodes.json to `main` and push.
10. If this episode is the last of its era: `python3 build_long.py "<era>" out/long.mp4`, push it the same way, upload it public (or scheduled 20:00 today) with the chapter list in the description, and tell the owner.
10b. **Independent QA before sending (the owner insists):** before anything is sent to the owner, have a separate reviewer (a subagent that did not make the video) check facts against sources, Vietnamese wording, frames (label overlaps, cut text), thumbnails and the upload texts. Fix everything it finds, re-render, and only then send. Tell the owner in one line that QA was done and what was fixed.
11. Report in Korean (3–5 lines): topic, scheduled time + link, anything that failed. Never claim a step worked if it did not.
12. **ALWAYS send the owner (the owner insists, every episode):**
    - Thumbnails: write `engine/thumbs/NNN.json` (see the docstring of `engine/thumb.py`; short punchy Vietnamese text, a map scene of the episode) and run `python3 thumb.py thumbs/NNN.json out/NNN_thumb` → send `out/NNN_thumb_short.jpg` (1080×1920) and `out/NNN_thumb_16x9.jpg` (1280×720). Check them with Read first (no overlaps).
    - In the report, each in its own code block so it can be copied: title, description, tags (comma-separated, no "#"), and a pinned comment in Vietnamese (a question that invites comments + "Bạn muốn xem tấm bản đồ nào tiếp theo?"), with a one-line Korean gloss of the pinned comment.
    - Commit `engine/thumbs/NNN.json` with the spec.

## Hard rules
- No episode numbers (Tập 1, Nº…) anywhere: video, title, description.
- Never draw modern borders or any foreign claim line in the sea. The sea is "Biển Đông"; Hoàng Sa / Trường Sa belong to Việt Nam.
- Stay neutral and factual; for the 20th century follow mainstream Vietnamese historiography and avoid contemporary politics.
- Do not change existing episodes' specs once published (the long videos are built from them).
