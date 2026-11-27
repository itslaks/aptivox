import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from app.config import get_settings

logger = logging.getLogger("skilltest.email")


def send_email(to_email: str, subject: str, html_body: str, text_body: str = "") -> bool:
    settings = get_settings()
    if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASS:
        logger.info("[EMAIL MOCK] To=%s | Subject=%s\n%s", to_email, subject, text_body or html_body)
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM or settings.SMTP_USER
    msg["To"] = to_email

    if text_body:
        msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
            server.ehlo()
            if settings.SMTP_PORT in (587, 25):
                server.starttls()
                server.ehlo()
            server.login(settings.SMTP_USER, settings.SMTP_PASS)
            server.sendmail(msg["From"], [to_email], msg.as_string())
        return True
    except Exception as exc:
        logger.warning("SMTP send failed for %s: %s", to_email, exc)
        return False


def send_verification_email(to_email: str, verify_url: str, role: str) -> bool:
    subject = "Verify your SkillTest account"
    text_body = (
        f"Your {role} account has been created on SkillTest.\n"
        f"Confirm your email address by visiting:\n{verify_url}\n"
    )
    html_body = f"""
    <div style="font-family: sans-serif; max-width: 520px; margin: 0 auto; color: #111318;">
      <h2>Confirm your SkillTest email</h2>
      <p>Your {role} account is ready for email confirmation.</p>
      <p><a href="{verify_url}" style="display:inline-block;padding:10px 16px;background:#28b872;color:#05140c;text-decoration:none;border-radius:6px;font-weight:600;">Confirm Email</a></p>
      <p style="font-size:12px;color:#555;">Or copy this link: {verify_url}</p>
    </div>
    """
    return send_email(to_email, subject, html_body, text_body)


def send_otp_email(to_email: str, code: str) -> bool:
    subject = f"Your SkillTest login code: {code}"
    text_body = f"Your 6-digit login code is: {code}\nIt expires in 10 minutes."
    html_body = f"""
    <div style="font-family: sans-serif; max-width: 480px; margin: 0 auto; color: #111318;">
      <h2>Sign in to SkillTest</h2>
      <p>Enter this 6-digit verification code to continue:</p>
      <div style="font-family: monospace; font-size: 28px; font-weight: 700; letter-spacing: 6px; padding: 12px 16px; background: #f4f5f7; border-radius: 6px; display: inline-block;">
        {code}
      </div>
      <p style="font-size: 12px; color: #555; margin-top: 16px;">This code expires in 10 minutes.</p>
    </div>
    """
    return send_email(to_email, subject, html_body, text_body)


def send_scorecard_email(
    to_email: str,
    candidate_name: str,
    challenge_title: str,
    report: dict,
) -> bool:
    status_label = "PASSED" if report.get("passed") else "FAILED"
    subject = f"SkillTest Report: {challenge_title} ({report['total_score']}/100 - {status_label})"
    tips_html = "".join(f"<li>{tip}</li>" for tip in report.get("personalized_tips", []))
    text_body = (
        f"Hi {candidate_name},\n\n"
        f"Assessment: {challenge_title}\n"
        f"Outcome: {status_label} ({report['total_score']}/100)\n\n"
        f"- {report['prompt_quality_reason']}\n"
        f"- {report['prompt_improvement_reason']}\n"
        f"- {report['test_cases_reason']}\n"
        f"- {report['debug_reason']}\n\n"
        f"Token Efficiency (Informational): {report['token_efficiency_rating']} - {report['token_efficiency_analysis']}\n"
    )
    html_body = f"""
    <div style="font-family: sans-serif; max-width: 600px; margin: 0 auto; color: #111318;">
      <h2>Assessment Report: {challenge_title}</h2>
      <p><strong>Result:</strong> {status_label} ({report['total_score']}/100)</p>
      <ul>
        <li>{report['prompt_quality_reason']}</li>
        <li>{report['prompt_improvement_reason']}</li>
        <li>{report['test_cases_reason']}</li>
        <li>{report['debug_reason']}</li>
      </ul>
      <p><strong>Token Efficiency:</strong> {report['token_efficiency_rating']} ({report['token_efficiency_analysis']})</p>
      <h3>Personalized AI Tips</h3>
      <ul>{tips_html}</ul>
    </div>
    """
    return send_email(to_email, subject, html_body, text_body)
