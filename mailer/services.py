"""Email personalisation and sending logic, kept separate from the views."""

import csv
import io
import re
from email import policy as email_policy
from email.parser import BytesParser
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.utils import timezone
from django.utils.html import escape, linebreaks

from .models import Contact, Delivery

PLACEHOLDER_RE = re.compile(r'\{(name|first_name|email)\}')


def personalize(template, contact):
    """Replace {name}, {first_name} and {email} with the contact's data.

    A regex is used instead of str.format() so that other braces in the
    message (for example code snippets) cannot break the template or read
    object attributes.
    """
    values = {
        'name': contact.name,
        'first_name': contact.first_name,
        'email': contact.email,
    }
    return PLACEHOLDER_RE.sub(lambda m: values[m.group(1)], template)


def build_message(campaign, contact):
    subject = personalize(campaign.subject, contact)
    text = personalize(campaign.body, contact)
    html = (
        '<div style="font-family:Segoe UI,Arial,sans-serif;font-size:15px;color:#1f2937">'
        f'{linebreaks(escape(text))}'
        '<hr style="border:none;border-top:1px solid #e5e7eb">'
        '<p style="color:#6b7280;font-size:12px">Sent with MailFlow</p></div>'
    )
    message = EmailMultiAlternatives(
        subject=subject,
        body=text,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[f'{contact.name} <{contact.email}>'],
    )
    message.attach_alternative(html, 'text/html')
    return message


def send_to_contact(campaign, contact):
    """Send one personalised email and record the result."""
    try:
        build_message(campaign, contact).send()
    except Exception as exc:  # SMTP errors, timeouts, bad addresses...
        return Delivery.objects.create(
            campaign=campaign, name=contact.name, email=contact.email,
            status=Delivery.FAILED, error=str(exc)[:500],
        )
    return Delivery.objects.create(
        campaign=campaign, name=contact.name, email=contact.email, status=Delivery.SENT,
    )


def read_outbox(limit=30):
    """Parse the newest .eml/.log files written by the file-based backend.

    Each file holds one or more messages separated by a line of dashes.
    """
    options = settings.MAILERS['default'].get('OPTIONS', {})
    folder = options.get('file_path')
    if not folder or not Path(folder).is_dir():
        return []
    files = sorted(Path(folder).glob('*.log'), key=lambda p: p.stat().st_mtime, reverse=True)
    emails = []
    for path in files:
        chunks = path.read_bytes().split(b'\n' + b'-' * 79 + b'\n')
        for chunk in chunks:
            if not chunk.strip():
                continue
            msg = BytesParser(policy=email_policy.default).parsebytes(chunk.strip() + b'\n')
            text_part = msg.get_body(preferencelist=('plain',))
            date = msg['date']
            emails.append({
                'subject': msg['subject'],
                'to': msg['to'],
                'date': timezone.localtime(date.datetime) if date else None,
                'body': text_part.get_content() if text_part else '',
                'file': path.name,
            })
            if len(emails) >= limit:
                return emails
    return emails


def import_contacts_csv(uploaded_file):
    """Import rows of "name,email" (header row optional).

    Returns (created, skipped) counts. Existing addresses are skipped.
    """
    raw = uploaded_file.read()
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp1257', errors='replace')

    created = skipped = 0
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 2:
            skipped += 1
            continue
        name, email = row[0].strip(), row[1].strip().lower()
        if email == 'email':  # header row
            continue
        try:
            validate_email(email)
        except ValidationError:
            skipped += 1
            continue
        _, was_created = Contact.objects.get_or_create(
            email=email, defaults={'name': name or email.split('@')[0]}
        )
        if was_created:
            created += 1
        else:
            skipped += 1
    return created, skipped
