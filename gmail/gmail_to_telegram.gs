/**
 * Job-alert emails -> Telegram.
 *
 * Runs inside the Gmail account that receives the alerts (script.google.com). It reads only
 * emails from the job-alert senders listed below, pulls the vacancies out of each email and
 * sends every vacancy once to the Telegram bot. Setup: see README.md, section "Email alerts".
 */

// Who the alerts come from. Add a sender here to cover another site.
const SENDERS = [
  'jobalerts-noreply@linkedin.com', 'jobs-noreply@linkedin.com', 'jobs-listings@linkedin.com',
  'hr.ge', 'jobs.ge', 'glassdoor.com', 'indeed.com', 'myjobs.ge',
];
const DAYS_BACK = 3;            // how far back each run looks
const DONE_LABEL = 'vacancy-bot-sent';
const FILTER_LINKEDIN = false;  // LinkedIn alerts already follow the saved searches; true = also require an HR title

// Title filters, the same idea as config.json in the main bot.
const INCLUDE = /\bhr\b|\bhrbp\b|human resources|human capital|people (business )?partner|people (and|&) culture|people operations|people ops\b|people experience|people generalist|people specialist|people lead\b|head of people|business partner|employee relations|employee experience|employee engagement|organi[sz]ational development|talent management|talent development|performance management|learning (and|&) development|ადამიანური რესურს|ადამიანური კაპიტალ|პერსონალის მართვ|თანამშრომელთა ურთიერთობ|ორგანიზაციული განვითარებ/i;
const EXCLUDE = /\bintern\b|internship|trainee|\bjunior\b|graduate|assistant|student|სტაჟ|უმცროს|ჯუნიორ|ასისტენტ|director|\bvp\b|vice president|\bchief\b|payroll|engineer|developer|\bsales\b|finance business partner|talent pool|talent community/i;

// Links that point at one vacancy, per site. [site name, pattern with the vacancy id in group 1]
const JOB_LINKS = [
  ['LinkedIn', /linkedin\.com\/(?:comm\/)?jobs\/view\/(?:[^\/?"]*-)?(\d{6,})/i],
  ['hr.ge', /hr\.ge\/announcement\/(\d+)/i],
  ['jobs.ge', /jobs\.ge\/[^"]*[?&]id=(\d+)/i],
  ['myjobs.ge', /myjobs\.ge\/[^"]*\/(\d{4,})/i],
  ['Glassdoor', /glassdoor\.[a-z.]+\/[^"]*(?:jobListingId|jl)=(\d+)/i],
  ['Indeed', /indeed\.com\/[^"]*[?&]jk=([0-9a-f]+)/i],
];

function forwardJobAlerts() {
  const props = PropertiesService.getScriptProperties();
  const token = props.getProperty('TELEGRAM_BOT_TOKEN');
  const chatId = props.getProperty('TELEGRAM_CHAT_ID');
  if (!token || !chatId) throw new Error('Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in Script properties');

  const label = GmailApp.getUserLabelByName(DONE_LABEL) || GmailApp.createLabel(DONE_LABEL);
  const sent = JSON.parse(props.getProperty('SENT_IDS') || '{}');
  const query = 'from:(' + SENDERS.join(' OR ') + ') newer_than:' + DAYS_BACK + 'd -label:' + DONE_LABEL;

  try {
    GmailApp.search(query, 0, 40).forEach(function (thread) {
      thread.getMessages().forEach(function (msg) {
        extractJobs(msg.getBody(), msg.getSubject()).forEach(function (job) {
          const key = job.site + ':' + job.id;
          if (sent[key] || !wanted(job)) return;
          const text = '🆕 <b>' + esc(job.title) + '</b>\n' +
            (job.details ? '🏢 ' + esc(job.details) + '\n' : '') +
            '🔗 <a href="' + esc(job.url) + '">' + esc(job.site) + '</a> (email alert)';
          const res = UrlFetchApp.fetch('https://api.telegram.org/bot' + token + '/sendMessage', {
            method: 'post', muteHttpExceptions: true,
            payload: { chat_id: chatId, text: text, parse_mode: 'HTML', disable_web_page_preview: 'true' },
          });
          if (res.getResponseCode() !== 200) throw new Error('Telegram refused the message: HTTP ' + res.getResponseCode());
          sent[key] = Date.now();
          Utilities.sleep(1100);
        });
      });
      thread.addLabel(label);
    });
  } finally {
    const limit = Date.now() - 60 * 24 * 3600 * 1000;   // remember ids for 60 days
    Object.keys(sent).forEach(function (k) { if (sent[k] < limit) delete sent[k]; });
    props.setProperty('SENT_IDS', JSON.stringify(sent));
  }
}

function wanted(job) {
  if (job.site === 'LinkedIn' && !FILTER_LINKEDIN) return !EXCLUDE.test(job.title);
  return INCLUDE.test(job.title) && !EXCLUDE.test(job.title);
}

/** Finds every vacancy link in the email and the text that goes with it. */
function extractJobs(html, subject) {
  const jobs = {};
  const order = [];
  const re = /<a\b[^>]*href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/gi;
  let m;
  while ((m = re.exec(html)) !== null) {
    const href = m[1].replace(/&amp;/g, '&');
    let site = null, id = null;
    for (let i = 0; i < JOB_LINKS.length; i++) {
      const hit = JOB_LINKS[i][1].exec(href);
      if (hit) { site = JOB_LINKS[i][0]; id = hit[1]; break; }
    }
    if (!site) continue;
    const key = site + ':' + id;
    if (!jobs[key]) {
      jobs[key] = { site: site, id: id, title: '', details: '',
                    url: site === 'LinkedIn' ? 'https://www.linkedin.com/jobs/view/' + id + '/' : href };
      order.push(key);
    }
    const parts = textParts(m[2]);
    if (!parts.length || /^(view job|apply|see all|see more|easy apply|ნახვა)/i.test(parts[0])) continue;
    if (!jobs[key].title) {                      // first linked text is the job title
      jobs[key].title = parts[0];
      if (parts.length > 1) jobs[key].details = parts.slice(1, 3).join(' · ');
    } else if (!jobs[key].details && parts[0] !== jobs[key].title) {
      jobs[key].details = parts.slice(0, 2).join(' · ');  // then company and location
    }
  }
  return order.map(function (k) {
    if (!jobs[k].title) jobs[k].title = subject;
    return jobs[k];
  });
}

/** Text inside a link, split where the email put separate lines. */
function textParts(inner) {
  return inner.replace(/<(?:br|\/p|\/div|\/td|\/tr|\/span|\/h\d)[^>]*>/gi, '\n').replace(/<[^>]+>/g, ' ')
    .replace(/&amp;/g, '&').replace(/&nbsp;/g, ' ').replace(/&#39;|&rsquo;/g, "'").replace(/&middot;|&#183;/g, '·')
    .split('\n').map(function (s) { return s.replace(/\s+/g, ' ').trim(); })
    .filter(function (s) { return s && s !== '·'; });
}

function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
