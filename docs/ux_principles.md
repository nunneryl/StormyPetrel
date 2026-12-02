# UX principles

The rules every frontend change follows. Each frontend PR says, under a **UX principles**
heading, which of these apply and how the change meets them (or why one is knowingly broken).
The laws are the usual ones from interaction design; the rules below are what they mean on this
site.

## 1. Jakob's law: work the way other surf and weather sites do

People arrive having used other forecast sites. Match what they already know unless we have a
reason not to.

- A spot page reads top to bottom: name and rating, then current conditions, then the
  hour-by-hour forecast, then charts, buoys and tide.
- The forecast table runs left to right in time; hours, not days, are the columns' unit.
- Star ratings are five stars, left to right; the colours climb from grey (flat) through red,
  orange and yellow to green and teal (good) and purple (epic), as `lib/ratings.ts` sets them.
- Heights are a range in feet ("4-5ft"), swell is period and compass direction, wind is mph and
  an arrow pointing where it blows.
- Search sits in the header on every page; the logo goes home; the menu holds the same items on
  every page, in the same order.
- Links that leave the site open in a new tab and look like links.

## 2. Aesthetic-usability: polished, consistent, uncluttered

- One type scale, one spacing scale, the Tailwind tokens in `tailwind.config.js`; no one-off
  colours, sizes or shadows.
- Section headers are `SectionHeader` (small caps, letter-spaced); cards are the same rounded
  white card with a 1px `ink-600` border wherever a card appears.
- The same thing looks the same everywhere: a rating is always `StarRating`, a height always
  `fmtHeightRange` with its `HeightBasisMark`, a spot name always its shown name
  (`displaySpotName`).
- No decorative clutter: no icons that do not mean something, no borders around borders, no
  more than one accent colour in a block.

## 3. Cognitive load, Hick's law, Miller's law: few choices, short lists

- A section offers few choices: about 3 actions at most, and one obvious primary one.
- Lists on overview pages stop at about 5 items and link to the rest ("All …  →"): My spots on
  the homepage shows 3, the swell box 3 to 5 lines, a region's "Best right now" 3, hazard strips
  3. Full lists live on their own pages.
- Filters are a handful of pills, never a form. Numbers are rounded to what matters (feet to the
  ladder step, periods to the second, wind to the mph).
- Words are short and plain; a sentence says one thing.

## 4. Fitts's law: tap targets at least 44px, important actions within reach

- Every tappable thing is at least 44 × 44 px on a phone: buttons, hearts, pills, icon buttons,
  list rows. Where the visual is smaller, the hit area is padded out to 44px.
- Tappable things sit at least 8px apart.
- The main action of a block is the biggest target in it and sits where a thumb reaches it: a
  whole spot card is the link to its page, not just its name.
- Nothing important lives only on hover.

How: a control that is 44px is simply sized so (the save heart, `h-11`); a pill that would look
bloated at 44px keeps its size and takes the `.tap-44` class (`app/globals.css`), an invisible
44px box centred on it, with its neighbours spaced so the boxes do not overlap. The region filter
pills and the homepage's region pills use it. `lib/tapTargets.test.mts` holds these to it.

## 5. Doherty threshold: respond in under 400 ms, nothing jumps

- Pages are static and regenerated in the background (ISR), so a page is served from the cache,
  not built while the visitor waits.
- An interaction (tap a heart, open search, change a filter) answers on screen within 400 ms;
  anything slower shows that it is working.
- No layout shift: every image has fixed width and height; anything drawn after load (My spots,
  hazard strip) reserves its place or appears above-the-fold only when it has content, and
  client-only sections show a placeholder rather than the empty state first.
- Images below the fold load lazily; nothing on the homepage waits on a third party to render.

## 6. Von Restorff: only the most important thing stands out

- At most one emphasised element per screen: an active hazard warning, or the best rating.
- Hazard warnings use the warning colour; nothing else uses it.
- No badges, banners or colour for anything that is not urgent or the single most useful fact.
- When everything is emphasised nothing is: decline requests to highlight routine content.

## 7. Serial position and peak-end: the most useful thing first, a clear next step last

- Pages open with what most visitors came for: on the homepage, search and the visitor's own
  spots; on a spot page, the current rating and height; on a region page, the outlook and the
  best spots now.
- Supporting and occasional content (news, background, "how it works") goes lower.
- Every page ends with a clear next step: browse regions, see all spots, read the full forecast,
  open the next day, never a dead end.

## 8. Tesler's law: we absorb the complexity

- We pick the best window, the best spots, the rating; the visitor reads an answer, not a
  calculation ("best Saturday morning at …", not a table of partitions).
- We convert units, time zones and model names into what a surfer uses: local times, feet,
  mph, compass points, "calibrated" or "model".
- Raw data (partitions, buoys, model runs) is there for those who want it, one level down,
  never in the way of the answer.

## 9. Postel's law: forgiving input

- Search tolerates typos, missing punctuation, accents and case, and finds spots by their
  common nicknames ("pipe" finds Banzai Pipeline, "Mickler's" finds Ponte Vedra once alternate
  names are in) and by state.
- URLs are forgiving: an old or differently spelled region or spot URL redirects to the right
  page rather than 404ing.
- Stored browser data (saved spots) is validated on read and never breaks the page.
- External data (feeds, NWS alerts) is accepted only in its expected shape; anything else is
  skipped, logged, and the page renders without it.

## 10. Law of proximity: related things together, unrelated things apart

- A value sits next to its label and its qualifiers: a height with its basis mark, a wind speed
  with its arrow and quality, a hazard with its area and expiry.
- Each section is one card or one list with its own header; sections are separated by a clear,
  consistent gap (`mb-10` on the homepage, `space-y-6` on content pages).
- Within a card, rows of the same kind share one rhythm; a different kind of content starts a
  new card.

## How a PR applies this

Under a **UX principles** heading, list the laws the change touches and one line each on how it
meets them; name any rule knowingly broken and why. Screenshots at 390px (phone) and 1280px
(desktop) accompany any visible change.
