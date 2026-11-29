I built a free app that tells you if what you ate today was actually healthy, and what to eat next.

Most calorie apps stop at showing numbers. You log your food, get a pile of charts, and are left to work out what they mean.

So I built PlateWise.

You log what you eat (type it, say it, scan a barcode or snap a photo). Then you get:
→ A 0-100 health score, with the reasons ("Sodium is high: instant noodles and fries are the usual cause")
→ "Eat next" suggestions for the nutrients you're short on
→ A free coach chat. Ask "Indian dinner ideas" and get real dishes sized to the calories you have left. Add "same but vegetarian and light" and it remembers

I compared it with MyFitnessPal, Cronometer and Healthify. What I noticed:
• Most show numbers and leave the interpretation to you
• Many keep the coach and deeper analysis behind a subscription
• Home-cooked Indian meals and portions are often missing or off

PlateWise is free, has no ads, and you can export or delete your data in one click.

To be honest about what it isn't: it's not a replacement for those apps. No native mobile app, a smaller food database, no human dietitians. It's an MVP built to test one idea: explain the "why", then say what to do next.

Under the hood: React, FastAPI (Python), Neon Postgres, deployed on Render. Food data from USDA and Open Food Facts. I built it with Claude Code, and the AI parts are optional.

Try it (use "Try the demo", no sign-up): https://platewise-web.onrender.com
Code: https://github.com/dogiemagi/PlateWise

The first load can take up to a minute because it runs on a free tier.

What would you want an app like this to tell you?

#BuildInPublic #HealthTech #React #FastAPI #Python #PostgreSQL #WebDevelopment

---
IMAGE ORDER (LinkedIn multi-image post)
1. 1-welcome-and-demo.png
2. 2-today-dashboard.png
3. 3-health-score-and-verdict.png
4. 4-coach-indian-dinner.png
5. 5-describe-your-meal.png
6. 6-phone-dark-theme.png

ALT TEXT (add when uploading)
1. PlateWise welcome page with a sign-up form and a Try the demo button.
2. Daily dashboard showing calories left, protein, carbs, fat, water and a 7-day streak.
3. Health score of 77 out of 100 with a verdict list and nutrient gaps with food suggestions.
4. Chat where the coach suggests Indian dinner ideas, then adjusts them to vegetarian and light.
5. Typing "2 idli, sambar and a cup of chai, 10 almonds" and reviewing the foods found, with a portion warning.
6. The app on a phone in dark mode with the Berry theme.

TIP: LinkedIn tends to show posts with links in the body to fewer people. Many people put the two links in the first comment instead and write "Links in the comments" in the post.
