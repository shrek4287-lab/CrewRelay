"""Transactional account email. Secrets stay on the server."""
import os
import smtplib
import ssl
import httpx
from email.message import EmailMessage


def email_provider():
    # Backwards-compatible defaults for installations that already use SMTP.
    provider = os.getenv('EMAIL_PROVIDER', '').strip().lower()
    if not provider:
        if os.getenv('RESEND_API_KEY'):
            provider = 'resend'
        elif os.getenv('SMTP_HOST'):
            provider = 'smtp'
    return provider


def email_ready():
    provider = email_provider()
    if provider == 'resend':
        return bool(os.getenv('RESEND_API_KEY') and os.getenv('EMAIL_FROM'))
    if provider == 'smtp':
        return all(os.getenv(k) for k in ('SMTP_HOST', 'SMTP_USER', 'SMTP_PASSWORD', 'SMTP_FROM'))
    return False


def send(email, subject, body, *, pdf=None, filename=None):
    if not email_ready():
        raise RuntimeError('Email delivery is not configured')
    if email_provider() == 'resend':
        # Use the provider over HTTPS (works on hosts blocking outbound SMTP).
        payload={'from':os.environ['EMAIL_FROM'],'to':[email],'subject':subject,'text':body}
        if pdf:
            import base64
            payload['attachments']=[{'filename':filename,'content':base64.b64encode(pdf).decode('ascii')}]
        with httpx.Client(timeout=12.0, follow_redirects=False) as client:
            response = client.post('https://api.resend.com/emails',
                headers={'Authorization': 'Bearer ' + os.environ['RESEND_API_KEY']},
                json=payload)
            response.raise_for_status()
            if not response.json().get('id'):
                raise RuntimeError('Email provider returned no message ID')
        return
    msg = EmailMessage()
    msg['From'] = os.environ['SMTP_FROM']
    msg['To'] = email
    msg['Subject'] = subject
    msg.set_content(body)
    if pdf:
        msg.add_attachment(pdf,maintype="application",subtype="pdf",filename=filename)
    port = int(os.getenv('SMTP_PORT', '587'))
    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(os.environ['SMTP_HOST'], port, timeout=12, context=context) as s:
            s.login(os.environ['SMTP_USER'], os.environ['SMTP_PASSWORD'])
            s.send_message(msg)
    else:
        with smtplib.SMTP(os.environ['SMTP_HOST'], port, timeout=12) as s:
            s.ehlo()
            s.starttls(context=context)
            s.ehlo()
            s.login(os.environ['SMTP_USER'], os.environ['SMTP_PASSWORD'])
            s.send_message(msg)
