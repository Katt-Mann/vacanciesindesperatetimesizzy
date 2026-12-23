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

Remote roles are kept only when the posting says it is open worldwide, to EMEA, to Europe, or to Georgia (the country).
Office-based and hybrid roles abroad, and roles that need relocation, are dropped (`onsite_block`).
Roles that state no region are dropped; set `remote_allow_unstated` to `true` in `config.json` to keep them.
Company career pages keep a role when it is in Georgia or remote for those regions, and look back 180 days
on the first run because companies keep roles open longer.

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

## Application tracker (daily summary)

`gmail/application_tracker.gs` sends one Telegram message every morning at 9:00: how many jobs
you applied to today, in the last 7 days and in the last 30 days, then how many were rejected, are
in progress, reached an interview or have no reply, with the list. It reads the Gmail account you
apply from (LinkedIn "application was sent" emails, company confirmations and rejections, and
emails you sent with your CV). It only reads; it never changes your email.

1. Open the same Apps Script project as the email alerts script (it reuses its Script properties).
2. **+ (Add a file) → Script**, name it `application_tracker`, paste in `gmail/application_tracker.gs`, save.
3. **Project settings**: set the time zone to `(GMT+04:00) Tbilisi`.
4. Pick `sendApplicationSummary` in the function list and press **Run** once to test (approve the
   permissions when asked). The summary should arrive in Telegram.
5. Pick `setupDailyApplicationSummary` and press **Run** once. This creates the daily 9:00 trigger.

Statuses come from word lists at the top of the file. If news about an application reaches another
inbox, add the company to `STATUS_OVERRIDES` (for example `'TBC Bank': 'Interview'`).

## Run locally

    TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... python -m vacancy_bot.main
    python -m vacancy_bot.main --dry-run     # print matches, send nothing

## Boolean search strings

Ready-to-copy search strings for LinkedIn Jobs and Google, and how they fit with the bot, are in [BOOLEAN_SEARCH.md](BOOLEAN_SEARCH.md).
