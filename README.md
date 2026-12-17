# Vacancy alerts to Telegram (HR Business Partner / People Partner)

Checks vacancy sites twice a day (09:07 and 18:07 Tbilisi time) and sends matching HR vacancies
to a Telegram bot. The first run sends everything posted in the last 30 days in a few grouped
messages; after that each new vacancy arrives as its own message, once.

## What it looks for

Titles around: People Partner, HR Business Partner, Employee Relations, HR Manager, HR Generalist,
HR Specialist, HR Operations, People Operations, People & Culture, Head of HR, Organisational
Development, Talent Management, Learning & Development (English and Georgian titles).

Skipped: intern, junior and assistant roles, coordinator and administrator roles, director level and
above, recruiting-only roles, payroll and compensation roles, and roles that need another language.

Everything is a word list in `config.json`; edit it to widen or narrow the results.

## Sites covered

| Site | Scope | How it is read |
|---|---|---|
| jobs.ge | Georgia | administration category and search pages |
| hr.ge | Georgia | search results pages |
| Jobicy, Remote OK, Remotive, Working Nomads | remote | public APIs |
| We Work Remotely | remote | public RSS feed |
| RemJobs | remote, open to Georgia | role pages listed in `config.json`; only the newest roles on each page are public |
| Terac | remote paid gigs (interviews, surveys, AI-training projects) | public opportunities page; gigs, not jobs |
| 59 company career pages (Canonical, GitLab, Wolt, Playson, Preply and others) | Georgia or remote | public career-page feeds |
| LinkedIn and other alert emails | any | job-alert emails in Gmail (see below) |

Remote roles are kept only when the posting says it is open worldwide, to EMEA, or to Georgia (the country).
Roles that state no region, or only Europe, are dropped; set `remote_allow_unstated` to `true` in `config.json`
to keep the unstated ones. Company career pages keep a role when it is in Georgia or remote for those regions,
and look back 180 days on the first run because companies keep roles open longer.

Postings written in, or asking for, a language other than English or Georgian are dropped (`languages_blocked`).
The check reads the title everywhere and the description where the site provides one.

## Setup (once)

1. Create a GitHub repository and upload everything in this folder, including the hidden
   `.github` folder (it holds the schedule).
2. **Settings → Secrets and variables → Actions → New repository secret**. Add:
   - `TELEGRAM_BOT_TOKEN`: the token from @BotFather
   - `TELEGRAM_CHAT_ID`: the chat ID
3. **Actions** tab → enable workflows if asked → **Vacancy alerts** → **Run workflow** to test.

`data/seen.json` remembers what was already sent; the workflow saves it after each run.
GitHub pauses schedules in repositories with no activity for 60 days; the saved file counts as
activity, so it keeps running.

## Email alerts (LinkedIn and others)

LinkedIn does not allow automated reading of its site, so its vacancies come through LinkedIn's
own job-alert emails. The same script also reads alert emails from hr.ge, jobs.ge, Glassdoor and
Indeed.

1. On LinkedIn, save job searches with alerts by email (for example "HR Business Partner" in
   Georgia, "People Partner" remote in EMEA), daily.
2. Open https://script.google.com signed in to the Gmail account that gets the alerts.
   **New project**, delete the sample code, paste in `gmail/gmail_to_telegram.gs`.
3. **Project settings → Script properties**: add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
4. **Triggers → Add trigger**: function `forwardJobAlerts`, time-driven, hour timer, every hour.
   Approve the Gmail permission when asked.

Processed emails get the Gmail label `vacancy-bot-sent`. To cover another sender, add it to
`SENDERS` at the top of the script.

## Run locally

    TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... python -m vacancy_bot.main
    python -m vacancy_bot.main --dry-run     # print matches, send nothing
