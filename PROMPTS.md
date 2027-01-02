# Leveraged prompt playbook

(For social media videos, see VIDEOS.md. Those are made in AI video tools and CapCut, not Claude Code.)

## The formula (use it for every request)
1. **Goal**: what you want users to feel or do. ("I want finishing a lesson to feel rewarding.")
2. **Where**: the page or feature. (Learn path, lesson screen, Network feed, Today page.)
3. **Reference**: what it should feel like. (Duolingo, Robinhood, Strava, Apple Fitness.) Attach screenshots.
4. **Specifics**: 3–5 concrete things you want, plus anything you DON'T want.
5. **Finish line**: "Test it at phone size, then give me a summary and anything I need to do."

Start big tasks in **Plan** mode: Claude shows you its plan first, you reply "go" or adjust.

---

## Ready-to-paste prompts

### 1. Duolingo-style lesson path
Make the Learn path feel like Duolingo. Use plan mode first.
- Bigger, chunkier lesson nodes with a 3D "pressed button" look, and a glowing ring on the current lesson
- Lev the bull walks along the path beside the current lesson and reacts (waves, cheers when I finish)
- Unit headers become coloured banners with a progress bar and a "Guidebook" button that shows the key ideas
- A treasure chest every 5 lessons that gives bonus XP with an opening animation
- Smooth scroll to my current lesson when the page opens
Don't change lesson content or how progress is saved. Test at 390 px wide and summarize what changed.

### 2. More rewarding lesson screens
Make answering questions in Learn feel more satisfying, like Duolingo.
- A bottom panel that slides up green ("Nice!") or red ("Not quite") with the explanation
- Sound and a little haptic buzz on phones that support it (respect the sound setting)
- A lesson-complete screen with animated XP count, accuracy ring and time, then the streak screen
Keep it accessible and fast. Test a full lesson end to end.

### 3. New question types (more engaging content)
Add three new question types to Learn and use them in the existing units:
- Match pairs (tap a term, then its definition)
- Put in order (drag steps of a process into the right order, e.g. the M&A sale process)
- Fill in the number (type the answer to a calculation, accept small rounding differences)
Add at least 2 of each per track, with correct answers double-checked. Show me examples in your summary.

### 4. Network that feels alive
Make the Network tab feel like a real social app (think Strava + Duolingo leagues).
- Weekly leagues with tiers (Bronze → Silver → Gold → Diamond), promotion and relegation zones, and a countdown
- A "Friend streak" with one friend: both do a lesson each day to keep it
- A nudge button to remind a friend to do their lesson (show it in their feed)
- Profile pages with a cover colour, badge showcase and recent activity
Write any database changes as a new SQL file and tell me how to run it.

### 5. Better Today page
Redesign the Today page so it feels like a premium finance app (think Robinhood/Bloomberg but friendly).
- Animated market tickers with tiny sparkline charts
- Tap a story to expand it smoothly with a "Why it matters for interviews" box
- A 3-question "Daily check" quiz at the bottom built from today's brief that gives XP
- Keep everything educational, no buy/sell advice
Change the generator in brief.py, not the generated HTML. Rebuild with demo data and test.

### 6. Make it an installable app (big upgrade)
Turn Leveraged into an installable web app (PWA). Use plan mode first and explain it to me simply.
- Home screen icon with Lev, a splash screen and offline support for lessons
- Push notifications for streak reminders at a time I choose (e.g. "Your 6-day streak ends tonight!")
- Smooth page transitions between tabs
Tell me exactly what I need to set up by hand and what it will cost (if anything).

### 7. "Tiny world" Learn path (visual upgrade)
Redesign the Learn path as a "tiny world" for each track, Duolingo-style, using flat 2D doodle-style
illustrations (SVG, no 3D libraries). IB = city of bank towers, Consulting = boardroom island,
Accounting = vault, Markets = trading floor.
- A full-bleed illustrated header for each track's world at the top of the path
- Parallax layers in the background that drift as you scroll
- A soft ambient glow behind the current lesson only
- Soft shadows and a chunky 3D pressed look on lesson buttons
- Particle effects: XP coins fly to the XP counter when a lesson ends, flames burst when the streak grows
- Subtle grain on the dark background
Keep it fast on phones, respect reduced motion, don't change lesson content or saved progress.
Use plan mode first, test at 390 px wide and show me screenshots.

### 8. Legal & accessibility check
Do a legal and accessibility pass across every page (Today, Archive, Learn, Network, Settings, Terms, Privacy).
Use plan mode first and list what you'll change.
- Privacy page: add a short "Cookies and device storage" section (sign-in session and progress saved on the
  device, no tracking or ad cookies), a "Person responsible for privacy" line (Jack LeBlanc,
  leveragedbrief@gmail.com) for Quebec's Law 25, and keep everything else accurate to what the app collects
- Add a small About & Contact section (what Leveraged is, contact email) linked from Settings and the footers
- Self-host the Geist fonts and the Supabase JS library inside the repo so pages stop loading from Google Fonts
  and jsDelivr, then update the Privacy page's list of providers
- Network: add "Report" and "Block" options on profiles and feed posts (blocked users disappear from my feed,
  leagues and search; reports are saved for me to review). Write database changes as a new SQL file and tell
  me how to run it
- Accessibility (WCAG 2.1 AA): alt text or aria-hidden on every image/SVG, colour contrast of at least 4.5:1 for
  text (check the small grey text), every button and icon has a clear label, forms work with a keyboard,
  visible focus outlines, tap targets of at least 44 px
- Check copy for unsupported claims (no "guaranteed", "get hired", or accuracy promises) and that there are no
  fake reviews or testimonials anywhere
Don't change the design or features beyond this. Summarize what changed and what I need to do by hand.

### 9. Polish pass (use whenever)
Do a polish pass on [page]. Look at it at phone size and fix anything that looks off:
spacing, alignment, font sizes, empty states, loading states, tap targets, and animations that feel slow
or janky. Show me before/after screenshots in your summary.

### 10. Landing page for social media visitors
People will arrive from my TikTok/Reels/Shorts videos through the "link in bio". Build a landing page for them.
- A full-bleed hero (edge to edge) with a soft ambient glow behind Lev
- Headline in Lev's voice ("Learn finance in 3 minutes a day"), with an animated Lev that matches the video
  version (mint-green, big oval eyes, cream horns, black hoodie; see VIDEOS.md)
- Three quick feature cards (daily brief, Duolingo-style lessons, leagues with friends) with short animations
- One big "Start your first lesson" button that drops them straight into a beginner lesson (now Welcome in `start.html`, and an account comes first)
- Make it the first thing new visitors see; returning users go straight to Today
Fast to load on phones, honest claims only. Test at 390 px wide and show me screenshots.

### 11. Shareable streak and badge cards
Let users share their progress to Instagram/TikTok stories to spread the app.
- A "Share" button on the streak celebration, badge celebration and profile
- Makes a 1080 × 1920 image: Lev, the streak number or badge, their username and "leveraged" branding
- Uses the phone's share sheet when available, otherwise downloads the image
No personal info beyond their username. Test it and show me an example image.

### 12. Micro-interactions pass (makes the whole app feel premium)
Add these micro-interactions across the app. Use plan mode first and show me where each one goes.
- **Button press**: every main button has a chunky 3D look and sinks down when pressed (Duolingo-style)
- **Tab indicator**: a pill that slides under the active tab in the bottom tab bar and the Network tabs
- **Number counter**: XP, streaks, ranks and stats roll up like an odometer when they change
- **Expanding cards**: tapping a Today tile grows that card into the full story instead of a sheet popping
  up, and it shrinks back when closed
- **Expanding buttons**: the "Start" button grows into the lesson screen when tapped; a "+" button on Clubs
  expands into "Create club / Join with code"
- **Slide direction**: pages slide left or right depending on tab order; lesson questions slide in from the right
- **Icon morphing**: play icon becomes a check when a lesson is done, "+" morphs into "✓" on Follow, the sound
  icon morphs between on and off
- **Animated sorting**: leaderboard rows slide smoothly to their new positions when ranks change
- **Animated undo**: unfollow, leave club and remove cheer happen instantly with an "Undo" toast for 5 seconds
  (replace the "tap twice to confirm" pattern); account deletion keeps its confirmation
- **Interruptible animations**: every animation can be tapped through or swiped away mid-way and never blocks taps
Respect reduced motion, keep everything quick (under 0.4 s), and test at 390 px wide.

### 13. Drag-and-drop "put in order" questions
Add a drag-and-drop question type to Learn: drag cards into the right order (e.g. steps of an IPO, a DCF, the
M&A sale process, the audit cycle). Works with touch and keyboard, cards lift with a shadow while dragged, and
correct order animates green. Add at least 3 per track with checked answers.

### 14. "Stop looking AI-made" polish pass
Go through every page and make Leveraged look hand-designed, not AI-generated. Follow the "Polish rules" in
CLAUDE.md. Use plan mode first and list the changes per page.
- Left-align body text and cards (centre only celebration screens)
- One icon set everywhere (same stroke style); the only emoji are the four Feed cheers
- Colour comes last: mostly greys and white, green only for the main action and success
- Titles fit on one line; button labels 1–3 words
- Clear visual hierarchy: one main thing and one main action per screen
- 8-point grid spacing and the type scale from CLAUDE.md (no random font sizes)
- One card style across all pages
- Frosted "layered glass" only on the tab bar, sticky headers and sheets; one soft ambient glow max per screen
- Fewer borders and divider lines; use spacing to separate things
- Long names and school names wrap or truncate cleanly (test "Wilfrid Laurier University (Lazaridis)")
- No decorative gradients (flat colours; subtle grain is fine)
- Same crop and size for every avatar and illustration
- Status bar colour and safe areas right on iPhone (notch and home bar)
- Inputs never hidden by the keyboard (email, search, club code); the main button stays visible above it
- Settings grouped into clear sections
- Human dates everywhere ("Today", "Yesterday", "2h ago", "Mon, Dec 14"), never 2026-12-14
- Every tappable thing has a pressed state
- Make a real app icon and favicon: Lev's face on brand green, simple enough to read at 29 px
Show me before/after screenshots at 390 px wide.

### 15. Paywall (only when you're ready to charge)
Add Leveraged Pro with a paywall, exactly as in the "Revenue plan" section of ROADMAP.md (Phase 6). Use plan mode first:
explain the payment setup (Stripe), what it costs me, and anything I must set up by hand. Follow the "Paywall rules" in
CLAUDE.md.
- **Before you build**, ask me to confirm these are done: market data commercial licence, BDO side-project policy check,
  Stripe account and Vercel Pro. Don't turn on live payments until all of them are
- **Also ask me in the plan**: which lessons count as "starter", how much practice is free, and when the founding-member
  offer ends. If any Pro content below doesn't exist yet, tell me; never sell something that isn't in the app
- **Free**: daily brief, starter lessons, streaks, leagues, friends
- **Pro**: full IB, equity research, consulting and accounting tracks, the Partner-level brief, interview drills and mock
  questions, unlimited practice, detailed stats
- **Prices (CAD)**: C$6.99/month; C$49/year; C$24 recruiting-season pass for 4 months (one-time payment, no auto-renew)
- Show the yearly plan as the default and "Best value", next to monthly, with its real per-month price (about C$4.08) and
  "Save 41%" (against C$83.88 for 12 months of monthly)
- **Founding members**: early subscribers keep their launch price for life. Set up prices so a later rise (C$9.99/month and
  C$69–79/year) only applies to new subscribers. Don't show the later prices in the app
- Future idea, don't build it now: a daily hearts limit for free users, with unlimited hearts as a paid feature. The app has
  no hearts today
- Outcome-focused headline ("Walk into interviews ready"), then a short list of features as benefits
- Social proof using real numbers only (students, schools, lessons completed), pulled live from the database
- An objection-handling FAQ: cancel anytime, is it for beginners, what happens to my streak, does the season pass renew (no)
- One-tap cancel in Settings. No free trial unless I ask for one
- Big "Get Pro" button in thumb reach at the bottom (Fitts's law), with a clearly visible close button
- Track the share of free users who upgrade, with no personal data
- Update the Terms with subscription, auto-renewal, season pass, founding-price and refund terms, and the Privacy page with
  the payment provider
Test the full flow in payment test mode and show me screenshots.

### 16. Launch readiness (do before inviting strangers)
Get Leveraged ready for real users. Use plan mode first, explain each piece simply, and tell me what it costs and
what I must set up by hand. Follow the "Launch readiness" section in CLAUDE.md.
- **Support**: a "Help & support" row in Settings and a link in footers that opens an email to
  leveragedbrief@gmail.com with the app version and page filled in
- **Sign-in help**: the app uses email links, not passwords, so instead of "reset password" add "Didn't get the
  link? Resend" (with a cooldown), "Check spam" tips, and a "Change my email" option in Settings
- **Error tracking**: add Sentry (free plan) to every page so I see crashes, with personal info scrubbed. Also
  make brief.py report failures, and confirm GitHub emails me when the daily run fails
- **Product analytics**: add privacy-friendly, cookie-free analytics (e.g. PostHog or Umami free tier) for key
  events only: visit, lesson started, lesson finished, sign-up, streak day, club joined. No personal data
- **Database backups**: a daily GitHub Action that backs up the Supabase database, encrypts it with a password
  I set as a secret, and keeps it as a private download for 30 days (the repo is public, so never commit backups)
- **Rate limits**: limit XP per user per day and per minute in award_xp so nobody can farm the leaderboard,
  limit cheers, follows and club joins per minute, and resend-link cooldowns. Write SQL as a new file
- **AI safety**: confirm no API key is ever in the browser. If any user-facing AI feature is added later, it must go
  through a server function with per-user daily limits
- Update the Privacy page for Sentry and analytics
Test everything and give me a checklist of what I need to do by hand.

### 17. Full security check
Do a full security review of Leveraged and fix what you find. Follow the "Security rules" in CLAUDE.md. Use plan
mode first and list every issue by how serious it is before fixing.
- Search the whole repo and its git history for API keys, passwords or service keys; tell me if any need rotating
- Check every Supabase table and function: row-level security on, users only see and change their own data,
  security-definer functions check who's calling, nothing open to anonymous users that shouldn't be
- Check every input (usernames, display names, schools, club names, codes, search) for length and bad characters
  on both the page and the database, and make sure user text is never inserted as HTML
- Add a CAPTCHA (Cloudflare Turnstile or hCaptcha, through Supabase Auth) to the sign-in form to stop bots
- Show friendly error messages to users and never raw database or server errors
- Remove debug logging, test files, mock data and unused code (including the switched-off podcast code, unless
  it's isolated and documented)
- Pin library versions (e.g. supabase-js) and update old Python packages; set up Dependabot
- Make sure any future admin or moderation page (e.g. reviewing reports) is locked to my account through a
  database role check, not just a hidden link
Give me a short report: what you fixed, what's left, and what I need to click in GitHub and Supabase.

### 18. Fix something
On [page], when I [do this], [this happens] instead of [what should happen]. Screenshot attached.
Find the cause, fix it, and check nothing else broke.

### 19. Move to Vercel with my own domain
I bought [mydomain.com] and its DNS is on Cloudflare. Move Leveraged's hosting from GitHub Pages to Vercel.
Use plan mode first and explain each step simply.
- Keep the daily GitHub Action working (it still builds the pages; Vercel publishes them)
- Connect the domain with HTTPS, and redirect the old github.io address to the new domain
- Turn on preview links for every pull request, so I can test changes on my phone before merging
- Update Supabase's allowed sign-in redirect URLs and the site URL to the new domain
- Switch the sign-in emails from Gmail to Resend, sending from hello@[mydomain.com] (tell me the DNS records to add
  in Cloudflare and where to paste the Resend details in Supabase; never put keys in the repo)
- Update the Privacy page's provider list
Give me a numbered list of everything I need to click in Namecheap, Cloudflare, Vercel, Resend and Supabase.

---

## Visual style words: what to use and what to skip
Duolingo uses flat, bold 2D illustrations with bouncy animation, not realistic 3D. Leveraged should too.

**Use these words in prompts:**
- **Particles**: XP coins flying to the counter, streak flames bursting, confetti, a coin shower from treasure chests.
- **Soft shadows**: makes cards and buttons feel physical and tappable (chunky 3D-pressed buttons).
- **Layers / parallax**: background moves slower than the foreground as you scroll, giving the path depth
  (hills, a skyline or market charts drifting behind the lesson buttons).
- **Doodle**: hand-drawn illustration style for Lev, empty states and lesson intros. Gives the app personality.
- **Tiny world**: each track is a little world you travel through (IB city, Consulting island, Accounting vault,
  Markets trading floor). The best idea on this list.
- **Procedural noise (lightly)**: subtle film grain on dark backgrounds for a premium feel. No gradients (see prompt #14).

**Interaction words worth using:** button press, tab indicator, number counter, expanding cards, expanding
buttons, slide direction, icon morphing, animated sorting, drag and drop, interruptible animations, animated undo
(see prompt #12 and #13).

**Skip for this app:** magnetic buttons and mouse spotlight. They need a mouse cursor, and almost all users are on phones.

**Skip these (realistic 3D effects, heavy on phones, not the Duolingo look):**
normal maps, roughness maps, ambient occlusion, HDRI, planar reflection, subsurface scattering,
volumetric light. Skip **motion blur** too (looks sluggish and can make people feel sick).
**Blocky** (Minecraft style) and **map flight** (camera swooping over a map) are off-brand; if wanted,
use map flight only once as a short intro when someone picks a track.

---

## Things only you can do (accounts and money)
1. **Spend caps on API keys**
   - Anthropic Console: go to Settings → Limits, set a monthly spend limit (e.g. $20) and an email alert at 50% and 80%.
   - OpenAI: the podcast is gone, so delete the key on platform.openai.com and remove the `OPENAI_API_KEY` GitHub secret.
   - Any new AI tool (Kling, Gemini, etc.): turn off auto-reload and set a budget alert.
2. **Supabase email limits**: Authentication → Rate Limits, set email sending to 100/hour, and brand the Magic Link
   and Confirm signup email templates (from the earlier steps, if not done yet).
3. **GitHub failure emails**: on GitHub (signed in as leveraged-app), go to profile picture → Settings →
   Notifications → Actions and make sure "Send notifications for failed workflows only" is on, by email.
4. **Supabase plan**: the free plan pauses after a week without activity and has limited backups. Upgrade to Pro
   when real users join or you start charging.
5. **Never paste keys or passwords** into Claude, prompts or the repo. They only go in GitHub Secrets or the provider's settings.
6. **GitHub security switches** (repo → Settings → Code security): turn on **Secret scanning**, **Push protection**
   (blocks commits that contain keys), **Dependabot alerts** and **Dependabot security updates**.
7. **HTTPS**: repo → Settings → Pages, tick **Enforce HTTPS**.
8. **Supabase Security Advisor**: in Supabase, open **Advisors → Security Advisor** and fix or ask Claude about
   anything it flags. Run it again after every SQL change.
9. **CAPTCHA keys**: when prompt #17 adds a CAPTCHA, create the free site keys at Cloudflare Turnstile (or hCaptcha)
   and paste the secret key into Supabase → Authentication → Attack Protection, never into the repo.
10. **Turn on two-step verification** for GitHub, Supabase, Google (leveragedbrief@gmail.com) and the Anthropic Console.

---

## Tips
- **One feature per session.** Smaller tasks come back better and are easier to review.
- **Screenshots beat descriptions.** Attach a screenshot of the problem, or of an app you like.
- **Say what not to touch**, e.g. "don't change the lesson content" or "don't change the colours".
- **Review the summary and test on your phone** before merging. If something's off, reply in the
  same session: "The chest animation is too slow, and the button overlaps the tab bar."
- **Never paste API keys or passwords** into a prompt.
