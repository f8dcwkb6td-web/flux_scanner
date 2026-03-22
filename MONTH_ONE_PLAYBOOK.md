# MONTH ONE PLAYBOOK
## How to go from zero to first $500 with Flux Scanner

---

## THE ONLY THING THAT MATTERS IN MONTH ONE

**You need proof the scanner finds real setups.**

Not win rate. Not backtests. Not a polished website.
Just: "here's what the scanner flagged, here's what happened."

Do that consistently for 3–4 weeks and people will pay.

---

## WEEK 1 — INFRASTRUCTURE (3–4 hours total)

### Day 1: Get the engine running

```bash
pip install MetaTrader5 gspread google-auth requests pandas numpy
```

1. Copy all files to your machine / PythonAnywhere
2. Set up `.env` with your MT5 login
3. Put test CSVs in `data/` folder (GBPJPY_M1.csv etc from MT5 export)
4. Run: `python main.py`
5. Confirm signals print to console

**If you don't have MT5 live yet:** use CSV exports from MT5 → File → Open Data Folder → copy .csv files. The engine will auto-detect them.

### Day 2: Google Sheets + Discord

**Google Sheets (15 mins):**
1. console.cloud.google.com → New project
2. Enable: Google Sheets API + Google Drive API
3. IAM → Service Accounts → Create → download JSON
4. Set GOOGLE_CREDENTIALS_JSON in .env
5. Run engine → sheet auto-creates on first signal

**Discord (10 mins):**
1. Create a new server: "Flux Scanner"
2. Channels:
   - `#setups-feed` (where alerts go)
   - `#how-to-use` (pinned explanation)
   - `#results` (members post what they did with setups)
3. Create a **Webhook** in `#setups-feed` → copy URL → set DISCORD_WEBHOOK_URL

### Day 3: Telegram

1. Message @BotFather → /newbot → name it "Flux Scanner Bot"
2. Create a private channel "Flux Scanner"
3. Add your bot as admin
4. Get channel ID (forward any message to @userinfobot)
5. Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_ID

### Day 4: Streamlit Dashboard

1. Push all files to a private GitHub repo
2. Go to share.streamlit.io → New app → connect repo → select dashboard.py
3. Settings → Secrets → add:
   ```
   GOOGLE_CREDENTIALS_JSON = '...'
   GSHEET_NAME = "SignalIntelligence"
   ```
4. Copy the public URL (you'll share this with paying members)

### Day 5: Payment

1. stripe.com → create account (free)
2. Products → Add product: "Flux Scanner Access" → $50/month recurring
3. Copy payment link
4. You'll manually assign Discord role + send dashboard URL after payment

**Total week 1 cost: $0**

---

## WEEK 2–4 — BUILD THE TRACK RECORD

This is the entire game. No shortcuts.

### What to post every day (takes 10–15 mins)

**Before London open (6:45–7:00 AM UTC):**
Post in a PUBLIC Discord/Telegram/Twitter what setups the scanner is flagging.

Format:
```
📐 Pre-London Scan | [DATE]

Scanner is flagging:
→ GBPJPY: 18-bar compression breaking bullish, London overlap incoming, score 84
→ EURUSD: Bearish bias, sweep-and-reverse detected at NY high, score 76

These are conditions only. Do your own analysis before touching anything.
```

**After the session (4–6 hours later):**
Post a simple follow-up — what happened with those setups.

Format:
```
📊 Session Follow-up

GBPJPY: Scanner flagged bullish break at 182.45. Moved 85 pips to TP zone.
EURUSD: Scanner flagged bearish. Chopped sideways, no clean move. Setup didn't follow through.

Scanner score: 1 hit, 1 miss. Running log in bio.
```

**That's it. Do that every trading day for 3 weeks.**

### Where to post (in order of ROI)

1. **Twitter/X** — FX trading community is active. Use: #forex #GBPJPY #forextrader #priceaction
2. **Your own Discord** — even if 0 members, start posting there so it has history
3. **TikTok/YouTube Shorts** — 60 second "scanner flagged this setup" videos. Huge organic reach
4. **Reddit** — r/Forex (read the rules, no spam, genuine posts only)
5. **FX Facebook groups** — many have 50K+ members and allow tool posts

### What NOT to do
- Don't post "BUY GBPJPY now" — you're not a signal service
- Don't promise returns or win rates you don't have yet
- Don't spam. One quality post per session beats 10 low effort ones.

---

## HOW FIRST SALES HAPPEN

After 2–3 weeks of consistent posting, you'll get DMs asking:
- "How do I get access to this scanner?"
- "Is there a paid version?"
- "Where can I see live alerts?"

**Your reply:**
> "Scanner access is $50/month. You get:
> - Real-time alerts in Discord + Telegram when setups form
> - Live dashboard showing all current conditions
> - 8 pairs scanned every 60 seconds
> 
> Payment link: [Stripe link]
> DM me after payment for instant access."

That's it. No landing page needed in month one.

---

## YOUR MANUAL ONBOARDING FLOW (takes 5 mins per person)

1. Person pays via Stripe
2. You get email notification from Stripe
3. You go to Discord → assign them the "Member" role (grants `#setups-feed` access)
4. You DM them:

```
Welcome to Flux Scanner ⚡

Your access:
- Alerts channel: #setups-feed (you should see it now)
- Live dashboard: [your Streamlit URL]

Quick note: This is a conditions scanner, not a signal service. 
It tells you WHEN conditions are ripe. YOU decide if you trade.

The setup card shows:
- Range High/Low: the compression zone
- Break Level: where price broke out
- ATR SL/TP ref: reference levels based on current ATR
- Score: 70-79 = moderate, 80-89 = strong, 90+ = prime

Any questions just ask.
```

---

## REALISTIC MONTH ONE NUMBERS

| Scenario | Users | Revenue |
|---|---|---|
| You post inconsistently | 0–2 | $0–100 |
| You post daily, no video | 3–8 | $150–400 |
| You post daily + 2-3 TikToks | 8–20 | $400–1000 |

**$500 in month one is achievable if you post every day.**
**$0 in month one is what happens if you build and don't market.**

The code is done. The only variable now is distribution.

---

## MONTH 2–3 UPGRADES (once you have 10+ paying members)

Priority order:

1. **Win/loss tracking** — add outcome column to Google Sheet, start calculating setup follow-through rate. Show this publicly. Nothing builds trust faster than transparent stats.

2. **Stripe webhook → auto-role** — remove the manual step. Worth doing around 15+ members/month.

3. **Tiered pricing:**
   - $50/month: Discord + Telegram alerts
   - $80/month: Above + dashboard + weekly market structure breakdown

4. **Weekly breakdown post/video** — "Here's every setup the scanner flagged this week and what happened." 15 min of work, massive credibility builder.

5. **Referral:** Give existing members a free month for every referral that converts.

---

## THE ACTUAL RISK

The real risk isn't technical. It's:

1. **You stop posting after 2 weeks** — this is what kills 90% of these projects
2. **The scanner fires too many low-quality setups** — tune the confidence threshold up to 75 minimum if noise is high
3. **You attract people who want signals** — be explicit upfront: scanner, not signals. Filter for the right members early.

If you post daily for 30 days, you will get paying members. That part is nearly guaranteed in the FX community. The question is whether you do the reps.
