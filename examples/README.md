# Example data

All three CSV files are synthetic exports written for this repository. They use
invented account names (`studio-notes`, `launch-desk`, `weekly-notes`), invented
post IDs and invented metrics. They do not describe a real person, brand or
client, and contain no contact values, emails, phone numbers or URLs.

- `creator-week.csv` — 12 short-video posts for one account, with a clear
  video-and-question over-performer and a long text post that under-performed.
- `product-launch.csv` — 10 feed posts for one account, with a carousel
  checklist over-performer and a long late-night text post under-performer.
- `newsletter-digest.csv` — 9 newsletter issues for one account, with a
  question-led issue over-performing and an archive-style issue under-performing.

Each file exercises the same columns: `post_id`, `account`, `platform`,
`posted_at`, `format`, `views`, `likes`, `comments`, `saves`, `shares`, `reach`,
`follower_delta`, `caption`.
