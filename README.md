# MailFlow — personalised email sender (Django)

Laboratory Work N2, Variant 6 "Sending Emails with Python".
Author: Andris Zaicevs, group BNA4301.

MailFlow keeps a mailing list of contacts, lets you write one message with
placeholders (`{name}`, `{first_name}`, `{email}`) and automatically sends a
personal copy to every selected recipient.

## Features

- Contacts: add (AJAX, with validation), delete, live search, CSV import with drag & drop
- Compose: placeholder chips, live preview for each recipient, character counter, select all / filter
- Sending: recipients are processed one by one with a live progress bar and log
- Reports: dashboard with animated counters, per-campaign delivery report, Outbox viewer
- Dynamic UI: page-load animation, staggered card reveal, toasts, animated list changes
- Never sends the same campaign to the same address twice; failures are recorded with the error

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Open http://127.0.0.1:8000/. A sample list to import is in `sample_contacts.csv`.

Run the tests:

```powershell
.\.venv\Scripts\python.exe manage.py test mailer -v 2
```

## Where do emails go?

By default no real email leaves the computer: every message is saved as a file in
`sent_mail/` and can be read on the **Outbox** page.

To send real emails through an SMTP server, set environment variables before
`runserver` (for Gmail create an *App Password*; never use the account password):

```powershell
$env:SMTP_HOST = "smtp.gmail.com"
$env:SMTP_PORT = "587"
$env:SMTP_USER = "you@gmail.com"
$env:SMTP_PASSWORD = "<app password>"
$env:MAIL_FROM = "Your Name <you@gmail.com>"
```

## Project structure

```
mailflow/            Django project (settings, root URLs)
mailer/              the app
  models.py          Contact, Campaign, Delivery
  services.py        personalisation, sending, CSV import, outbox reader
  views.py, urls.py  pages + JSON endpoints used by app.js
  templates/mailer/  HTML templates
  tests.py           14 automated tests
static/css/style.css styles and animations
static/js/app.js     dynamic behaviour (AJAX, preview, progress, toasts)
```
