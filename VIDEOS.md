# Leveraged video playbook (soft launch on TikTok, Reels and Shorts)

Goal: short, fun finance explainers with **the Leveraged bull** that teach one thing fast and send people to Leveraged.

## How these videos are built
They aren't one AI prompt. Each video is 4 layers:
1. **Character clip**: a 5–10 second AI-animated clip of the bull in a scene (looped or 2–3 clips cut together)
2. **Hook text** at the top ("10 finance terms you need before your first interview")
3. **A numbered list** that fills in as the voice talks
4. **Voiceover and big captions**
Only layer 1 is AI video. The rest is done in **CapCut** (free).

## Step by step
1. **Use the bull's reference image** (how to get it is below). Save it as `bull-reference.png` and upload it every time,
   so he always looks the same.
2. **Make a scene image** by uploading the reference and asking for the bull in a scene (prompts below).
3. **Animate it** in an image-to-video tool:
   - **Kling**: cheap, good at keeping a character consistent (limited free tier, about 10 s per clip, paid from about $10/month)
   - **Google Veo** (in the Gemini app): also generates sound
   Make 2–3 clips per scene so you can cut between them.
4. **Write the script with Claude** (script prompt below), or use one of the 10 ready scripts at the bottom.
5. **Voice**: your own voice builds the most trust. Otherwise use a CapCut AI voice.
6. **Edit in CapCut** (recipe below), export at 1080 × 1920.
7. **Post** (checklist below).

## The bull: character bible (keep every video consistent)
- **Black bull in a dark suit**, white shirt, **gold tie**. White horns, white muzzle, gold nose ring
- Heavy-lidded eyes and a flat brow. Calm mentor energy, dry humour, never goofy
- Style: **minimalist hand-drawn editorial illustration**, like a New Yorker or Financial Times spot drawing. Bold ink
  outlines, all the same thickness, with flat matte fills and a few short hatch lines on the shoulder
- **Only four colours:** Obsidian #0B0E14, Slate Charcoal #151B26, Champagne Gold #D4AF37, Alabaster #F8FAFC
- Never: 3D renders, gradients, glossy shading, soft lighting, extra colours
- Backgrounds: one flat gold disc, or a flat obsidian scene with a few simple props
- Props: a page with a rising line, a paper coffee cup, a newspaper
- Three signature poses, the same as in the app: **holding a chart** (explaining), **coffee** (waiting), **raised fist**
  (celebrating)
- Movement: small and dry. A raised eyebrow, a sip, a page turn. Nothing bouncy

## Copy-paste prompts

### Character image
Use the app's own drawing as the reference. Open `docs/assets/bull-explain.svg` in a browser, take a screenshot, save it as
`bull-reference.png` and upload it with every prompt. If you ever need to remake it:
> Minimalist hand-drawn editorial spot illustration in the style of a newspaper drawing: a black bull in a dark suit, white
> shirt and gold tie, white horns, white muzzle, gold nose ring, heavy-lidded calm eyes. Bold ink outlines of one even
> thickness, flat matte fills, on a flat gold circle. Only four colours: #0B0E14, #151B26, #D4AF37, #F8FAFC.
> No gradients, no shading, no 3D.

### Scene images (upload `bull-reference.png` with each)
Start every scene prompt with this line, so the style never drifts:
> Same character and same drawing style as the reference: bold ink outlines of one even thickness, flat matte fills, only the
> four reference colours, no gradients, no shading, no 3D, lots of empty space, vertical 9:16.

**Late-night study desk**
> He sits at a desk at 1 AM with a laptop showing a rising gold line, a paper coffee cup and a small stack of books. A
> window behind him shows a plain night skyline.

**Trading floor**
> He stands at a trading desk with three flat screens, each with one simple gold or white line chart.

**Interview room**
> He sits across a plain table from an interviewer drawn in the same style, in a dark suit. One sheet of paper on the table.

**Coffee chat**
> He sits at a small round cafe table with a paper cup, talking with a banker drawn in the same style.

**Celebration**
> He raises one fist, eyes closed and smiling, beside a flat gold flame. A few short gold strokes in the air.

### Animation (in Kling or Veo, using a scene image)
> Keep the flat drawn style exactly. The bull types on the laptop, looks up at the camera and gives a small nod. Steam lines
> rise from the cup. The camera stays still. Calm, loopable, 5 seconds.

Other motions to try: "studies the chart, then raises one eyebrow", "taps the page he is holding", "sips coffee and leans
back in the chair", "watches the chart drop, then calmly turns the page".

**Prompt words that keep the style:** flat, hand-drawn, ink outline, matte, limited animation, still camera, loopable.
**Avoid:** cinematic, realistic, 3D, glow, depth of field, fast camera moves, lots of characters, readable text inside the AI
clip (add text in CapCut instead), real company logos.

### Script prompt (paste to Claude)
> Write a 30-second TikTok script in the "10 things in 30 seconds" list style about [topic] for students new to
> finance. Give me: a hook for the top of the screen (under 10 words), 8–10 list items of 2–4 words each, and a fast
> voiceover with one short line per item. End with a call to action for Leveraged. Education only, no stock picks
> or buy/sell advice, and double-check every fact.

## CapCut recipe
1. New project, 9:16. Drop in the bull clip(s) and loop or extend them to the length of the voiceover.
2. **Hook text** at the top: white, bold, black outline, on screen from the very first frame.
3. **List**: add numbers 1–10 down the screen. Reveal each item as the voice says it (stagger the text start times).
4. **Voiceover**: record in CapCut or import it. Speed it up 1.1–1.2× if it drags.
5. **Captions**: Text, then Auto captions, in a big bold style in the middle-bottom area.
6. **Music**: quiet lo-fi from CapCut's commercial library (business accounts must use licensed or commercial sounds).
7. **End card** (2 s): "Learn finance in 3 minutes a day · Leveraged · link in bio" with the gold bull-head logo.
8. Aim for **20–35 seconds**. Export at 1080 × 1920, 30 fps.

## Posting checklist
- Hook on screen in the first second. The first frame matters most.
- Turn on the app's **AI-generated content label** where it offers one (TikTok, Instagram, YouTube).
- Keep "Education only, not financial advice" in the caption.
- Link to Leveraged in your bio. Pin a comment: "Want the full lesson? Free on Leveraged (link in bio)".
- Post **3–5 times a week** at the same times. Track which hooks get the most views and make more like them.
- Never "buy this stock", no real people's faces or names, no other brands' characters or logos.
- Before posting finance content under your name, check BDO's social media and outside-activity policy.

---

## 10 ready-to-film scripts
Each script has a hook (top of screen), a list (on screen) and a voiceover (one line per item).

### 1. "10 finance terms you need before your first interview"
1. **EBITDA**: profit before interest, taxes and non-cash charges. A rough read on operating cash.
2. **Enterprise value**: the value of the whole business, to all investors, debt included.
3. **P/E ratio**: share price divided by earnings per share.
4. **DCF**: valuing a company by discounting its future cash flows to today.
5. **WACC**: the blended cost of a company's debt and equity.
6. **Accretion/dilution**: does a deal raise or lower the buyer's EPS?
7. **LBO**: buying a company mostly with borrowed money.
8. **IPO**: a company's first sale of shares to the public.
9. **Bull vs bear**: rising market vs falling market.
10. **Basis point**: one hundredth of a percent. 25 bps = 0.25%.
CTA: "Learn one of these a day on Leveraged."

### 2. "Walk me through a DCF in 30 seconds"
1. **Forecast free cash flow**: usually 5 to 10 years.
2. **Pick a discount rate**: normally WACC.
3. **Find terminal value**: what the business is worth after the forecast.
4. **Discount it all back**: future dollars are worth less today.
5. **Add it up**: that's enterprise value.
6. **Subtract net debt**: now you have equity value.
7. **Divide by shares**: value per share.
8. **Compare to the price**: that's your answer.
CTA: "Practise this question on Leveraged."

### 3. "What actually happens in an IPO"
1. **Hire the banks**: underwriters run the deal.
2. **Due diligence**: lawyers and bankers check everything.
3. **File the prospectus**: the official disclosure document for regulators.
4. **Roadshow**: management pitches big investors.
5. **Book building**: banks collect orders at different prices.
6. **Price the shares**: set the night before trading.
7. **First day of trading**: the stock hits the exchange.
8. **Lock-up**: insiders usually can't sell for a few months.
CTA: "More deal basics on Leveraged."

### 4. "How to answer 'what's happening in the markets?'"
1. **Pick one story**: don't list ten.
2. **Say what happened**: one sentence with a number.
3. **Explain why**: rates, earnings or the economy.
4. **Say why it matters**: for companies or deals.
5. **Add what to watch next**: shows you follow it.
6. **Keep it to 30 seconds.**
7. **Practise it out loud daily.**
CTA: "Leveraged gives you a new interview line every morning."

### 5. "Audit vs investment banking: what you actually do"
1. **Audit**: check a company's numbers are right.
2. **IB**: help companies raise money, buy or sell.
3. **Audit day**: testing, sampling, documenting.
4. **IB day**: models, pitch books, deal updates.
5. **Audit skill**: detail and scepticism.
6. **IB skill**: valuation and speed.
7. **Both**: Excel, teamwork, deadlines.
8. **Both**: accounting is the foundation.
CTA: "Pick your track on Leveraged."

### 6. "How interest rates move everything"
1. **Rates up**: borrowing gets pricier.
2. **Bond prices**: fall when yields rise.
3. **Growth stocks**: hit hardest.
4. **Mortgages**: payments go up.
5. **Savings accounts**: pay more.
6. **Currency**: higher rates can strengthen it.
7. **Deals**: LBOs get harder to finance.
8. **Rates down**: mostly the reverse.
CTA: "Understand the markets in 3 minutes a day."

### 7. "The 3 financial statements in 30 seconds"
1. **Income statement**: revenue minus expenses equals profit.
2. **Balance sheet**: assets equal liabilities plus equity.
3. **Cash flow statement**: where the cash actually went.
4. **Link 1**: net income starts the cash flow statement.
5. **Link 2**: net income adds to retained earnings.
6. **Link 3**: ending cash goes on the balance sheet.
7. **Interview tip**: walk through a $10 depreciation change.
CTA: "Drill the statements on Leveraged."

### 8. "Finance acronyms decoded"
1. **IB**: investment banking.
2. **PE**: private equity.
3. **ER**: equity research.
4. **S&T**: sales and trading.
5. **VC**: venture capital.
6. **M&A**: mergers and acquisitions.
7. **CPA**: Chartered Professional Accountant.
8. **CFA**: Chartered Financial Analyst.
CTA: "Learn the language on Leveraged."

### 9. "Things nobody tells you about recruiting for finance"
1. **Start early**: a year before you think.
2. **Coffee chats matter**: ask about their path.
3. **Know your story**: why finance, why this firm.
4. **Technicals are learnable**: practise daily.
5. **Follow the markets**: they will ask.
6. **Case comps help**: real talking points.
7. **Track deadlines**: in a spreadsheet.
8. **Follow up**: a short thank-you goes far.
CTA: "Build the daily habit on Leveraged."

### 10. "Stock market words explained in 30 seconds"
1. **Bid/ask**: what buyers pay vs what sellers want.
2. **Market cap**: share price times shares.
3. **Dividend**: profit paid out to shareholders.
4. **Index**: a basket that tracks the market.
5. **ETF**: a fund that trades like a stock.
6. **Volatility**: how much prices swing.
7. **Short selling**: betting a stock falls.
8. **Liquidity**: how easily you can trade.
CTA: "One concept a day on Leveraged."
