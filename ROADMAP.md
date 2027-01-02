# Leveraged roadmap: everything, in order

Follow this top to bottom. Each step says **who does it** (you, or Claude Code) and how long it takes.
Prompt numbers (#1–#19) refer to `PROMPTS.md`. Tick the boxes as you go.

---

## The 4 files and what they're for
| File | What it is | Who reads it |
|---|---|---|
| `CLAUDE.md` | The rulebook: how the app works, design style, security, legal | Claude Code, automatically, every session |
| `PROMPTS.md` | 19 copy-paste prompts plus "Things only you can do" | You (copy prompts into Claude Code) |
| `VIDEOS.md` | How to make Lev videos for TikTok/Reels/Shorts, plus 10 scripts | You (in ChatGPT/Gemini, Kling and CapCut) |
| `ROADMAP.md` | This file: the order to do everything in | You |

---

## How every Claude Code task works (same 8 steps each time)
1. Go to **claude.ai/code**, check the repo selector says **leveraged-app/morning-brief**.
2. For big tasks, set **Permission mode → Plan** (in the **+** menu).
3. Paste the prompt from `PROMPTS.md`. Attach screenshots if you have them. Press Enter.
4. Read the plan. Reply **"go"**, or say what to change.
5. Wait (you can close the tab; check from the Claude app's **Code** tab on your phone).
6. Read the summary. If it says **"run this SQL"**, do it: Supabase → SQL Editor → **Run SQL** → paste → **Run**.
7. Click **Create PR**, then on GitHub: **Merge pull request → Confirm merge**.
8. Wait 2 minutes, open the app on your phone, and test what changed. If something's off, reply in the same session.

**If something breaks after merging:** open the pull request on GitHub and click **Revert**, then **Merge** the
revert. The app goes back to how it was. Then use prompt **#18** to fix it properly.

**Saving usage:** one prompt per session, start a new session for the next one, use Sonnet for most tasks.

---

## Phase 0: Tonight (you, about 20 minutes, no coding)
Full click-by-click instructions are in `PROMPTS.md` → "Things only you can do".
- [ ] **Anthropic spend cap**: Console → Settings → Limits → monthly limit (e.g. $20) and email alerts
- [ ] **Delete the OpenAI key** (platform.openai.com) and the `OPENAI_API_KEY` GitHub secret
- [ ] **Two-step verification** on GitHub, Supabase, Google (leveragedbrief@gmail.com) and the Anthropic Console
- [ ] **GitHub security switches**: repo → Settings → Code security → Secret scanning, Push protection,
      Dependabot alerts, Dependabot security updates
- [ ] **Enforce HTTPS**: repo → Settings → Pages → tick "Enforce HTTPS"
- [ ] **GitHub failure emails**: profile → Settings → Notifications → Actions → email for failed workflows
- [ ] **Supabase email**: Authentication → Rate Limits → 100/hour; brand the Magic Link and Confirm signup emails
- [ ] **Supabase Security Advisor**: Advisors → Security Advisor; screenshot anything flagged for Claude Code later
- [ ] **BDO**: ask about their social media / outside-activity policy before posting finance content

## Phase 1: Set up Claude Code (you, about 10 minutes)
- [ ] Upload `CLAUDE.md`, `PROMPTS.md`, `VIDEOS.md` and `ROADMAP.md` to the **main page** of the repo
      (Add file → Upload files → Commit changes), signed in as **leveraged-app**
- [ ] Go to **claude.ai/code**, sign in, **connect GitHub** (as leveraged-app), install the **Claude GitHub App**
      on leveraged-app with access to **morning-brief**
- [ ] Pick **leveraged-app/morning-brief** in the repo selector
- [ ] Warm-up test: paste *"Read CLAUDE.md and summarize how Leveraged works in 5 bullet points. Don't change
      anything."* If the summary is right, you're set up

## Phase 2: Make it safe (Claude Code, week 1)
Do these before inviting anyone beyond friends.
- [ ] **#17 Full security check**, then do the GitHub/Supabase clicks it lists (including CAPTCHA keys)
- [ ] **#8 Legal & accessibility check** (cookie section, privacy contact, About & Contact, Report/Block,
      self-hosted fonts, accessibility)
- [ ] **#16 Launch readiness** (support link, resend-link, Sentry, analytics, daily backups, XP rate limits).
      Sign up for the free Sentry and analytics accounts it asks for, and add any keys only where it says
- [ ] Run **Supabase Security Advisor** again; if anything's flagged, use #18 with a screenshot

## Phase 3: Make it look amazing (Claude Code, weeks 1–2)
- [ ] **#7 "Tiny world" Learn path**, and add this line to the prompt: *"Also include everything from prompt #1."*
- [ ] **#2 More rewarding lesson screens** (slide-up feedback, hearts, better lesson-complete screen)
- [ ] **#14 "Stop looking AI-made" polish pass** (type scale, 8-point grid, one card style, real app icon)
- [ ] **#12 Micro-interactions pass** (button press, tab indicator, number counters, undo, etc.)
- [ ] **#9 Polish pass** on any page that still feels off (attach screenshots)

## Phase 4: More content and engagement (Claude Code, weeks 2–3)
- [ ] **#3 New question types** (match pairs, put in order, type the number)
- [ ] **#13 Drag-and-drop "put in order" questions** (skip if #3 already covered it well)
- [x] **#4 Network that feels alive** (league tiers, friend streaks, nudges, better profiles)
- [x] **#5 Better Today page** (sparkline tickers, expanding stories, 3-question daily check)
- [ ] Skim new lessons yourself for anything that reads wrong to a finance student

## Phase 4.5: Onboarding, sign-in and verification (Claude Code + you)
The full plan and your decisions are in `plans/onboarding.md`, with click-by-click setup in its section 2.
**Each step waits for your go-ahead.** One pull request per step, in this order.

**Build steps (Claude Code)**
- [x] **Step 1: Email codes** on the current sign-in page. The email link still works as a fallback
- [ ] **Step 2: Onboarding** (`start.html`), saved progress and the 14-day notice for people without accounts. Built, approved and connected in PR 18. Live once you merge it
- [ ] **Step 3: Google sign-in**, then Apple when you're ready
- [ ] **Step 4: School verification** with a code sent to a school email
- [ ] **Step 5: Clubs, titles and your admin screen**

**Your setup checklist**

Before step 1:
- [ ] **Export the audit**: Supabase → SQL Editor → run `sql/02_security_audit.sql` → Export → CSV. Attach it to the build
      session; never put it in the repo
- [ ] **Web addresses**: Authentication → URL Configuration → set the Site URL and both redirect URLs from the plan
- [ ] **Code settings**: Authentication → Email provider → 6 digits, expires after 600 seconds
- [ ] **Email templates**: paste both files from `emails/` into Supabase, with the subjects in `emails/README.md`
- [ ] **Email limit**: Authentication → Rate Limits → raise it before any class demo
- [ ] **Bot check**: create Cloudflare Turnstile keys. Give Claude Code the site key; the secret key goes only in Supabase, after
      the page is live

After step 2 is live:
- [ ] **Remove the link** (`{{ .ConfirmationURL }}`) from both email templates

Before step 3:
- [ ] **Google (free)**: create the Google Cloud project and web client, publish it, then paste the ID and secret into Supabase
- [ ] **Apple (later, US$99/year)**: membership, App ID, Services ID and key, then a reminder to remake the secret every 6 months

Before step 4:
- [ ] **School email sending**: test Gmail with Claude Code first. If it doesn't work, you'll need your domain and a Resend account

Before step 5:
- [ ] **Authenticator app** on your phone, for your admin screen
- [ ] **Make yourself an admin**: run the line at the bottom of `sql/01_security_hardening.sql` with your sign-in email

Before a public launch:
- [ ] **Supabase Pro** (about US$25/month), so the app can't pause and block new sign-ups

## Phase 5: Soft launch (Claude Code + you, weeks 3–4)
- [ ] **Buy a domain** (you, about 15 minutes, about $12–20/year): check names on Namecheap (e.g. getleveraged.com,
      leveraged.app). Do a quick CIPO trademark search on the name first
- [ ] **Free Cloudflare account**: add the domain and follow Cloudflare's steps to switch Namecheap's nameservers
      to Cloudflare
- [ ] **Free Vercel and Resend accounts** (sign in with GitHub as leveraged-app for Vercel)
- [ ] **#19 Move to Vercel with my own domain** (preview links per pull request, sign-in emails from your domain)
- [ ] **#6 Installable app** (home-screen icon, offline lessons, streak reminder notifications)
- [ ] **#10 Landing page** for people coming from your videos
- [ ] **#11 Shareable streak and badge cards**
- [ ] **Videos** (`VIDEOS.md`): make Lev's reference image, film 3–5 videos from the ready scripts, and post
      3–5 times a week with "link in bio"
- [ ] Get 10–20 classmates into a club (Laurier Accounting Association, Case Team) so the feed and leagues feel alive
- [ ] Watch Sentry (crashes) and analytics (where people drop off) weekly; use #18 for anything broken

## Phase 6: Before charging money (later)

### Revenue plan
**Model: freemium.** The free app stays useful on its own; Pro is for people actively recruiting. Prices are in Canadian dollars.

| Free | Pro (paid) |
|---|---|
| Daily brief | Partner-level brief |
| Starter lessons | Full IB, equity research, consulting and accounting tracks |
| Streaks | Interview drills and mock questions |
| Leagues | Unlimited practice |
| Friends | Detailed stats |

**Launch pricing**

| Plan | Price | Notes |
|---|---|---|
| Monthly | C$6.99/month | The anchor the yearly plan is compared with |
| Yearly | C$49/year | **Best value**: about C$4.08/month, 41% less than 12 months of monthly (C$83.88) |
| Recruiting-season pass | C$24 for 4 months | One-time payment, no auto-renew (C$6/month) |

**Founding members:** early subscribers keep their launch price for life.

**Later:** once the content is deeper (full tracks, interview drills, mock interviews), raise prices to C$9.99/month and
C$69–79/year for new subscribers only.

**What to watch**
- 5% or more of free users upgrade: we're probably underpriced.
- Almost nobody upgrades: fix the Pro content, not the price.

**Must be done before charging:** market data commercial licence, BDO side-project policy check, and Stripe + Vercel Pro.

### Checklist
- [ ] **One lesson a day on Free** (Jack's decision of January 2, 2027; don't build it before Pro exists). Free accounts get
      1 new lesson a day and Pro has no limit. The limit must be enforced on the server (a database function that counts
      lessons per account per day), not only in the browser. Update the table above and the Terms at the same time
- [ ] **Market data licence**: get a display licence for live prices (FMP) and the S&P/Dow closes, or switch to
      sources that allow it
- [ ] **BDO side-project policy check**: confirm a paid side project is allowed before taking any money
- [ ] **Upgrade Supabase to Pro** (about $25/month) for proper backups and no pausing
- [ ] **One-hour startup lawyer check** (Laurier LaunchPad or a law school clinic): Terms, Privacy, subscriptions;
      consider incorporating; trademark search for "Leveraged" on CIPO
- [ ] **Stripe account** (free; about 2.9% + 30¢ per card payment) and **Vercel Pro** (about $20/month, since the
      free plan is for non-commercial use)
- [ ] **#15 Paywall** (builds the revenue plan above; needs the Pro content to exist first)

## Real monthly costs (rough)
| Stage | What you pay |
|---|---|
| Now (friends testing) | Claude Pro $20 + daily brief API (a few dollars) |
| Soft launch | + domain (~$1–2/month), Kling for videos (~$10, optional). Sentry, PostHog, Cloudflare, Resend and Vercel stay free |
| Real users | + Supabase Pro (~$25) |
| Charging money | + Vercel Pro (~$20), market data licence (varies, ask FMP), Stripe's cut of each sale |

## Every week (ongoing)
- [ ] Check usage (Settings → Usage) and the Anthropic Console spend
- [ ] Check Sentry errors and analytics
- [ ] Run Supabase Security Advisor after any SQL change
- [ ] Merge Dependabot updates after a quick test
- [ ] One polish or content task (#9 or #18) and 3–5 videos

---

## Golden rules
1. One prompt per session; test on your phone before merging.
2. Never paste API keys or passwords into Claude, a prompt or the repo.
3. Screenshots beat descriptions.
4. If something breaks, **Revert** the pull request first, fix second.
5. Education only: no buy/sell advice anywhere, in the app or in videos.
