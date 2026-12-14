# Activity plans

When a trip has a skill-based activity (snowboarding, skiing, diving, surfing), build a day-by-day plan in the trip folder so the learner knows what to practise each day and when to move on.

## How the snowboarding plan was built

1. Pick 2–4 well-known beginner videos (REI, SnowboardProCamp, Terradrift). Fetch transcripts with the yt-transcript skill so you can cite **real timestamps**. If a transcript fails (YouTube 429), say so and don't invent timestamps.
2. Order the skills the way instructors do (AASI/CASI): falling, one foot, straight glide, J-turns, heel side-slip, falling leaf, toe edge, garlands, linked turns, then mileage and the chairlift. Never skip the side-slip.
3. For each day: goal, drills with timestamps, a "you're ready when…" test, and a fun finish.
4. Add gear and safety (helmet, wrist guards), mountain etiquette, and a daily routine. Stop early; injuries happen on the last tired run.
5. Write it as Markdown (`<activity>-plan.md`); optionally an interactive HTML version (interactive-explainer skill). Tag those days in trip-details.html (`"tag": "snowboard"`) so the page gets a filter for them.
6. Cross-check the travel insurance: self-taught, no instructor, on-piste only. See [insurance-sg.md](insurance-sg.md).

A reusable plan: [activities/snowboarding-self-taught.md](activities/snowboarding-self-taught.md).

## Checking ski areas before the trip (early season)

In this workspace, use the project skill `ski-status` (.claude/skills/ski-status) for the full check: official status, beginner terrain, wind forecast script, roads and output format. The notes below are the short version.


- About a week before the ski days, check every hill within about 2 h of the base, not just the planned one. Record it in a `ski-areas.md` in the trip folder: status, lifts and courses open, snow depth, ticket and rental prices, and drive time. Link it from trip-details.html (`sources` and the ski-day `todo`), and add it to the trip pack with `--append`.
- Use the resort's own site first. In Japan, the "本日のゲレンデ" (today's slopes) box usually shows status, snow depth, and lifts and courses open, with an update time. SURF&SNOW's opening list (surfsnow.jp/open/) is good for getting an overview, but some rows are out of date ("シーズン終了", "season ended", carried over from last season). SnowJapan's resort URLs returned 404 when fetched.
- In early season, a resort can be "open" with only the summit runs. Then you ride the gondola up **and down**, and the last gondola down sets the end of the day. Check this before sending beginners there.
- Small municipal hills close for good. Check that a hill still operates before recommending it.
- Watch for early-season ticket discounts at the big resorts. They can make a far, fully open resort cheaper than a near, part-open one.
