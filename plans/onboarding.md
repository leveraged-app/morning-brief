# Plan: onboarding, sign-in, school and club verification

**Status:** approved December 31, 2026. Step 1 (email codes) is live. Step 2 (onboarding) is built, approved by Jack and connected to the app in PR 18.
It goes live when he merges it and does a site-only run. Then `sql/05_close_profile_insert.sql`, a day later.

**Goal:** new users never wonder what to do. Every screen has one obvious next action, for people who are distracted,
stressed or in a rush.

## Decisions made
1. **Everyone new makes an account before the first lesson.** After launch, compare how many people finish sign-up.
2. **People already using the app without an account get 14 days' notice**, then need one.
3. **Apple sign-in waits.** Email codes and Google cover launch. Apple costs US$99 a year.
4. **Members of an Official club must verify their school first**, by default. The owner can switch this off.
5. **Unverified clubs are called "Groups".**
6. **Titles exist only in Official clubs, and end each August 31.**
7. **Upgrade Supabase to Pro (about US$25 a month) before a public launch.** The free plan can pause when quiet, and then
   nobody new could get in.

## How it works today
- **Two separate first visits.** Learn asks for track, level and goal with no account. Network asks for an email link, then
  shows a long form (name, username, school, track, level, club).
- **School and club are self-typed**, so anyone can claim any school. The "Club" box on the profile is free text.
- **Anyone can create a club with any name.** Six-character codes let people in. If the leader leaves, the longest-standing
  member takes over, which isn't safe for an Official club.
- **Shared phones can mix progress.** If one person signs out and another signs in, the first person's lessons are copied
  into the second account.
- **The original club functions aren't in the repo**, only in Supabase (`create_club`, `join_club`, `leave_club` and others).
  An export is needed before building.

## 1. Onboarding
A new page, `start.html`, comes first for anyone new. Each tap on a choice moves on, Back always works, and closing the app
resumes at the same step.

```
1 WELCOME                    2 ACCOUNT
+------------------------+   +------------------------+
| [bull] Leveraged       |   | <  Create your account |
|                        |   |                        |
| Learn finance in       |   | [ Continue w/ Apple  ] |
| minutes a day          |   | [ Continue w/ Google ] |
|                        |   | Email                  |
| Short lessons and a    |   | [____________________] |
| daily market brief.    |   | By continuing you're   |
|                        |   | 16+ and agree to the   |
| [     Get started    ] |   | Terms and Privacy.     |
| I have an account      |   | [    Email me a code ] |
+------------------------+   +------------------------+
 Apple/Google appear only once set up.

3 CODE                       4 NAME
+------------------------+   +------------------------+
| <  Enter your code     |   | What should we         |
| Sent to sam@mail.com   |   | call you?              |
|                        |   | [ Sam L.             ] |
|  [4][8][1][_][_][_]    |   | Shown on leaderboards  |
|                        |   |                        |
| Resend in 0:42         |   |                        |
| Change email           |   | [      Continue      ] |
+------------------------+   +------------------------+
 Checks itself at digit 6.    Username is made for them.

5 TRACK                      6 LEVEL
+------------------------+   +------------------------+
| <  What are you        |   | <  How much do you     |
|    aiming for?         |   |    know?               |
| Investment Banking   > |   | I'm new              > |
| Consulting           > |   | I know the basics    > |
| Accounting           > |   | I'm advanced         > |
| Equity Research      > |   |                        |
| Change it anytime      |   |                        |
+------------------------+   +------------------------+

7 DAILY GOAL (removed)       8 SCHOOL (optional)
                             +------------------------+
 One lesson a day for        | <  Add your school     |
 everyone, so there is       | [ Search schools     ] |
 nothing to pick.            | School email           |
                             | [________@mylaurier.ca]|
                             | We won't show it.      |
                             | [   Email me a code  ] |
                             | Skip for now           |
                             +------------------------+

9 CLUB (optional)            10 FIRST LESSON
+------------------------+   +------------------------+
| <  Join your club      |   | Opens on question 1.   |
| Official at Laurier:   |   | No tour, no pop-ups.   |
| Finance Club    [Join] |   |                        |
| Case Team       [Join] |   | The app explains       |
| Have a code?           |   | streaks and leagues    |
| [ Start first lesson ] |   | after the lesson.      |
+------------------------+   +------------------------+
```

- **The name screen** is there because leaderboards need a name, and a Google name shouldn't be published without asking.
- **Club invite links skip ahead.** Step 9 becomes "Join Laurier Finance Club?" with one button.
- **Terms and Privacy stay open to everyone.** If sign-in is down, new visitors see "Try again" and people already signed in
  keep learning.
- **The trade-off:** asking for an account first will lose some video visitors. It replaces the "no sign-up" idea in
  `PROMPTS.md` #10 and the growth note in `CLAUDE.md`. Update both when this is built.
- **This isn't a security lock.** The site's files are public, so a technical person could still read lessons without an account.

**Changed January 1, 2027, by Jack:**
- A short logo intro plays once, then **Welcome** (`start.html`), so nobody lands on a form with no context. A phone shows the app
  working in a 12-second loop: Today, a lesson answered right, then the streak and league place going up. The numbers and names are
  made up, and the market one says "Sample day". One caption and three dots follow along, with "Get started" (Create account) and
  "I already have an account" (Log in) underneath.
  - Picking a dot or swiping stops the loop on that part. It also stops while the tab is hidden. With reduced motion, the three parts are still pictures to swipe.
  - People who have signed in on this device skip Welcome and see Log in.
  - The captions only promise what exists: the brief comes on weekdays, and PE and S&T join the lessons caption when their lessons do.
- Jack approved the intro, Log in, Create account and code screens. Google's button uses its official "G" and button colours.
- On phones the headline "Learn finance in minutes a day" sits above the demo phone.
- The set-up questions are `name` (only for people who haven't ticked the 16+/Terms box, such as Google joiners), `track`, `level`, `school` and `club`, then question 1 of the
  first lesson. Back from the first one signs out and returns to Welcome. Answers already on the phone are skipped.
- "Log in" and "Create account" are separate views. Create account asks for name, email and the 16+/Terms box together, so screen 4 is gone.
- There are six tracks: Investment Banking, Private Equity, Sales & Trading, Consulting, Accounting and Equity Research. Private Equity and
  Sales & Trading have their own lessons: 12 each, 5 questions per lesson. Sales & Trading also shows three Markets units it builds on.

**Changed January 2, 2027, by Jack:**
- **No daily goal.** The target is one lesson a day for everyone, and that is also what keeps the streak. XP is for leagues and badges.
  `sql/04` still needs a goal before it makes a profile, so `start.html` sends a fixed 60 that nobody sees. That is safer than new SQL, because the
  page works with the database as it is and there is no order to get wrong. A goal saved on a phone or account before this is ignored.
- **Every lesson is 5 questions, about 4 minutes.** Half the lessons already had 5. Short ones are filled from their own unit.

## 2. Sign-in
- **Email uses a 6-digit code** typed in the app, instead of a magic link.
- **The app checks what's switched on.** It asks Supabase which options are enabled, so Google and Apple appear when they're
  turned on. If the check fails, it shows email only. If a provider breaks, it points people to email.
- **Google is hidden inside TikTok and Instagram**, because
  [Google blocks sign-in inside in-app browsers](https://developers.googleblog.com/2021/06/upcoming-security-changes-to-googles-oauth-2.0-authorization-endpoint.html).

### Setup: Supabase and email (required)
1. SQL Editor → run `sql/02_security_audit.sql` → Export → CSV → attach it to the build session. **Don't put it in the repo.**
   It contains rules and function code, no user data.
2. Authentication → URL Configuration:
   - Site URL: `https://leveraged-app.github.io/morning-brief/`
   - Redirect URLs: `https://leveraged-app.github.io/morning-brief/start.html` and
     `https://leveraged-app.github.io/morning-brief/network.html`
3. Authentication → Email provider: code length 6, expiry 600 seconds
   ([the default is one hour](https://supabase.com/docs/guides/auth/auth-email-passwordless)).
4. Email templates: edit **both** "Magic Link" and "Confirm signup". New users get the second one.
   - **For step 1:** paste in `emails/magic-link.html` and `emails/confirm-signup.html`. They keep the link as a fallback.
   - **After step 2 is live:** remove `{{ .ConfirmationURL }}`. Some school email scanners open links automatically, which can use up
     the code.
5. Rate Limits: raise email sending before any class demo.
6. Turn on the Cloudflare Turnstile bot check. The site key goes in the page first, then the secret key goes in Supabase only.

### Setup: Google (free)
1. Google Cloud Console → new project "Leveraged" → Google Auth Platform.
2. Branding: app name, support email, and links to Privacy and Terms.
3. Audience: External, then **Publish**. Otherwise only test users can sign in.
4. Clients → Create → Web application:
   - JavaScript origin: `https://leveraged-app.github.io`
   - Redirect URI: `https://dhgkaxebqwqoqdjmrkqi.supabase.co/auth/v1/callback`
5. Paste the Client ID and secret into Supabase → Providers → Google → Enable. Never put the secret in the repo.

Google's screen will show the supabase.co address until there's a paid custom Supabase domain.

### Setup: Apple (later, [US$99 a year](https://developer.apple.com/programs/whats-included/))
1. Join the Apple Developer Program.
2. Create an App ID with "Sign in with Apple" ticked.
3. Create a Services ID, which is the Client ID:
   - Domain: `dhgkaxebqwqoqdjmrkqi.supabase.co`
   - Return URL: `https://dhgkaxebqwqoqdjmrkqi.supabase.co/auth/v1/callback`
4. Create a Sign in with Apple key. Download the `.p8` file (one chance only) and note the Key ID and Team ID. Never put them in
   the repo.
5. Make the client secret with the tool on
   [Supabase's Apple page](https://supabase.com/docs/guides/auth/social-login/auth-apple), then paste it into Supabase and
   enable Apple.
6. Set a calendar reminder: **the secret must be remade every 6 months** or Apple sign-in stops.
7. Register the sending email address with Apple, so emails reach people who hide theirs.

## 3. Existing users

| Who | What happens |
|---|---|
| Signed in now | Stays signed in and never sees onboarding |
| Has an account, signed out | Enters the same email, gets a code, everything is there |
| Uses Google with the same email | [Supabase links it to the same account](https://supabase.com/docs/guides/auth/auth-identity-linking) |
| Uses Apple with a hidden email | Would create a second account, so ask "Used Leveraged before?" first and allow adding Apple in Settings |
| Used the app without an account | Sees "Keep your 6-day streak" with **Save my progress**. "Later" works for 14 days, then an account is required |

- **Nothing on the phone is deleted**, even after 14 days. People skip the track and level questions they've already answered.
- **Copying progress:** a new account gets the phone's XP once (20,000 maximum, as today) and all finished lessons. If the
  account already has XP, lessons are merged but XP isn't added twice.
- **Streaks:** the import must carry them over too. Test this against the exported function code.
- **Shared phones:** saved progress gets tagged with its owner, so it can't copy into someone else's account.

## 4. Schools
- **One tap if possible.** If the sign-in email is already a confirmed school address, no second code is needed.
- **Otherwise, a 6-digit code** goes to the school address. Suggest signing up with a personal email, since school ones can expire.
- **The school address isn't kept.** A scrambled fingerprint is, so one address can verify only one account.
- **Only verified schools show publicly** or count in school rankings. Existing users get 30 days to verify.
- **It proves an address, not enrolment.** Laurier graduates
  [keep their @mylaurier.ca address](https://students.wlu.ca/services-and-spaces/tech-services/accounts-and-passwords.html), so
  the label says "Verified school email". Staff use @wlu.ca, so that domain is left out.
- **Every school's domain must be checked** on its own website before it's added.
- **Sending the code needs a small Supabase server function.**
  [It can't use email ports 25 and 587](https://supabase.com/docs/guides/functions/limits). Test Gmail on port 465 first. The
  fallback is Resend, which needs our own domain.

## 5. Clubs and titles
1. **Unverified clubs are "Groups".** They're found only by invite link or code, never in search.
2. **Only Official clubs can give titles.** Otherwise a fake club's owner could approve themselves as President.
3. **A member requests a title and the owner or an admin approves it.** Owners can also assign titles directly, and the member
   taps Accept.
4. **Jack verifies club ownership once.** He sends a code to a contact he finds himself, such as the club's listing on the school
   website, never one the requester gives.
5. **Titles end each August 31**, with a "Renew all" button.
6. **Members verify their school first** by default. The owner can switch this off.

Titles always show with the club, like "VP · Laurier Finance Club", because "Analyst" is also a lesson level.

```
CLUB JOIN                    TITLE REQUEST
+------------------------+   +------------------------+
| Laurier Finance Club   |   | <  Request a title     |
| Official               |   | Laurier Finance Club   |
| 42 members             |   |                        |
|                        |   | ( ) Analyst            |
| You'll join as a       |   | ( ) Associate          |
| member.                |   | (o) VP                 |
|                        |   | ( ) President          |
| [      Join club     ] |   | Note (optional)        |
| Not now                |   | [ VP Events          ] |
+------------------------+   | [    Send request    ] |
 If not verified, button     +------------------------+
 says "Verify school".        Then: "Waiting for approval"

CLUB ADMIN: REQUESTS         JACK: CLUB APPROVAL
+------------------------+   +------------------------+
| <  1 of 3 requests     |   | <  1 of 2 clubs        |
|                        |   | Laurier Finance Club   |
| Sam L.  @sam_l         |   | From: Priya S.         |
| Verified school email  |   | Laurier verified       |
| Wants: VP              |   | Similar names: 1       |
| "VP Events"            |   | 1. Find their official |
|                        |   |    contact yourself    |
| [      Approve       ] |   | 2. Send code K7M2QX    |
| Decline                |   | Code entered: Yes      |
| Report                 |   | [   Make Official    ] |
+------------------------+   | Decline                |
                             +------------------------+
```
The names and numbers in these sketches are made up.

## 6. Database (description only)

### Tables
All have row-level security on and **no direct access**. Pages go through checked functions, as `sql/03_network.sql` does now.

| Table | Holds |
|---|---|
| `schools`, `school_domains` | Approved schools and their exact email domains |
| `school_requests` | "My school isn't listed" |
| `school_codes` | Scrambled code, tries, 10-minute expiry |
| `school_verifications` | Person, school, date, email fingerprint |
| `onboarding` | Finished steps, track, level, Terms version and date accepted |
| `club_details` | School, status (group, pending, official, suspended), join rule |
| `club_roles` | Owner and admins |
| `club_titles`, `title_requests` | Approved titles with end dates, and pending ones |
| `club_claims` | Requests to become Official |
| `club_bans`, `reports`, `admin_log` | Removed people, reports, and who approved what |

### Rules
- **People see** their own verification, requests and titles, plus approved public titles.
- **Club owners and admins see** requests for their own club only, never anyone's email.
- **Jack sees** claims and reports through `is_admin()`, with an authenticator app also required.
- **Direct editing of school and club on profiles is removed.** `sql/01_security_hardening.sql` currently grants it, so 01 and
  the audit (02) must be updated too. Otherwise, re-running 01 would reopen the hole.

### Functions (SECURITY DEFINER, each checks who is calling)
- **Onboarding:** save a step; finish; import phone progress once.
- **School:** list schools; verify from sign-in email; check a code; remove school; request a school. Creating the code is
  reserved for the server function.
- **Club members:** find Official clubs; join; request, accept or drop a title; report.
- **Club owners and admins:** review requests; assign, renew or remove titles; remove or block members; reset the invite code.
  Only the owner can appoint admins or hand over ownership.
- **Jack:** review claims; approve, suspend or rename clubs; change an owner; add schools; review reports.

### Abuse cases

| Someone tries to… | Blocked by |
|---|---|
| Guess a code | 5 tries, 10-minute expiry, daily limits |
| Use a lookalike domain (`notmylaurier.ca`) | Exact matching against the approved list |
| Share one school email among friends | One address verifies one account |
| Spam a stranger's school inbox | Limits per sender, per address and overall |
| Create "Laurier Finance Club" | Stays a Group: no search, badge or titles |
| Fake proof of ownership | The code goes only to a contact Jack found |
| Get verified, then rename the club | Official names are locked; changes go to Jack |
| Approve their own title | Blocked. Jack confirms the owner's title with the claim |
| Hand out false titles as an admin | Every approval is logged; Jack can suspend the club |
| Take over when the owner leaves | Passes only to an existing admin. With none, the badge pauses and Jack decides |
| Rejoin after being removed | Block list and a new invite code |
| Change school but keep the badge | Changing school removes the badge and that school's club titles |
| Change their XP on the phone before import | Existing weakness: capped, once per account, excluded from leagues |

## 7. Privacy and Terms changes
**Privacy**
- Remove "no account is needed".
- Add Google and Apple as sign-in options, and any new email provider.
- Explain school email use, the fingerprint and how long codes are kept.
- Say that verified school, club and title are public.
- Say that club admins and Jack can see requests. Delete claim evidence after 90 days.

**Terms**
- An account is required.
- No false school, club or title claims, and we can remove them.
- Set out what club owners and admins are responsible for.
- "Official" means we checked who runs the club. It doesn't mean the school endorses Leveraged.

## 8. Build order
Each step is its own pull request and updates the legal pages it affects:
1. Email codes on the current sign-in page.
2. Onboarding, saved progress and the 14-day notice. **Switching over:** merge PR 18, run the daily workflow as
   "site-only" so Today and the day pages get `gate.js`, and run `sql/05_close_profile_insert.sql` a day later.
3. Google, then Apple when ready.
4. School verification.
5. Clubs, titles and Jack's admin screen.

New pages go live before old database access is closed, so nobody is locked out midway.
