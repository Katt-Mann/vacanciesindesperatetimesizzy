# Boolean search strings (People Partner / HR Business Partner)

The same job is called different things at different companies. Boolean search finds all of the
names in one go:

| Operator | Meaning |
|---|---|
| `OR` | any of these titles |
| `AND` | all of these must appear |
| `NOT` | leave these out (on Google use a minus sign: `-junior`) |
| `" "` | exact phrase |
| `( )` | group words together |

## How this fits with the bot

- **The bot already works this way.** `include_title` in `config.json` is the OR list of titles and
  `exclude_title` is the NOT list. Add a title there and every site the bot reads is searched for it.
- **LinkedIn:** paste a string below into LinkedIn Jobs, set the filters, and switch on **Set alert**
  (daily, by email). The Gmail script forwards those alert emails to Telegram, so the results arrive
  in the same chat as everything else.
- **Google:** these are for checking by hand. Google cannot be searched on a schedule from the bot.

## LinkedIn Jobs

Paste into the search box. Run each one twice: once with location **Georgia**, once with location
**EMEA** (or **European Union**) and the **Remote** filter on. Date posted: **Past week**.

**1. Core titles**

```
("People Partner" OR "HR Business Partner" OR HRBP OR "People Business Partner" OR "Employee Relations Manager" OR "Employee Relations Specialist") NOT (Intern OR Junior OR Recruiter OR Payroll)
```

**2. Generalist and manager titles**

```
("HR Manager" OR "HR Generalist" OR "Human Resources Manager" OR "People Operations Manager" OR "People and Culture Manager" OR "People & Culture Partner" OR "HR Lead" OR "People Lead") NOT (Intern OR Junior OR Assistant OR Recruiter)
```

**3. By area of work, whatever the title**

```
("Employee Relations" OR "Employee Experience" OR "Organizational Development" OR "Talent Management" OR "Performance Management") AND (HR OR People OR "Human Resources") NOT (Recruiter OR "Talent Acquisition" OR Intern OR Payroll)
```

## Google

These search company career pages directly on the hiring platforms. After searching, click
**Tools → Any time → Past week** so closed roles drop out.

**1. Remote roles on the main platforms**

```
(site:jobs.lever.co OR site:job-boards.greenhouse.io OR site:jobs.ashbyhq.com) ("People Partner" OR "HR Business Partner" OR "HRBP" OR "People Business Partner") ("remote worldwide" OR "work from anywhere" OR "remote EMEA" OR "remote Europe")
```

**2. Generalist titles on more platforms**

```
(site:apply.workable.com OR site:jobs.smartrecruiters.com OR site:jobs.eu.lever.co OR site:job-boards.eu.greenhouse.io) ("HR Manager" OR "HR Generalist" OR "People Operations Manager" OR "Employee Relations") remote (EMEA OR Europe OR worldwide)
```

**3. Roles in Georgia**

```
(site:jobs.lever.co OR site:job-boards.greenhouse.io OR site:jobs.ashbyhq.com OR site:apply.workable.com OR site:jobs.smartrecruiters.com) ("People Partner" OR "HR Business Partner" OR "HR Manager" OR "Human Resources") (Tbilisi OR "Georgia") -Atlanta -"United States"
```

## Adjusting the results

- **Too few results:** remove the last group (the remote part), or add more titles with `OR`.
  On LinkedIn, widen the date to Past month.
- **Too many irrelevant results:** add to the `NOT` group, for example `NOT (Recruiter OR Payroll OR Director)`.
- **Remote roles:** check the eligibility line. "Remote, Europe" sometimes means residents of EU
  countries only.
- **A company keeps turning up in the Google results:** tell the bot about it. If its career page is
  on Lever, Greenhouse or Ashby it can be added to `company_boards` in `config.json`.
