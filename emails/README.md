# Sign-in emails

These are the two emails Supabase sends when someone signs in. Supabase doesn't read these files: after any change here, paste
the new version into Supabase by hand.

| File | Supabase template | Who gets it | Subject |
|---|---|---|---|
| `magic-link.html` | Magic link or OTP | People who already have an account | `Your Leveraged code: {{ .Token }}` |
| `confirm-signup.html` | Confirm sign up | People signing in for the first time | `Your Leveraged code: {{ .Token }}` |

## How to update them
1. Open the file on GitHub and press the **Copy raw file** button (two overlapping squares, top right of the code).
2. In Supabase: **Authentication**, then **Emails**, then **Templates**, then the template's name.
3. Paste the subject from the table into **Subject**.
4. In the message box, choose **Source**, select everything, delete it, and paste the file. Press **Save**.
5. Do the same for the other file, then sign in with an old address and a brand new one to check both.

## Rules for editing
- Supabase fills in `{{ .Token }}` (the code) and `{{ .ConfirmationURL }}` (the link). Keep both exactly as written.
- "10 minutes" must match **Email OTP expiration** in Supabase (600 seconds) and `CODE_MINUTES` in `docs/start.html`.
- Tables and inline styles only. Outlook and Gmail ignore or strip much of the rest, and HTML comments may be removed.
- Don't put spaces inside the code. The gaps are `letter-spacing`, so it still copies as six digits.
- The header must look finished with pictures blocked, which is how Outlook shows them by default. So "Leveraged" is real text on a dark
  band, and the bull is a background picture at its right-hand end. Never use `<img>` for it: a blocked one leaves a grey box. Outlook's
  older Windows app never shows background pictures, so it always gets the band and the name.
- The bull is `docs/assets/apple-touch-icon.png` on the live site. If the site moves to a new address, change it in both places in both files.
- One picture, no tracking, no emoji. The link comes out when onboarding (step 2) goes live.
