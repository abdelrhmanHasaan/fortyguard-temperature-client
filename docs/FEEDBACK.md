# FortyGuard Intern — Abdelrahman Hassan

**Free plan evaluation of the Temperature Dashboard, the Temperature API and the Temperature MCP · 18 December 2026**

## Summary

I evaluated FortyGuard's three products for the Machine Learning Engineer Internship: the Temperature Dashboard, the Temperature API, and the Temperature MCP. I worked on the Free plan the internship programme issued me, over about three and a half hours of hands-on use, and I read every page of their public documentation and marketing alongside it.

The engineering underneath is real. The dashboard looks like a serious product, Selesious is the best-designed surface in the whole suite, the API documentation is better than most startups', and the credit model is honest about what a request costs. I would not have spent this long on it otherwise.

But the Free plan does not deliver what FortyGuard's own material says it delivers. That gap, not any single bug, is my main finding. Their signup page promises "full Premium access"; the key email says Free plan. Their pricing page says every plan includes "a 12 hour forecast" and "the full analytics set"; on Free there is no forecast surface at all and every one of those five analytics is padlocked or inert. Their docs list four heatmap analytics as an optional field on one endpoint; the dashboard sells three of them as paid add-ons. And the one map I managed to generate came back flat: minimum equal to maximum, one legend class, 97.45 to 97.45 °F.

Around the dashboard work I tested the MCP as well, and it is the surface that finally answers the plan question, in the least reassuring way possible: its own balance tool reports `plan_type: premium`, bills a heatmap at the Premium price, and funds the key with the Basic allowance, while the email that delivered the key says Free plan. Three surfaces, three answers, one account.

So the honest one-line verdict: a good product, presented inconsistently, with a Free tier that hides the parts worth evaluating and breaks in the parts it shows.

## What I was asked to do, and how I did it

The brief was to get a free key, explore all three products, and send feedback in my own words in 45 to 90 minutes. I spent longer because the dashboard kept failing in ways that took time to characterise properly.

My setup, so anyone can check my claims:

- Account **Gabry** (acc#tXvtzhXipt), **Free** plan, subscribed state **Texas**.
- Chrome desktop, **1504×764** viewport.
- Tested **18 December 2026**, roughly **13:00 to 15:45 EET**.
- One heatmap generated: **Austin, Texas, 23 Sep 2026, 15:00 to 15:59**, 100 m × 100 m, area **1.09 mi² (2.81 km²)**, perimeter **4.16 mi**, Heatmap ID `3d55712d-9f42-5e49-ad04-3ce579890128`.
- Everything else was either the built-in Demo Heatmap (Texas, Single Day) or Selesious.
- The MCP, over plain HTTP at `https://tos-mcp.app.fortyguard.com/mcp` with the same key: 20 requests, 13,520 credits, every tool exercised except the expensive ones.

I also wrote a small Python client against the API and a dry-run harness that builds every request body without sending it, so my API comments below come from the published contract rather than from guesswork. That client and the harness are in this repository.

The repository also carries a small Tkinter reader I built so this evaluation can be browsed instead of scrolled: `python -m gui`. It holds no key and imports no HTTP client, and the only child processes it starts are the test runner and the API self-test in `--dry-run` mode, so it cannot send a request. Its four tabs are the overview, the full defect list, the published credit cost per endpoint, and the test run.

![The reader's Overview tab](images/01-gui-overview.png)

*The Overview tab: the defect counts, the plan, and the headline findings in one window.*

![The reader's Defects tab](images/02-gui-defects-table.png)

*The Defects tab: the full table, with a row selected and its detail underneath.*

![The reader's API tab after a dry run](images/03-gui-api-dry-run.png)

*The API tab after a dry run: published cost per request, and the request bodies the harness built without sending.*

## What their own material says vs what the Free plan actually gives you

This is the section I would want if I were them. Every row is their claim, the page it is on, and what I actually got. I checked these on 18 December 2026.

| Their claim | Where it says it | What Free actually gave me |
| --- | --- | --- |
| "we'll create a free key with full Premium access at no cost" | `docs-api.fortyguard.com/docs/generate-free-key` | The welcome email from support@fortyguard.com says "Your access is on the Free plan (no billing required)". No Premium. |
| "a 12 hour forecast" on every plan | `fortyguard.com/api-pricing` | No surface anywhere in the Free dashboard is labelled forecast, hourly or 12-hour. I walked every menu. |
| "the full analytics set (time of measure, exceedance, persistence, time series, distribution)" on every plan | `fortyguard.com/api-pricing` | All five are behind padlocks in Analytics, and the Statistics tab that would show them is a dead button. |
| Heat Intelligence reports available on Basic | Dashboard paywall modal, "Available on Basic, Pro, Team" | The pricing page marks Heat Intelligence as not included on Basic, and the API docs list it as API Premium only. Three surfaces, three answers. |
| "Pick any US city and explore from there" | Internship invitation email, 14 Dec 2026 | The dashboard is limited to my account's single subscribed state. Phoenix raised "Location is outside your subscribed state"; Cairo, Zamalek and New Cairo all failed to resolve. |
| Granularity 20, 60, 80 or 100 m | `docs-api.fortyguard.com/docs/create-heatmap` | 100 m only. 80 m and 60 m are greyed. 20 m does not appear in the manual panel at all, not even greyed. |
| "Map Statistics — Full access" on every API plan including Basic | `docs-api.fortyguard.com/docs/limitations` | "Generate Statistics" is enabled, clickable, and does nothing. The one feature every plan is promised is the one that is broken. |
| `analytic_type`: tcm, time_of_measure, exceedance, persistence | `docs-api.fortyguard.com/docs/create-heatmap` | Three of those four are sold as separate padlocked analytics in the dashboard. Through the API they are one optional field on a heatmap request. |
| Street View Segmentation returning segmentation masks and thermal characteristics | `docs-api.fortyguard.com/docs/street-view-segmentation` | The dashboard's Street View is a plain embedded Google panorama: no segmentation, no mask, no temperature, no link back to the tile. |
| Selesious helps you "generate heatmaps and compare places and time periods" | Their Selesious post, 13 Nov 2026 | Selesious built a correct configuration card twice and then failed to generate the map both times. Map Comparison is padlocked. |
| "Find the Coolest Route" | Their routing post, 23 Nov 2026 | Present in the rail and disabled on Free. |
| A QGIS plugin giving temperature, exceedance, persistence or peak temperature time at 60 to 100 m, on "any FortyGuard API plan" | `docs-api.fortyguard.com/docs/qgis-integration` | Not mentioned anywhere in the dashboard. A Free user would never know it exists. |

Two of those rows are worse than a mismatch, because they contradict each other on the same site. The pricing page carries **two incompatible plan tables**: one lists BASIC at 10,000 credits a month, the other lists BASIC at 1,000,000 credits a month for $79. That is a factor of 100 on one page. And Heat Intelligence is included on Basic in the dashboard's own upgrade modal while the pricing page marks Basic as not having it.

There is also no Free row anywhere on the pricing page, and no published credit allowance for the Free API plan. Every paid plan's monthly credits are stated; the free one's are not. I could not work out what my own budget was.

## What worked

I want to be specific about this, because most of the document is criticism.

- **The map itself.** Pan, zoom, basemap switching, the polygon and circle tools, and the coordinate popover all feel solid. Satellite imagery loads fast and looks right.
- **Map Controls.** Continuous versus Classed, Equal Class (Quantile), a class count stepper, Sequential / Diverging / Cyclic, a colour ramp picker, a legend with an F/C toggle and per-class checkboxes, and layer opacity. This is the right set of primitives and it is laid out well. On a map with real variation it would be excellent.
- **Selesious's intent parsing.** I asked "What is the hottest hour in Austin tomorrow?" in plain language. It recognised that Austin is bigger than one heatmap ("covers up to 3.9 mi²"), drew a resizable circle centred on the city, asked exactly one focused question about detail level with three honest plain-language options, and summarised what it already had. It inferred tomorrow's date correctly. That is a genuinely good translation of intent into a configured analysis, and it is the best thing in the suite.
- **The metadata panel.** Name, ID, city, type, date created, time frame, start and end date, start and end time, granularity, area, perimeter, min and max, all in one place. This is the panel I would copy into a ticket, and it is what a support engineer needs.
- **The usage meter.** "Heatmap Usage Today 1 / 30", remaining, daily limit, "3.3% of daily limit used". Clear and honest about what I had left.

  ![The usage meter](images/04-usage-meter.png)

  *Profile, Usage: one heatmap created today, 29 remaining of a 30-a-day limit, 3.3% of the daily limit used.*
- **Time-stepping playback.** On the demo Single Day map the slider, previous/play/next, and a live "Heatmap Time: 00:00 to 00:59" label all work. The mechanism is sound.
- **The API documentation.** Six endpoints, a plan badge on each, a credit cost line on each, request and response schemas, error-code table, and worked Python. The Known Limitations page is unusually frank about what the product does not do. I have read a lot of worse API docs.
- **The credit model.** Charging only on Completed, and making Failed free, is the right call and it is stated clearly.
- **The Accuracy index as a concept.** A seven-tier confidence scale from "most ideal scenario" downwards is exactly the disclosure a technical buyer wants. The concept is right; only the implementation is empty.

## The defects

Thirty-eight defects on the dashboard and the plan surface, ordered by severity. "What it should have done" is my expectation as a first-time user, not a spec. The eight MCP defects have their own table further down, numbered M01 to M08, because they come from a different surface.

| ID | Severity | Area | What it was | What happened | How to reproduce | What it should have done |
| --- | --- | --- | --- | --- | --- | --- |
| D01 | Critical | Heatmap render | Generated heatmap is flat: min equals max | Metadata reported Minimum 97.4 F and Maximum 97.4 F, the legend had exactly one class "97.45 - 97.45 F", and the map was one flat colour inside the polygon. No spatial information, no distribution, no warning. | Generate any Single Hour map at 100 m, open Heatmap Information, read Metadata | Either a real distribution, or an explicit "uniform / no variation detected" state. A single-value map presented as a heatmap is indistinguishable from missing data. |
| D02 | Critical | Statistics | Generate Statistics is enabled and inert | Button is enabled (checked the DOM: `disabled === false`). Clicking it produced no spinner, no panel, no error, for over 20 seconds, via both a real mouse click and a scripted click. | Open a completed heatmap, Heatmap Information, Statistics, click Generate Statistics, wait | Either statistics, or a visibly disabled button with a reason. Statistics is the first tab a technical buyer opens. |
| D03 | High | Accuracy | No tier computed, two fields blank, tier 1 highlighted anyway | The Heatmap details box showed Heatmap Name and Time frame, with Time Range and Temperature Range both blank. No tier was assigned to my map. Tier 1 was highlighted green in the table, reading as a default rather than a verdict. | Heatmap Information, Accuracy | Populate the tier and both ranges, or remove the panel until it can be computed. A highlighted row that was never computed is worse than showing nothing. |
| D04 | High | Environmental Parameters | "Generate analysis from selected tile" is inert | No spinner, no panel, no error, no gallery entry, after 12 seconds, tried three ways. | Tile popover, Actions, Capture Tile, click a tile, Generate analysis from selected tile | Generate the analysis, or be disabled with a reason. |
| D05 | Medium | Environmental Parameters | "Cancel" under Selected Tile is inert | The red Cancel button does nothing. The only exit from capture mode is the map's Close button; the Environmental Parameters rail icon cannot close the panel while capturing. | Tile popover, Actions, Capture Tile, click a tile, click Cancel | Cancel returns to the previous state. |
| D06 | High | Selesious | Generate Map fails after building a complete, correct card | "I could not get what I needed for that. If it was about an existing map, open one from your heatmap list first; if it was a new one, tell me the place or draw the area and ask me again." The circle was already drawn, the place already resolved, the settings complete. The card then lost its Edit and Generate Map buttons, so there was no retry and no way to change a field. | Open Selesious, ask "What is the hottest hour in Austin tomorrow?", pick 100 m, wait for Ready to generate, click Generate Map | Generate the map it just configured, or fail with a message that names the actual missing input and keeps the card editable. |
| D07 | Medium | Selesious | Offers granularity the plan cannot use | Selesious offered 80 m and 60 m as choices with no awareness that the account cannot select them. A user who picks one gets no warning it is paywalled. | Open Selesious, ask for a heatmap, choose 80 m or 60 m | Only offer options the account can use, or mark the gated ones and say which plan includes them. |
| D08 | High | Create heatmap | Granularity tile needs two clicks before Generate Map enables | A 100 × 100 m tile renders as selected but the value is not registered. Generate Map stays disabled with no message until the tile is clicked a second time. | Create heatmap, pick polygon, drag a rectangle, choose the smallest tile, click a tile once, look at Generate Map | One click selects, and Generate Map either enables or explains why it is disabled. |
| D09 | Medium | Create heatmap | Escape with the date picker open closes the whole panel and loses the drawn area | Pressing Escape closed the entire Temperature Mapping panel and discarded the polygon. | Create heatmap, open the date field, press Escape | Escape closes the date picker only. Destructive dismissal of a drawn area needs a confirmation. |
| D10 | Medium | Create heatmap | Polygon corner drag can convert a rectangle into a triangle | Dragging a corner can snap to a neighbouring vertex and drop a side. | Create heatmap, draw a rectangle, drag one corner across a neighbour | Corners move independently, or the invalid state is refused with a message. |
| D11 | Medium | Layout | Task Progress drawer overlaps the create panel | At 1504×764 the drawer covers the panel's lower controls, clipping Generate Map. I had to scroll inside a clipped container to reach it. | Create a heatmap at 1504×764 and watch the bottom-left while it processes | The drawer docks or the panel reflows. The primary action must never be covered. |
| D12 | High | Create heatmap | No rerun: the panel resets after every generation | After completion the create panel resets to area 0 and clears the time frame. There is no repeat, no duplicate, no shareable configuration. Reproducing my own map means redrawing the polygon. | Generate a heatmap, then try to run it again | A "rerun with these settings" action on every heatmap. The metadata already stores everything needed. |
| D13 | High | Time handling | No timezone anywhere for the selected hour | "23 Sep 2026, 3:00 PM" could be Austin local, account local, or UTC, and those differ by a lot at the hottest part of the day. Nothing in the flow or the result says which. | Create a Single Hour heatmap, look for a timezone on the create panel and in Metadata | State the timezone next to the hour, everywhere the hour appears. The API docs already define the rule (UTC for existing resolutions, AOI timezone at 20 m); the dashboard just never surfaces it. |
| D14 | Medium | Create heatmap | "Size Estimate" never shows the promised credit cost | The step promises an estimated credit cost and shows nothing. | Create heatmap, draw an area, read the Size Estimate step | Show the estimated credits, and use the same unit as the usage meter. |
| D15 | Low | Help | "How it works?" videos never render | Blank frame on every panel that has one. | Open any panel with a "How it works?" link | Play, or be replaced with text. |
| D16 | High | Map controls | Legend rescales when the time axis changes | On the demo map the legend rescales whenever the time axis changes, so colours do not mean a fixed temperature across a series and comparing hours by colour is misleading. Two passes on 18 Dec. First pass: the classes ran 53.2 to 60.58 F at 00:00 and 55.61 to 64.05 F at 01:00. Second pass: the block jumped to 64.05 to 92.46 F the moment Time Series Simulation was switched on, then held unchanged between 00:00 and 01:00. The exact ranges were not stable between sessions, which is itself part of the finding. | Open Demo Heatmap Texas, enable Time Series Simulation, step through the hours, compare the legend | Pin the ramp across the series, or offer pinning. For a product whose pitch is reading heat patterns this is a correctness issue, not a preference. |
| D17 | Medium | Usage | Two incompatible unit systems for usage | Heatmaps are counted per day (1/30) while Heat Intelligence is described in credits per month. Neither is explained, and the Size Estimate that was supposed to bridge them shows nothing. | Profile, Usage; then any Heat Intelligence paywall modal | One unit, explained once. |
| D18 | Medium | Geocoder | US-only geocoder with a hard failure and no coverage explanation | "Go to..." resolved Cairo to Cairo Illinois / Georgia / New York, Zamalek to streets in Idaho, and New Cairo to nothing. Phoenix raised "Location is outside your subscribed state". | Type any non-US place in "Go to...", then type a US city outside your state | Say the coverage is the US, and say which state the account is subscribed to, before the user draws anything. |
| D19 | High | Create heatmap | Size Estimate freezes after the first shape, which can lock Generate Map | The estimate is computed once per shape tool and does not follow what you then draw. Rectangle grew, Area stayed 0.27 mi². Circle redrew, Area stayed 0.21 mi². Because both the size warning and Generate Map read that number, once the first shape lands outside the allowed range every later redraw is judged against the stale figure. Generate Map stayed disabled with no message on every attempt. Start Over and a page reload did not clear it. | Create heatmap, Polygon, drag a box, note Area, drag a much larger box, compare Area | Recompute the estimate on every drag and on every shape replacement. This is the defect that stops a user reaching the core action. |
| D20 | High | Create heatmap | Polygon minimum of 1 mi² is enforced but never stated | Only the maximum is explained. A rectangle of 0.27 mi² raised "Polygon is below 1 mi² size limit", which is how I learned a lower bound existed. | Create heatmap, Polygon, drag a small box, read the red warning | State the minimum next to the maximum before the user draws. |
| D21 | Medium | Create heatmap | "Polygon edges cannot intersect" on a plain rectangle | A rectangle with no crossing edges raised the error on redraw. | Create heatmap, Polygon, draw a rectangle, drag it larger | Only raise this when edges actually cross. |
| D22 | Low | Create heatmap | Size warning still says "Polygon" after switching to Circle | The warning text does not follow the active shape tool. | Draw a polygon, switch to Circle, read the warning | Name the active shape. |
| D23 | Medium | Time frames | Time-frame enablement is not stable between sessions | Single month was greyed out in the first pass and selectable in the second, with no change to the account. | Open Create heatmap on two different sessions and compare which time frames are enabled | Enablement should depend on the plan, not on the session. |
| D24 | High | Selesious | Refusal routes a Free user to support@ instead of naming the plan, and never draws the promised shape | Second attempt returned "Not available on your account — That isn't available on your account right now. To have it turned on, contact support@fortyguard.com." A different message from the first attempt, and more honest, but it hands a Free user a support address instead of saying which plan includes Single Day maps. The card also never drew its shape on the map, so the card and the map disagreed. | Open Selesious, ask for "a single day temperature heatmap for downtown Austin for 2026-12-19", accept the card, click Generate Map | Name the plan that includes the feature, and keep the card and the map in agreement. |
| D25 | Medium | Street View | Street View is a plain Google panorama, not the documented segmentation product | It opens a full-panel Google panorama at the clicked point (I got 6918 Providence Ave, Austin) with a close button and a "View on Google Maps" link. No temperature readout, no tile overlay, nothing linking back to the selected tile. The API's Street View Segmentation endpoint returns class masks and thermal characteristics for 8,600 credits. | Tile popover, open Street View, look for any temperature or segmentation layer | If the label says Street View, say it is imagery for orientation. The segmentation product is a different thing and should not share the name. |
| D26 | Medium | Onboarding | The account does not say whose it is | The profile card shows display name "Gabry" and Account ID acc#tXvtzhXipt with no email visible, only fields labelled Name, Email, Organization Name, Phone Number, Job Title, Subscribed State. | Open the profile card | Show the signed-in email. A first-time user cannot tell whose account this is. |
| D27 | High | Plan entitlement | The signup page promises Premium and the email delivers Free | The free-key page says "we'll create a free key with full Premium access at no cost" and "We'll generate a free API key with full Premium access". The welcome email says "Your access is on the Free plan (no billing required)". | Compare `docs-api.fortyguard.com/docs/generate-free-key` with the welcome email of 18 Dec 2026 | Say the same thing in both places. An evaluator who is told Premium and given Free will test against the wrong expectations and report the gap as a defect, which is what I am doing. |
| D28 | High | Coverage | The brief says any US city, the account allows one state | The invitation email says the products cover US locations and to "pick any US city". The dashboard rejects everything outside my subscribed state of Texas. | Sign in on Free, try any city outside the subscribed state | Say on the map screen, before the first draw, that the account is limited to one state and which one. |
| D29 | High | Marketing | "12 hour forecast" is claimed on every plan and unreachable on Free | No surface in the Free dashboard is labelled forecast, hourly or 12-hour. The only near-future-looking surfaces (Time Series, Persistence) sit behind padlocked analytics. Their technology page separately claims forecast coverage "up to 2 weeks", and the API docs say "No forecast coverage is guaranteed". Four statements, none of them matching what I could reach. | Sign in on Free, open every menu, look for a forecast | Either expose the forecast on Free, or stop claiming it is on every plan. |
| D30 | High | Marketing | "The full analytics set" is claimed on every plan and padlocked on Free | Time Of Measure, Exceedance, Persistence, Time Series and Distribution are all behind padlocks. The pricing page says every plan includes them. | Sign in on Free, open Analytics, click any item | Align the pricing page with the padlocks. As written, the pricing page describes a product I was not given. |
| D31 | Medium | Plan gating | Heat Intelligence is gated three different ways | Dashboard paywall: "Available on Basic, Pro, Team". Pricing page: not included on Basic, included on Pro and Team. API docs: "Available in API Premium". | Compare the dashboard modal with `fortyguard.com/api-pricing` and `docs-api.fortyguard.com/docs/heat-intelligence` | One answer. A buyer comparing surfaces will assume the cheapest reading is the real one. |
| D32 | Medium | Pricing page | Two incompatible plan tables on one page | One table lists BASIC at 10,000 credits a month, PRO 60,000, TEAM 300,000. The "Complete Features List" lower down lists BASIC at 1,000,000 credits a month for $79 and PRO at 5,000,000 for $289. That is a factor of 100 on the same page. | Read `fortyguard.com/api-pricing` top to bottom | One table. This is the page a buyer makes a purchasing decision from. |
| D33 | Medium | Plan naming | Three plan vocabularies | The dashboard sells Free, Basic, Pro, Team. The API sells API Basic, API Premium, API Startup. The dashboard's upgrade modals mix the two ("Available on Pro, Team" next to an API product). | Compare the dashboard rail, the upgrade modals and the API docs | One vocabulary, or an explicit mapping table. |
| D34 | Medium | Docs | The 20 m plan gate is undocumented and 20 m is invisible in the dashboard | The Create Heatmap page accepts granularity 20, 60, 80 or 100 with no plan restriction stated. The pricing page says 20 m is Pro and Team only. The dashboard never shows 20 m at all, not even greyed, so the finest resolution the marketing implies is not visible as a possibility. | Compare `create-heatmap` with `api-pricing`; then open Create heatmap on Free | Document the gate on the endpoint page, and show the gated option in the dashboard with the plan that unlocks it. |
| D35 | Medium | Docs | The largest-area limit is stated four ways in two unit systems | API Basic "up to 10 mi²" (25.9 km²), pricing page Basic "25 km²", dashboard create panel maximum "10 km²" (3.86 mi²), and a 69.47 mi² shape rejected. The dashboard's own limit is 2.6 times smaller than the cheapest paid plan's, and "10 mi²" and "10 km²" look like the same number and are not. | Compare `docs/limitations`, `api-pricing`, and the create panel's size warning | One number, one unit, and say which surface enforces it. |
| D36 | Low | Docs | Release notes are stale | One entry, v1.0.0, dated 22 April 2026. It lists five POST endpoints and three filter types, and granularity 60, 80, 100. Since then the API has gained filter_type 4, the 20 m catalog, `result_delivery=links`, Temperature-Aware Routing, and the null-versus-(-999) change for missing values. The same entry says "two subscription plans" while Known Limitations lists three. | Read `docs-api.fortyguard.com/docs/release-notes` against the endpoint pages | An entry per change. Release notes are how integrators find out what moved. |
| D37 | Low | Docs | Heat Intelligence documents two temperature units in one request | `temperature` is "Temperature value in degrees Fahrenheit", and `date` is "Date for the supplied Celsius temperature in YYYY-MM-DD". One of those is wrong. | Read the Heat Intelligence required attributes | One unit per field, stated once. |
| D38 | Medium | Plan entitlement | The Free plan's credit allowance is published nowhere | Every paid plan's monthly credits are stated. The Free API plan's are not, and there is no Free row on the pricing page. The dashboard meter counts 30 heatmaps a day. A Free user cannot compute their own budget, and any client has to guess a daily limit. | Look for a Free row on `fortyguard.com/api-pricing` and for a Free allowance in `docs/limitations` | Publish the Free allowance and the Free daily limit. |

### Screenshots

One image per defect a screenshot can carry, in the same order as the table. Each caption says where to look.

#### D06 — Generate Map fails after building a complete, correct card

![Selesious card complete, then refused](images/05-d06-selesious-card-then-refusal.png)

*The card is complete and reads "Ready to generate", the refusal sits underneath it, and the card has lost its Edit and Generate Map buttons.*

#### D16 — Legend rescales when the time axis changes

![Demo map legend before playback](images/06-d16-legend-classes-before-playback.png)

*Map Controls on the demo map before playback: 12 quantile classes on the Spectral ramp, with the four classes shown running 53.2 to 60.58 F.*

![Demo map legend with the simulation at 01:00](images/07-d16-legend-classes-at-01h.png)

*The same panel with Time Series Simulation at 01:00 to 01:59: the block now runs 64.05 to 92.46 F, so the same colour no longer means the same temperature as in the image above.*

#### D20 — Polygon minimum of 1 mi² is enforced but never stated

![0.27 mi² polygon refused](images/08-d20-polygon-below-minimum.png)

*Area reads 0.27 mi², the panel says "Polygon is below 1 mi² size limit", and a toast names a minimum the panel never states before you draw.*

#### D21 — "Polygon edges cannot intersect" on a plain rectangle

![Rectangle raising edges-intersect](images/09-d21-edges-cannot-intersect.png)

*The same four-sided rectangle on a redraw, raising "Polygon edges cannot intersect, Please try again" with no edges crossing.*

#### D25 — Street View is a plain Google panorama

![Street View panorama](images/10-d25-streetview-plain-panorama.png)

*Street View at 6918 Providence Ave: a plain Google panorama with a close button and a "View on Google Maps" link, no temperature, no mask, nothing linking back to the tile; a grey patch covers the middle of the frame.*

#### D34 — The 20 m plan gate is undocumented and 20 m is invisible

![Granularity 100 m only](images/11-d34-granularity-100m-only.png)

*Granularity on Free: 100 × 100 m selected, 80 × 80 m and 60 × 60 m greyed with no stated reason, and 20 m absent from the list entirely.*

## The flat heatmap, in detail

This is the finding everything else hangs on, so it gets its own section.

My map: Austin, 23 Sep 2026, 15:00 to 15:59, 100 m, 2.81 km². Metadata: **Minimum 97.4 F, Maximum 97.4 F**. Legend: exactly one class, **"97.45 - 97.45 F"**. The rendered map is a single flat colour inside the polygon.

A heatmap whose minimum equals its maximum is not a heatmap. It is a filled polygon. Over 2.81 km² of central Austin at 3 pm, a uniform 97.4 F is not physically plausible, and nothing in the interface suggests anything went wrong. A user would reasonably conclude the area is uniformly 97.4 F, which is the one conclusion the product should never let them reach silently.

The built-in Demo Heatmap (Texas, Single Day) renders a rich circular gradient over Houston with 12 classes from 53.2 to 60.58 F. So the rendering pipeline can carry a gradient. My generated map did not.

I tried to reproduce it on a second map and could not, because the create panel's size handling blocked Generate Map on every attempt (D19). So I am not calling the cause. What I can say is that the API's own contract for a completed heatmap includes `stats_data` with `Minimum`, `Maximum`, `Mean`, `Standard_deviation`, `Overall_temperature_distribution`, `Normal_temperature_distribution` and `Temperature_frequency`. The documented contract guarantees a distribution. A dashboard that shows a single value is therefore either reading a different code path or dropping the distribution on the way to the legend, and in either case the result contradicts the API it is built on.

Also worth fixing while someone is in there: the number drifts. Metadata says 97.4, the legend says 97.45, the tile popover says 97.45. Small, but it is the kind of inconsistency that makes a reviewer distrust the whole pipeline.

## The plan contradiction, in detail

I want to be precise here, because it changes how everything else should be read.

The internship email says the key and the dashboard details will be emailed. They were, in one message from support@fortyguard.com on 18 December. That message says:

- "Your access is on the Free plan (no billing required)."
- "If you need more usage or production support, you'll need to purchase a plan."
- "We've unlocked complimentary access to our visual Dashboard for you."

The page the internship email links to, `docs-api.fortyguard.com/docs/generate-free-key`, says:

- "Signing up for the FortyGuard Internship Program? Enter your email below and we'll create a free key with full Premium access at no cost"
- "We'll generate a free API key with full Premium access and email it to this address."

Those are not the same offer. On Premium a heatmap is 4,220 credits and includes Satellite Segmentation, Street View Segmentation, Heat Intelligence and Temperature-Aware Routing. On Basic it is 3,500 and includes none of those. On a Free plan that is documented nowhere, I do not know which. I could find out by calling the credits-usage endpoint with my key, but that is the one thing I did not do, because I was not going to send a live request while writing this up.

The practical consequence: I could not tell whether a refusal in the dashboard was a bug or a plan gate, and neither could the software. That ambiguity runs through the whole evaluation, and it is why I have listed the plan question as a defect rather than as a footnote.

## The MCP, tested end to end

The MCP is the third product in the invitation, and in my first pass I had not touched it. So after the dashboard work I tested it properly on the same Free key, over plain HTTP, with the standard library: `initialize`, then `tools/list`, then real calls to the cheap tools, then the failure modes a client actually has to handle. Twenty requests in total.

I am going to be specific about all of it, because the MCP is the surface a technical evaluator would drive from inside an agent, and the way it handles sessions and errors decides whether that is pleasant or painful.

### How I tested it

- Endpoint `https://tos-mcp.app.fortyguard.com/mcp`, `Authorization: Bearer <key>` on every request.
- Plain HTTP with `requests`, no MCP client library, so I could see exactly what came back on the wire.
- Real calls only to the tools that are cheap: `credit_balance`, `env_params`, `heatmap`, `heatmap_read`, `temperature_routing`.
- 20 requests in total. Everything I sent worked at least once, and nothing I tried produced a 5xx.
- Cost: **13,520 credits**, **1.35%** of the balance.

### The server and the protocol

The server header reads **FortyGuard v4.0.11**, running FastMCP behind envoy.

- I asked for protocol version `2025-06-18` and got `2025-06-18` back. It echoes any version it knows.
- I asked for a future version and got `2025-11-25`, so that is its ceiling.
- **There is no session.** No `Mcp-Session-Id` header came back on any response. `tools/list` answers without `initialize` having been sent first, and an invented session id is accepted without complaint. Any client that follows the specification and waits for the session header before continuing will hang.

### The tools: eleven on the server, nine in the documentation

All nine documented tools are present. Two are not in the docs at all.

| Tool | In the docs | What it does |
| --- | --- | --- |
| `env_params`, `heatmap`, `heatmap_read`, `report`, `report_read`, `satellite`, `streetview`, `temperature_routing`, `temperature_routing_read` | yes | as documented |
| `credit_balance` | **no** | Returns the remaining credits and `plan_type`. Costs nothing, and it is the single most useful tool on the server. |
| `monitoring` | **no** | 14 operations, including creating, updating and deleting monitors. It carries `destructiveHint`. |

`heatmap` also accepts two parameters the documentation never mentions: `idempotency_key` and `notify_by_email`. The first is exactly what a client needs for safe retries, and there is no way to find it.

### What the calls returned

| Call | Arguments | Result | Time | Credits |
| --- | --- | --- | --- | --- |
| `credit_balance` | none | 1,000,000 credits, `plan_type: premium` | instant | 0 |
| `env_params` | a point in Phoenix, 24 hours | 7 parameters, 24 hourly values | 5.7 s | 2,900 |
| `heatmap` | a 0.5 km² polygon at 100 m | `processing`, then `Completed`; min 33.19, max 33.23, mean 33.21 | 2.6 s to accept, about 2 min 30 s to complete | 4,220 |
| `heatmap_read` | the activity above | the full result, statistics included | instant | 0 |
| `temperature_routing` | a 1 km route | two routes, Fastest and Coolest; 0.002 °C cooler for 0.12 minutes longer | about 2 s | as documented |

Two things in that table are worth a comment.

**The heatmap is fast to accept and slow to finish, and the MCP says nothing while it runs.** No progress, no `retry-after`, no estimate. You poll `heatmap_read` blind. REST behaves the same way, so this is inherited rather than new, but a tool called by an agent is where it hurts most.

**The routing result is honest and, at this scale, nearly pointless.** Coolest came out 0.002 °C below Fastest and 0.12 minutes longer. That is the correct answer to the question, and it also shows how thin a 1 km route's thermal signal is. Worth saying in the docs so nobody reads 0.002 °C as a recommendation.

### The error shapes, which is where it hurts

Four different behaviours for four different failures, and only one of them uses a status code.

1. **No `Authorization` header.** `401` with a **completely empty body**. Not JSON, not text. A client has nothing to show a user.
2. **A malformed token.** `401` with a normal OAuth error body: `invalid_token` and a description. This one is right.
3. **A missing required argument.** `200 OK`, with `isError: true` in the envelope and the real error inside a **JSON string that has to be parsed a second time**. Inside it, `error.field` names the offending field. The same shape comes back for a request outside coverage, where the code is `no_coverage` and the message says `OUT_OF_COVERAGE`.
4. **A tool that does not exist.** `200 OK`, with plain text rather than JSON.

So the only case that produces a real HTTP status is authentication. Everything else is 200 and you have to dig. A client that does `if response.status_code == 200: ok` will treat every tool error as success, which is the kind of bug that surfaces in production and not in testing.

### How it compares with the REST API

- **Credit prices match to the credit**: 2,900 for `env_params`, 4,220 for a Premium heatmap, 3,500 for Basic, and 0 for every read.
- **The US-only limit is enforced with the same message.**
- **The async pattern is the same**: submit, then read.
- **The one real difference is the error contract.** REST returns `400` for a bad request; the MCP returns `200` with `isError`.

So the MCP is a faithful wrapper of the API with a thinner error surface, plus two tools and two parameters that the documentation does not describe.

### What a client has to work around

Written as a list, because this is the part I would hand to whoever maintains the MCP.

- No session, so a spec-compliant client has to be told not to wait for one.
- Every response is `text/event-stream`, including single replies, and the framing is not consistent: sometimes `event: message` followed by `data:`, sometimes a bare `data:`. Both have to be handled.
- Errors arrive at three different depths: the HTTP status, `isError` in the envelope, and a JSON string inside the content that has to be parsed again.
- `401` with an empty body when the key is missing.
- No progress and no `retry-after` on the async tools, so polling is blind.
- `additionalProperties: false` is declared but not enforced. A client that validates against the schema before sending will drop `wait_for_completion`, which the docs tell it to send.

### The plan contradiction, now measurable

This is the part of the MCP work that changes the rest of the review. I could not settle the plan question from the dashboard, because the dashboard does not say. The MCP does.

- `credit_balance` returns `plan_type: "premium"`.
- The same call returns **1,000,000 credits**.
- A heatmap is billed at **4,220**, the Premium price, not the 3,500 Basic price.

So my key is named Free in the welcome email, priced as Premium by the server, and funded with the Basic allowance. Three answers from three surfaces, on the same account, on the same day. Whatever the intent, a user cannot tell what plan they are on, and neither can any client.

That is worth its own defect, and it is the one I would fix before the copy.

### The one that worries me most

`env_params` takes a temperature from the caller and uses it. I sent 35 °C for a point in Phoenix and it returned a heat index of **42.4 °C**. For the same area, the `heatmap` tool's own mean came back at **33.2 °C**.

I do not know what that 35 was meant to represent, and that is the problem. The tool accepted a number I supplied without saying what it was for, and then computed a derived index from it. Send a stale reading, a Fahrenheit value or a guess, and the tool will confidently inflate the result. Either the parameter should be filled from their own heatmap, or the description should say plainly that the caller owns the input and the output is only as good as it.

### What I deliberately did not spend

I did not call `report`, `satellite`, `streetview` or any of the `monitoring` operations. Together they are roughly 32,000 more credits, and I was not going to spend them uninvited. Everything I say about those four is about their schema and their documented behaviour, not their output.

### Would I use it over the REST API?

Yes, for one purpose: inside an agent. Turning heatmaps, environmental parameters and routing into tools a model can call is the right shape, and `credit_balance` is the tool I would reach for first on any product. For a production client I would stay on REST: the error contract is cleaner, the status codes are real, and there is no session-less streaming to work around.

### The MCP defects

Eight, numbered separately from the dashboard's, because they come from a different surface.

| ID | Severity | Area | What it was | What happened | How to reproduce | What it should have done |
| --- | --- | --- | --- | --- | --- | --- |
| M01 | Critical | MCP: plan | The plan contradiction is measurable, and it has three answers | `credit_balance` returns `plan_type: premium` with 1,000,000 credits, and heatmaps are billed at the Premium 4,220 rather than the Basic 3,500. The welcome email says Free plan, and 1,000,000 is the Basic allowance. | Call `credit_balance` with the key the internship programme issued | One plan name, one price and one allowance, from every surface that mentions it. |
| M02 | High | MCP: protocol | No session, so a spec-compliant client waits forever | No `Mcp-Session-Id` on any response, `tools/list` answers without `initialize`, and an invented session id is accepted. | Send `initialize` and look for the session header, then call `tools/list` without one | Either issue and require a session, or document that the server is stateless instead of advertising a session-based protocol. |
| M03 | High | MCP: errors | Every tool error is HTTP 200 with `isError`, and the message is a JSON string inside the content | A missing required argument returns 200 with `isError: true` and the real error double-encoded; `error.field` names the field. Out-of-coverage returns the same shape with `no_coverage`. | Call `heatmap` with no polygon, then for a point outside the US | A real status code, or at minimum a single-level error object. A client should not have to parse twice to learn what went wrong. |
| M04 | High | MCP: errors | `401` with a completely empty body | With no `Authorization` header the server returns 401 and nothing else. A malformed token, by contrast, returns a proper OAuth error body. | Call `tools/list` with no `Authorization` header | The same OAuth error body in both cases, so a client has something to show a user. |
| M05 | Medium | MCP: tools | Eleven tools on the server, nine in the documentation | `credit_balance` and `monitoring` are undocumented, and `monitoring` has 14 operations including create, update and delete, with `destructiveHint`. `heatmap` also takes `idempotency_key` and `notify_by_email`, neither documented. | Call `tools/list` and compare it with the MCP Available Tools page | Document every tool and every parameter, especially the destructive one and the idempotency one. |
| M06 | Medium | MCP: env_params | `env_params` trusts a caller-supplied temperature and inflates the result | I sent 35 °C for a Phoenix point and got a heat index of 42.4 °C, while the heatmap for the same area reported a mean of 33.2 °C. Nothing in the response flags the input. | Call `env_params` with a temperature that does not match the area | Say in the tool description that the caller owns the input, or fill it from the heatmap. A derived index from an unchecked input is a wrong answer with a confident face. |
| M07 | Medium | MCP: streaming | The framing is inconsistent | Every response, including a single reply, comes back as `text/event-stream`. Sometimes `event: message` then `data:`, sometimes a bare `data:`. | Send any request and inspect the raw body | One framing, or plain JSON when the reply is a single message. |
| M08 | Medium | MCP: async | No progress, no `retry-after`, and the schema is not enforced | The async tools return `processing` and then nothing until you poll. `additionalProperties: false` is declared but not enforced, so a client that validates against the schema drops `wait_for_completion`, which the docs tell it to send. | Submit a heatmap and poll `heatmap_read`, then send `wait_for_completion` from a schema-validating client | A status and a hint on the async tools, and either enforce the schema or stop declaring it. |

## Good parts, again, briefly

Because a fair review says what to keep:

- Selesious's question-to-configuration step. Keep it, fix the last mile.
- The Map Controls panel and its classed/continuous distinction.
- The metadata panel.
- The usage meter's honesty.
- The API documentation's plan badges and per-endpoint credit lines.
- Charging only on Completed.
- The Accuracy index as an idea.
- The MCP's `credit_balance` tool, which answers the one question the dashboard never does.
- The MCP's shape itself: environmental parameters, heatmaps and routing as tools a model can call is the right way to expose this product to an agent.
- The Demo Heatmap, as a reference for what output should look like.

## Coverage gaps, stated honestly

What I could not test, and why:

- **The MCP's expensive tools.** I tested `env_params`, `heatmap`, `heatmap_read` and `temperature_routing`. I did not spend the roughly 32,000 credits that `report`, `satellite`, `streetview` and the `monitoring` operations would have cost, so what I say about those four is about their schema and their documentation, not their output.
- **Range of Hours, Single Day and Range of Days end to end.** I did not generate a second heatmap through the manual flow, because D19 blocked it. So I have one data point, not a distribution of one.
- **The 12-hour forecast, segmentation, Heat Intelligence export, Map Comparison and Monitor Configuration.** All gated above Free. Everything I say about those areas is about gating and copy, not about the quality of the analysis behind them.
- **A full street-level walkthrough.** I opened Street View and stopped.
- **Settings, Feature Updates and Feedback.** Present in the rail, not reviewed in depth.
- **QGIS, ArcGIS Online and ArcGIS Pro integrations.** Documented, not installed.
- **The Free plan's actual API allowance.** Not published, and I did not spend a live request to find out.

I would rather state these than imply coverage I do not have.

## What I would fix first, in order

1. Make the Size Estimate recompute on every redraw and state the 1 mi² minimum next to the 10 km² maximum. Right now a user can be locked out of the core action by their first drag, with no message.
2. Never render a map whose minimum equals its maximum without an explicit "uniform / no variation detected" state, and fail loudly if tile values are missing.
3. Make Generate Statistics and Generate analysis from selected tile work, or make them visibly disabled. An enabled button that does nothing is the worst of the three options.
4. Make the plan story one story. Free-key page, welcome email, pricing page, dashboard modals and API docs should agree on what a plan includes, what it costs, and what its limits are. Right now they disagree with each other in at least six places.
5. Add "rerun with the same settings" and a shareable configuration to every heatmap.
6. Say the timezone next to every hour.
7. Tell users on the map screen that coverage is one state, and which one, before they draw.
8. Pin the legend across a time series.
9. Expose the gated options in the dashboard with the plan that unlocks them, instead of hiding 20 m entirely and greying 80 and 60 without explanation.
10. Make the MCP return real error codes. Every tool failure arrives as HTTP 200 with a double-encoded message, and a missing key arrives as a 401 with an empty body.
11. Document the two tools that exist and the two parameters that exist, and stop accepting a caller-supplied temperature in `env_params` without saying who owns it.

## One line to close

I came in expecting to find a small product with rough edges. I found a serious one with a presentation problem and a broken path through its most important screen. Fix the last mile on Selesious, make the statistics real, and make the plan story consistent, and the Free tier would be a genuinely good evaluation of a genuinely good product.

## Appendix: sources and facts

Everything below was read or observed on 18 December 2026.

- Internship invitation: `info@fortyguard.com`, 14 Dec 2026, 14:43:47 GMT.
- Free key and dashboard credentials: `support@fortyguard.com`, 18 Dec 2026, 01:30:25 -0800. These are the only two messages FortyGuard has ever sent to this address.
- Free-key page: `https://docs-api.fortyguard.com/docs/generate-free-key`
- Known Limitations: `https://docs-api.fortyguard.com/docs/limitations`
- Create Heatmap: `https://docs-api.fortyguard.com/docs/create-heatmap`
- Environmental Parameters: `https://docs-api.fortyguard.com/docs/environmental-parameters`
- Heat Intelligence: `https://docs-api.fortyguard.com/docs/heat-intelligence`
- Satellite View Segmentation: `https://docs-api.fortyguard.com/docs/satellite-view-segmentation`
- Street View Segmentation: `https://docs-api.fortyguard.com/docs/street-view-segmentation`
- Temperature-Aware Routing: `https://docs-api.fortyguard.com/docs/routing`
- Check Status: `https://docs-api.fortyguard.com/docs/check-status`
- Quickstart: `https://docs-api.fortyguard.com/docs/quickstart`
- Release Notes: `https://docs-api.fortyguard.com/docs/release-notes`
- QGIS Integration: `https://docs-api.fortyguard.com/docs/qgis-integration`
- MCP server: `https://tos-mcp.app.fortyguard.com/mcp`, server header FortyGuard v4.0.11, FastMCP behind envoy, protocol ceiling 2025-11-25.
- MCP Quickstart: `https://docs-api.fortyguard.com/docs/mcp-quickstart`
- MCP Available Tools: `https://docs-api.fortyguard.com/docs/mcp-tools`
- MCP Client Setup: `https://docs-api.fortyguard.com/docs/mcp-client-setup`
- Plans and Pricing: `https://www.fortyguard.com/api-pricing`
- Technology: `https://www.fortyguard.com/our-technology`
- Products: `https://www.fortyguard.com/products`
- News: `https://www.fortyguard.com/news`
- Selesious post: `https://www.fortyguard.com/post/meet-selesious-temperature-intelligence-starts-with-your-question`
- My heatmap: ID `3d55712d-9f42-5e49-ad04-3ce579890128`, Austin, 23 Sep 2026, 15:00-15:59, 100 m, 1.09 mi² (2.81 km²), perimeter 4.16 mi.
- Demo reference: Demo Heatmap - Texas, Single Day, 12 classes, 53.2 to 60.58 F at 00:00.
