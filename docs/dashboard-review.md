# Dashboard review — FortyGuard web dashboard, hands-on (ready to paste)

Tested on the FortyGuard Free plan (account Gabry, acc#tXvtzhXipt), 18 December 2026.

FortyGuard dashboard, hands-on review
Account: Gabry (acc#tXvtzhXipt), Free plan, subscribed state Texas. Chrome desktop, 1504x764 viewport. Tested 18 Dec 2026, roughly 13:00 to 15:45 EET.
## Headline
The product has real engineering behind it and a demo that looks impressive, but on the Free plan the path from "draw an area" to "a map I can defend" breaks in several places, and two of the analytics surfaces are enabled but do nothing. My one generated heatmap came back flat: every tile the same temperature, a legend with a single class, and minimum equal to maximum. That is the finding everything else hangs on, because a flat map with no error state is indistinguishable from "we had no data here" or "the model failed".
## What I did
Signed in, drew a 2.81 km2 circle over Austin, Texas, generated one heatmap for 23 Sep 2026, 15:00 to 15:59 at 100 m x 100 m. Generation took about 25 to 30 seconds with progress text ("Processing temporal resolution of the tiles", then "Storing heatmap"). Then I walked every panel on the result view, tried every button, and finally used the demo heatmap and the Selesious agent.
## 1. Sign-in and onboarding
Works. Login page, then straight to /map with a left rail (Heatmaps, Create heatmap, Find the Coolest Route, Demo Heatmaps, Austin, Settings, Feature Updates, Feedback, Profile) and a map. No product tour, no sample data loaded by default, no explanation of what a heatmap is before you are asked to draw one.
Surprise: the account shows a display name "Gabry" and an Account ID (acc#tXvtzhXipt) with no email visible on the profile card, only fields labelled Name, Email, Organization Name, Phone Number, Job Title, Subscribed State. A first-time user cannot tell whose account this is.
First-timer trap: nothing on the map screen says the account is limited to one US state, so the first thing most people will do is type their own city and hit a wall.
## 2. Choosing an area
Three options: draw a polygon, draw a circle, upload a boundary. Upload is greyed out on Free with no tooltip explaining which plan unlocks it.
The "Go to..." geocoder only resolves US places. Cairo returned Cairo, Illinois / Georgia / New York; Zamalek returned streets in Idaho; New Cairo returned nothing. Phoenix, Arizona raised "Location is outside your subscribed state". So the product is, in practice, a one-state product on Free and it never says so up front.
Defects:
- A 100 x 100 m tile renders as selected but the value is not registered, so Generate Map stays disabled with no message until you click the tile a second time. Repro: Create heatmap, pick polygon, drag a rectangle, choose the smallest tile, click a tile once, look at Generate Map.
- Dragging a polygon corner is flaky and can turn a rectangle into a triangle (corner snaps to a neighbour vertex).
- With the date picker open, pressing Escape closes the entire Temperature Mapping panel and loses the drawn area. Repro: Create heatmap, open the date field, press Escape.
- The "Size Estimate" step promises an estimated credit cost and never shows one.
## 3. Granularity, 100 / 80 / 60 / 20 m
On Free only 100 x 100 m is selectable. 80 m and 60 m appear but are greyed and unclickable. There is no 20 m option anywhere in the manual panel, even greyed, so the finest resolution the marketing implies is not visible as a possibility.
The panel does not explain the tradeoff at all; the words are just tile sizes. Selesious does explain it well ("About a city block per tile. Fastest, right for a whole city" / "More detail, a little longer to generate" / "Finest detail, best for a neighbourhood or one site"), which tells me the copy exists but was never put in the manual flow.
Defect: Selesious offers 80 m and 60 m as choices with no awareness that the account cannot use them. A user who picks one gets no warning that it is paywalled.
Missing: no explanation anywhere of what resolution the underlying model actually resolves at, so a 100 m tile is presented as if it were a measurement at 100 m rather than an estimate at 100 m. For an ML-literate user that is the first question and the product does not answer it.
## 4. Time frames
Single Hour, Range of Hours, Single Day, Range of Days, Single Month. On Free, Single Month is greyed. Single Hour works. Range of Hours and Single Day are selectable; I did not generate a second heatmap to test them (see coverage gaps).
Defect: no timezone is shown for the selected hour anywhere in the flow or in the result. "23 Sep 2026, 3:00 PM" could be Austin local, account local, or UTC, and the three differ by a lot at the hottest part of the day.
## 5. Generation and progress
Progress panel is informative when it is visible, but the "Task Progress" drawer overlaps the bottom-left of the create panel at this viewport size, so the panel's lower controls are clipped and the drawer covers them. I had to scroll inside a clipped container to reach Generate Map.
After a heatmap completes, the create panel resets to area 0 and clears the time frame. There is no "run again with the same settings" and no duplicate action, so reproducing your own map means redrawing the polygon. That is the single biggest reproducibility problem in the product.
## 6. The heatmap itself (the central defect)
My map: Heatmap ID 3d55712d-9f42-5e49-ad04-3ce579890128, Austin, 23 Sep 2026 15:00 to 15:59, 100 m, area 1.09 mi2 (2.81 km2), perimeter 4.16 mi. Metadata reports Minimum 97.4 F and Maximum 97.4 F. The legend has exactly one class: "97.45 - 97.45 F". The rendered map is a single flat colour inside the polygon.
So: no spatial information at all, no distribution, no uncertainty. A heatmap whose min equals max is not a heatmap, it is a filled polygon. And the UI presents it without a warning. A user would reasonably conclude the area is uniformly 97.4 F, which is physically implausible over 2.81 km2 of Austin at 3 pm.
For contrast, the built-in Demo Heatmap - Texas renders a rich circular gradient over Houston with 12 classes from 53.2 to 60.58 F at hour 00:00. So the rendering pipeline can do it; my generated map did not.
Also note the number drift: metadata says 97.4, the legend says 97.45, the tile popover says 97.45. Minor, but it is the kind of inconsistency that makes a reviewer distrust the pipeline.
## 7. Map Controls (what works)
Color Mode Continuous / Classed, Classed selected; MODE "Equal Class (Quantile)"; CLASSES stepper (12); COLOR SCHEME Sequential / Diverging / Cyclic; COLOR RAMP Spectral; Apply Settings with refresh and save icons; legend with F/C toggle, class pagination, per-class checkboxes and "Unselect all"; Layers (Heatmap Layer, Polygon Layer, Center, Download, Upload, Opacity 100%).
This is a good panel and the classed/continuous distinction is exactly the right primitive. On my flat map it has nothing to work with, so every setting produces the same picture.
Surprise, and it matters: on the demo map the legend rescales per hour. At 00:00 the classes run 53.2 to 60.58 F; at 01:00 they run 55.61 to 64.05 F. Colours therefore do not mean the same temperature from one hour to the next, which makes visual comparison across a time series actively misleading. For a product whose whole pitch is reading heat patterns, the ramp should be pinned across the series (or the pinning should be offered).
## 8. Statistics
The Statistics tab shows intro copy and a "Generate Statistics" button. The button is enabled (checked the DOM: disabled === false) and clicking it does nothing: no spinner, no panel, no error, after 20+ seconds, via both a real mouse click and a scripted click. This is the most damaging defect on the page, because statistics is exactly what a technical buyer opens first.
Repro: open any completed heatmap, Heatmap Information, Statistics, click Generate Statistics, wait.
## 9. Accuracy (Heatmap Accuracy Index)
The concept is good: a seven-tier index across historical, present, near-future and long-term, with tier 1 described as "Most ideal scenario". This is the honest uncertainty disclosure I was looking for.
But: the "Heatmap details" box shows Heatmap Name, Time frame Single Hour, and both Time Range and Temperature Range blank. No tier is assigned to my heatmap; tier 1 is merely highlighted green in the table, which reads as a default rather than a computed verdict.
So the one place the product tries to expose model confidence ends up telling the user nothing about their own map, and the highlighted row implies a score that was never computed. Worse than showing nothing.
## 10. Metadata
Complete and clean: name, ID, city, type ("Temperature Classification Map"), date created, time frame, start/end date, start/end time, granularity, area, perimeter, min/max. This is the panel I would copy into a ticket. The blank Time Range in Accuracy is doubly odd given this panel knows the dates.
## 11. Environmental Parameters
Intro copy asks you to navigate the map and click "Capture Environmental Parameters"; a "How it works?" link and a gallery with the empty state "No environmental parameters saved yet."
Clicking a tile opens a popover with Information (temperature, coordinates, "Load more Information") and Actions ("Capture View", "Capture Tile", plus an Environmental Parameters / Heat Intelligence selector).
Capture Tile switches the map to Satellite, shows a "Select a Tile to Capture" prompt, a heatmap opacity slider, and a Selected Tile panel with temperature, lat/lon, and three buttons: "Generate analysis from selected tile", "Replace tile", "Cancel".
Defects:
- "Generate analysis from selected tile" does nothing at all. No spinner, no panel, no error, no gallery entry, after 12 seconds, tried three ways. Repro: tile popover, Actions, Capture Tile, click a tile, Generate analysis from selected tile.
- The red "Cancel" button under Selected Tile does nothing. The only way out of capture mode is the "Close" button at the top right of the map; the Environmental Parameters rail icon cannot close the panel while in capture mode.
- "How it works?" videos never render (blank frame on every panel that has one).
## 12. Analytics and the paywalls
Four analytics items sit behind padlocks with a "Map" or "Chart" badge: Time Of Measure, Exceedance, Persistence, Time Series. Segmentation, Heat Intelligence and Map Comparison are also padlocked. Clicking any of them opens a plan modal, so the Free user can read the pitch but cannot evaluate the analysis. That is a defensible commercial choice, but it means a Free review of "is the analysis any good" is impossible by construction.
Paywall copy, for the record:
- Segmentation: "Available on Pro, Team". Satellite segmentation, street view analysis, area level insights.
- Map Comparison: "Available on Basic, Pro, Team". Side by side maps, temperature differences, saved comparisons.
- Heat Intelligence: "Available on Basic, Pro, Team". "Generate a PDF report... Each report uses credits and counts toward your monthly allowance". Basic 3 reports a month, Pro 15, Team 60.
- Monitor Configuration: "HEAT ALERT MONITORS", "Available on Basic, Pro, Team". Threshold alerts, Basic checks daily, Pro and Team hourly.
## 13. Heat Intelligence Report, Word and PDF
Word export does not exist. The Heat Intelligence modal advertises a PDF only, three buttons (Upgrade to Basic, Compare Plans, Maybe later), and it is gated behind Basic. So the Word/PDF export question is answered by absence: on this build there is one deliverable, it is a PDF, and a Free user cannot produce one.
## 14. Time-stepping playback
Works, but only where it is allowed. On my Single Hour map the Time Series Simulation block is greyed with the correct explanation that it needs a Range of Hours, Single Day, Range of Days or Single Month frame. On the Demo Heatmap - Texas (Single Day) the toggle enables and gives a slider plus previous / play / next buttons, with a live "Heatmap Time: 00:00 to 00:59" label; stepping to 01:00 re-renders the tiles and re-scales the legend.
So the mechanism is sound. Two criticisms: the legend rescaling described above, and the fact that a Free user's only working example of playback is a demo they cannot create themselves.
## 15. Twelve-hour hourly forecast
I could not reach it. Nothing in the Free surface is labelled forecast; the near-future analytics live behind the Analytics padlocks and Heat Intelligence. If the 12-hour forecast is one of the padlocked "Map"/"Chart" analytics, then the honest statement is that the headline forecasting feature is invisible on Free, which is a rough first impression for a product called FortyGuard.
## 16. Satellite view and street view
Satellite rendering works (Capture Tile switches the map to satellite imagery and the satellite basemap loads). On my generated map the Street View entry in the coordinate popover appeared greyed; on the demo map the popover lists Satellite View and Street View. Street view segmentation is explicitly a Pro/Team feature, so a Free user cannot test the segmentation claim. I did not complete a street-level walkthrough.
## 17. Selesious, the in-app agent
This is the best-designed part of the product and the most frustrating failure.
I asked, in plain language: "What is the hottest hour in Austin tomorrow?" It answered like a competent assistant: it recognised Austin is bigger than one heatmap ("covers up to 3.9 mi2"), drew a resizable circle centred on the city, and asked one focused clarifying question about detail level, with three options and honest plain-language tradeoffs. It then summarised what it had ("Here's what I have so far: 100 x 100 m. I'll ask only for what's still missing"), showed "Understanding your request...", and produced a "Ready to generate" card: Time frame Single day, Date 2026-12-19 to 2026-12-19, From 12:00 AM, Until 11:00 PM, Tile size 100 x 100 m, Map Temperature Map, with Edit and Generate Map.
That is a genuinely good translation of intent into a configured analysis: it inferred tomorrow's date correctly, chose a whole-day frame because the question was about an hour within the day, and asked exactly one question.
Then Generate Map failed: "I could not get what I needed for that. If it was about an existing map, open one from your heatmap list first; if it was a new one, tell me the place or draw the area and ask me again." The circle was already drawn, the place was already resolved, the settings were already complete. The message blames the user for information the agent already holds, and after the failure the card loses its Edit and Generate Map buttons, so there is no retry and no way to change one field. Repro: open Selesious, ask "What is the hottest hour in Austin tomorrow?", pick 100 m, wait for Ready to generate, click Generate Map.
Also: the agent offers 80 m and 60 m without checking the plan, and the card never shows a timezone.
## 18. Demo heatmaps
One item: "Demo Heatmap - Texas, Single Day". It opens a circular heatmap over Houston with a real gradient and 12 classes. Useful as a reference of what output should look like, but as a demo it is weak: on first load it renders four blue tiles near downtown and no data anywhere else, so a new user's first impression of "demo" is four coloured squares.
## 19. Usage meter
Profile, Usage: Heatmaps and Routes tabs. "Heatmap Usage Today 1 / 30", Heatmaps Created Today 1, Remaining 29, Daily Limit 30 heatmaps, "Daily Usage 3.3% of daily limit used". Clear and honest.
Inconsistency: heatmap usage is counted in heatmaps per day, while Heat Intelligence is described in "credits" against a monthly allowance. Two unit systems in one product, neither explained, and the Size Estimate step that was supposed to show credit cost shows nothing.
## 20. Other surfaces
"Find the Coolest Route" is present and disabled on Free. Settings, Feature Updates and Feedback exist in the rail; I opened none of them in depth. Logout and Open Account Console (plans, credits, billing, team) are on the profile card.
## Defect list, with repro
1. Generated heatmap is flat: min = max = 97.4 F, single legend class. Repro: generate any Single Hour map at 100 m, open Heatmap Information, Metadata.
2. Generate Statistics is enabled and inert. Repro: Heatmap Information, Statistics, click Generate Statistics.
3. Accuracy shows blank Time Range and Temperature Range and assigns no tier, while highlighting tier 1. Repro: Heatmap Information, Accuracy.
4. Environmental Parameters: "Generate analysis from selected tile" is inert. Repro: tile popover, Actions, Capture Tile, pick a tile, Generate analysis from selected tile.
5. Selected Tile "Cancel" is inert; only the map's Close exits capture mode.
6. Selesious Generate Map fails with a generic "I could not get what I needed" after building a complete, correct configuration, and the card then loses its action buttons.
7. Selesious offers 80 m and 60 m granularity that the Free plan cannot use.
8. Tile selection needs two clicks before Generate Map enables, with no message.
9. Escape with the date picker open closes the whole Temperature Mapping panel and loses the drawn area.
10. Polygon corner drags can convert a rectangle into a triangle.
11. Task Progress drawer overlaps and clips the create panel at 1504x764.
12. Create panel resets after generation; no repeat or duplicate with the same settings.
13. No timezone anywhere for the selected hour.
14. "Size Estimate" promises an estimated credit cost and never shows one.
15. "How it works?" videos do not render.
16. Legend rescales per hour during playback, so colour does not mean a fixed temperature across a series.
17. Usage is measured in heatmaps per day for maps but in credits per month for reports.
18. Geocoder resolves only US places, and out-of-state addresses fail with a hard error rather than a coverage explanation.
## What a first-time user would get wrong
They would type their own city, get nothing, assume the product is broken, and leave. If they persisted they would draw a rectangle, fail to notice the tile needed a second click, press Escape at the wrong moment and lose the polygon, generate a map, and conclude that Austin is uniformly 97.4 F. Nothing in the interface corrects that conclusion.
## Engineer's judgement
- Is the resolution believable? Not as delivered on my map. 100 m tiles over 2.81 km2 of central Austin at 3 pm produced a single value. Either the model collapsed to a constant, the tiles were served without their values, or the aggregation dropped the distribution. All three are bugs, and none of them surfaced as an error. The demo map proves the renderer can carry a gradient, so I suspect the generated-map path, not the model, is at fault.
- Is uncertainty exposed? The intent is there (a seven-tier accuracy index, an explicit "most ideal scenario" tier) but no tier was computed for my map and two of its fields were blank. That is worse than omitting the panel, because it looks like a verdict and carries none.
- Can I reproduce an earlier result? Not from the UI. There is no rerun, no duplicate, no shareable configuration, and the panel wipes itself after each generation. The heatmap ID and metadata are the only durable handle, which suggests a backend that already stores everything needed for a "rerun with these settings" button.
## What I would fix first, in order
1. Never render a heatmap whose min equals max without an explicit "uniform / no variation detected" state, and fail loudly if tile values are missing.
2. Make Generate Statistics and Generate analysis from selected tile either work or be visibly disabled.
3. Populate the Accuracy tier, or remove the panel until it is computed.
4. Add "rerun with the same settings" and a shareable configuration to every heatmap.
5. Fix Selesious's Generate Map path and stop offering plan-gated options.
6. Pin the legend across a time series.
7. Show the timezone, always.
8. Tell users on the map screen that coverage is one state and which one.
## Coverage gaps, stated honestly
I did not generate a second heatmap to exercise Range of Hours, Single Day or Range of Days end to end, because Selesious's generate path failed and the manual flow would have meant redrawing the area. I did not reach the 12-hour forecast, segmentation, Heat Intelligence export, Map Comparison or Monitor Configuration, all of which are gated above Free. I did not complete a street-view walkthrough. I did not review Settings, Feature Updates or Feedback in depth. Everything above about those areas is about gating and copy, not about the quality of the analysis behind them.
## Second pass: could the flat heatmap be reproduced on demand?
I tried to build a fresh Single Day map over central Austin so the flat output could be checked against a second run. I could not get a second map generated: the create panel's own size handling blocked Generate Map on every attempt, and the failure mode changed as I went. So the min = max question is still open, and the reason it is open is itself worth fixing.
### What I tried, in order
1. Reloaded the map, opened Create heatmap, searched "Austin, Texas, United States", chose Polygon, dragged a box. A rectangle appeared, Size Estimate read **0.27 mi²**, and a red warning said **"Polygon is below 1 mi² size limit"**. So the polygon has a minimum as well as a maximum.
2. Dragged a much larger rectangle (about 2.5× the linear size). The rectangle on the map grew; the Size Estimate still read **0.27 mi² / 2.08 mi perimeter**. A new toast appeared: "Polygon edges cannot intersect, Please try again."
3. Clicked Start Over, redrew. Estimate unchanged at 0.27 mi².
4. Reloaded the page, reopened the panel, redrew. Estimate unchanged at 0.27 mi².
5. Switched to Circle and dragged: the estimate recalculated to **0.21 mi²**. Dragged a second, larger circle: estimate stayed at 0.21 mi².
6. Toggled Polygon → Circle: it recalculated once more (**0.85 mi²** for the circle then on screen), and not again after further drags.
7. Set Time frame = Single day, picked a date from the calendar, clicked the 100 × 100 m granularity tile again (the known "looks selected but is unset" trap). **Generate Map stayed disabled with no message** on every attempt.
The pattern: the Size Estimate is computed once per shape tool and does not follow the shape you then draw, drag or replace. Because both the size-limit warning and the Generate Map button read that number, once the first shape of a session lands outside the allowed range (mine landed below it), every later redraw is judged against the stale figure. That also explains the 69.47 mi² lock in the first pass, where the first shape was above the maximum.
### What this means for the min = max defect
Still not reproduced on a second map, so I am not calling it. One useful signal did come out of it: the demo Texas Single Day map renders a real gradient with 12 classes, so the render path is capable of a gradient. A flat map with a single legend class is therefore more likely a data or metadata problem for that area-hour than a styling one. Treat that as a hypothesis, not a finding.
### Free-plan ceilings confirmed this pass
- Polygon minimum is **1 mi²**. The panel states only the 10 km² maximum, and the minimum only surfaces after you draw.
- Maximum stays 10 km² (3.86 mi²); a 69.47 mi² shape is rejected.
- **Single month is selectable now**, after being greyed out in the first pass. Time-frame enablement is not stable between sessions.
- One heatmap consumed today, none generated this pass. Meter unchanged at 1/30.
### Street View works
From a coordinate popover, Street View opens a full-panel Google panorama at the clicked point (I got 6918 Providence Ave, Austin), with a close button and a "View on Google Maps" link. It is a plain embedded panorama: no temperature readout, no tile overlay, nothing linking back to the selected tile. Fine for orienting a site, no help in reading a heatmap.
### 12-hour forecast: not reachable on Free
I walked every menu a Free account can open. Analytics holds Environmental Parameters, Time Of Measure, Exceedance, Persistence, Time Series and Distribution. Segmentation holds Satellite View Segmentation and Street View Segmentation. Heat Intelligence holds Create a new report plus a disabled Previous report(s). Map Comparison holds Create a comparison plus a disabled Previous comparison(s). Nothing is labelled forecast, hourly or 12-hour, and the only near-future-looking surfaces (Time Series, Persistence) sit behind the padlocked analytics. As a Free user there is no forecast product to reach. Distribution is a chart I had not noted in the first review.
### Selesious, second attempt
It accepted "create a single day temperature heatmap for downtown Austin for 2026-12-19", asked for granularity, then built a correct "Ready to generate" card: Single day, 2026-12-19, 12:00 AM–11:00 PM, 100 × 100 m, Temperature Map. Pressing Generate Map returned **"Not available on your account — That isn't available on your account right now. To have it turned on, contact support@fortyguard.com."** Different message from the first pass ("I could not get what I needed for that"), and more honest, but it still hands a Free user a support address instead of saying which plan includes Single Day maps. It also never drew the shape on the map, so the card and the map disagreed.
### Defect list changes
New:
- **D11 (High) Size Estimate does not update after the first shape.** Open Create heatmap, choose Polygon, drag a box, note Area, then drag a much larger box. Area and Perimeter keep the first shape's values, and the size-limit warning follows the stale number. Circle behaves the same from its second drag on. Start Over and a page reload do not clear it.
- **D12 (High) The polygon minimum (1 mi²) is enforced but never stated.** Only the maximum is explained, and only after the shape is drawn does the user learn the lower bound exists.
- **D13 (Medium) Redrawing a polygon raises "Polygon edges cannot intersect"** on a plain rectangle with no crossing edges.
- **D14 (Medium) The size-limit warning still says "Polygon" after switching to Circle.**
- **D15 (Medium) Single month is selectable now, greyed in the first pass.** Time-frame enablement is not stable between sessions.
- **D16 (Medium) The Selesious refusal points at support@ instead of the plan requirement**, and the shape it promises to map is never drawn on the map.
Unchanged from the first review: the flat render (one legend class, 97.45–97.45 °F, Metadata min = max = 97.4 °F), the granularity tile that looks selected but is not, Escape closing the whole panel from the date picker, the missing timezone on the chosen hour, the promised credit-cost estimate that never appears, and the "How it works?" videos that do not render.
### What I would fix first, updated order
1. Make the Size Estimate recompute on every redraw and state the minimum next to the maximum. Right now a user can be locked out of the core action by their first drag.
2. Fix whatever makes a single tile-hour come back with min = max. The demo map proves the renderer can draw a gradient, so this is data or metadata, not styling.
3. Say which plan includes which feature instead of routing users to support@.
4. Make granularity and time-frame selection honest: show the chosen value, and say why Generate Map is disabled when it is.
