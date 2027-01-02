# Restyle: design and plan

**Status:** Jack approved stage 1 (sign-in and Learn) on January 1, 2027. He approved its clean-up and stage 2 (Today) the same day. He then approved stage 3 (Network) and the new fonts. He approved stage 4 (Archive) and the line icons too, but kept emoji for the four Feed cheers. Stage 5 (Settings) is ready for his review.
**Spec:** Jack's restyle brief, January 1, 2027. Where older design notes disagree with it, the brief wins. His "no AI design slop" list (in `CLAUDE.md`) came after it and wins over both.

**Goal:** match the mood of Jack's reference (near-black, thin borders, big tight headlines, cards led by one number, pill
buttons, one beam of light) in our own colours. This is a visual pass only. Features, sign-in, Supabase, lessons and the
daily brief stay as they are.

## Decisions
1. **The sign-in screen leads with the beam and one headline.** The email box sits right below, so there's no extra tap.
2. **Learn leads with today's lesson, due or done** (until January 2, 2027 it was XP toward a daily goal). The streak is in the top bar.
   There's no chart of the week, because the app doesn't save past days' XP on the phone and we don't show made-up data.
3. **The light is only on the sign-in screen.** Lesson finished and streak screens end on one big gold number instead.
4. **Gold is only for** the main button, the one key number or bar, streaks and top tiers. Other progress is plain ink.

## Approaches considered
- **Change the shared values for the whole app at once:** quick, but it would restyle screens Jack hasn't approved.
- **Add new shared parts, and move screens onto them one at a time (chosen):** approved screens don't shift, and onboarding
  can use the new parts straight away.

## Shared parts (`docs/assets/theme.css`)
| Part | Use |
|---|---|
| `.lv-hero`, `.lv-beam` | sign-in: the headline, with light landing on the card below |
| `.lv-display` | the big headline |
| `.lv-panel` | the card: a plain fill with no border |
| `.lv-stat`, `.lv-num` | one large number and what it's out of |
| `.lv-meter` | the key progress bar: gold for what's done |
| `.lv-seg` | progress in steps, such as lessons in a unit or onboarding screens |
| `.lv-choice` | a tappable row to pick from |
| `.btn`, `.btn.ghost`, `.btn-s` | pill buttons: filled, outlined, and small outlined |
| `.lv-text` | a third action, as a text link |
| `.lv-check`, `.lv-code` | the checkbox, and codes with slashed zeros |

## Rules for every task
14 px minimum text, weight 400 or more. Tap targets 44 px or more. One filled button per screen. Button labels never wrap. No
sideways scroll at 320 px. `svh` for full-height screens. A visible focus ring. Contrast of 4.5:1. Every colour from a variable.
Green and red only for answers and market moves. Animations use only opacity and transform, and stop for reduced motion.

## Most likely to go wrong
- A very small phone (320 × 640): the email box must still be reachable, with nothing cut off.
- No lessons left to do: Learn must not show a Start button that does nothing.
- A brand new learner: no streak, and 0 XP must still look right.
- No connection to Supabase: both pages still load.
- Older progress saved on the phone: nothing is lost, and its shape doesn't change.

## Stages
- [x] **1. Sign-in (email and code), Learn (pickers, path, lesson, finish) and the shared parts.** Checked with screenshots and
  the rules at 320, 390 and 1440 px in both modes, a full lesson played through, and sign-in tested on a stand-in for Supabase.
- [x] **Clean-up of stage 1** against the "no AI design slop" list, checked by script on every sign-in and Learn screen.
- [x] **2. Today**, including the day pages (made by `brief.py`). Checked the same way, plus opening every section, the daily
  check, its XP, and days with no written brief.
- [x] **New fonts** on every screen: Satoshi for headlines and big numbers, Geist for everything else, with the big sizes stepped down to match.
- [x] **3. Network** (signed in). Checked the same way, plus every button, the empty and error screens, and the page before `sql/03` is run.
  Tested on a stand-in for Supabase, never the live one.
- [x] **Line icons:** flames and Learn's filled icons now come from one line-icon set. The only emoji left are the four Feed cheers, and `tests/test_icons.py` guards that.
- [x] **4. Archive**
- [x] **5. Settings**
- [x] **6. Terms and Privacy**, and shared parts nothing used are gone (`.lv-seg` stays for onboarding). Then every screen checked again together.

Onboarding (`plans/onboarding.md`, step 2) comes right after stage 1 and uses the shared parts above. It replaces the profile
set-up screen, so that screen isn't restyled here.
