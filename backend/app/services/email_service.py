import asyncio
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional, Tuple

from app.core.config import settings


def is_smtp_configured() -> bool:
    return bool(
        settings.SMTP_HOST
        and settings.SMTP_USER
        and settings.SMTP_PASSWORD
    )


def _send_email_sync(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: Optional[str] = None,
) -> Tuple[bool, str]:
    if not is_smtp_configured():
        return (
            False,
            "SMTP is not configured on the server. Set SMTP_HOST, SMTP_PORT, SMTP_USER, and SMTP_PASSWORD on Render.",
        )

    sender = settings.EMAIL_FROM or settings.SMTP_USER or "noreply@mes.local"
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"Finavenue ExecFlow <{sender}>"
    msg["To"] = to_email
    msg.attach(MIMEText(body_text, "plain", "utf-8"))
    if body_html:
        msg.attach(MIMEText(body_html, "html", "utf-8"))

    try:
        port = int(settings.SMTP_PORT or 587)
        if port == 465:
            with smtplib.SMTP_SSL(settings.SMTP_HOST, port, timeout=15) as server:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.sendmail(sender, [to_email], msg.as_string())
        else:
            with smtplib.SMTP(settings.SMTP_HOST, port, timeout=15) as server:
                server.ehlo()
                server.starttls()
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.sendmail(sender, [to_email], msg.as_string())
        return True, f"Email sent to {to_email}."
    except Exception as e:
        return False, f"Failed to send email to {to_email}: {e}"


async def send_email(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: Optional[str] = None,
) -> Tuple[bool, str]:
    return await asyncio.to_thread(_send_email_sync, to_email, subject, body_text, body_html)


async def send_notification_email(
    to_email: str,
    recipient_name: str,
    title: str,
    message: str,
) -> Tuple[bool, str]:
    body_text = (
        f"Hi {recipient_name},\n\n"
        f"{title}\n"
        f"{message}\n\n"
        f"— Finavenue Management Execution System (ExecFlow)"
    )
    body_html = (
        f"<div style='font-family:Arial,sans-serif;max-width:560px;color:#1e293b;'>"
        f"<h2 style='color:#0f766e;margin-bottom:8px;'>{title}</h2>"
        f"<p>Hi <strong>{recipient_name}</strong>,</p>"
        f"<p style='background:#f8fafc;border:1px solid #e2e8f0;padding:12px;border-radius:8px;'>{message}</p>"
        f"<p style='font-size:12px;color:#64748b;margin-top:20px;'>Finavenue Management Execution System (ExecFlow)</p>"
        f"</div>"
    )
    return await send_email(
        to_email=to_email,
        subject=f"[ExecFlow] {title}",
        body_text=body_text,
        body_html=body_html,
    )
