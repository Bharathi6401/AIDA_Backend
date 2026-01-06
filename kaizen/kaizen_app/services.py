import smtplib
import ssl
import json
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from django.db import connection

class EmailNotificationService:
    """Service for sending email notifications (RAW SQL)."""

    @staticmethod
    def is_enabled():
        """Check if email notifications are enabled."""
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT enabled, config
                    FROM notificationsetting
                    WHERE channel = %s
                    LIMIT 1
                """, ['EMAIL'])

                row = cursor.fetchone()

                if not row:
                    return False

                enabled, config = row
                return bool(enabled and config)

        except Exception:
            return False

    @staticmethod
    def get_config():
        """Get email configuration."""
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT enabled, config
                    FROM notificationsetting
                    WHERE channel = %s
                    LIMIT 1
                """, ['EMAIL'])

                row = cursor.fetchone()

                if not row:
                    return None

                enabled, config = row
                return config if enabled else None

        except Exception:
            return None

    @classmethod
    def send_email(cls, to_email, subject, body, html_body=None):
        """Send an email notification."""
        if not cls.is_enabled():
            return {'success': False, 'error': 'Email notifications are disabled'}

        config = cls.get_config()
        if not config:
            return {'success': False, 'error': 'Email configuration not found'}

        try:
            smtp_host = config.get('smtp_host', '')
            smtp_port = int(config.get('smtp_port', 587))
            sender_email = config.get('sender_email', '')
            sender_name = config.get('sender_name', 'KaizenFlow')
            username = config.get('username', '')
            password = config.get('password', '')
            use_tls = config.get('use_tls', True)

            message = MIMEMultipart('alternative')
            message['Subject'] = subject
            message['From'] = f"{sender_name} <{sender_email}>"
            message['To'] = to_email

            message.attach(MIMEText(body, 'plain'))

            if html_body:
                message.attach(MIMEText(html_body, 'html'))

            if use_tls:
                context = ssl.create_default_context()
                with smtplib.SMTP(smtp_host, smtp_port) as server:
                    server.starttls(context=context)
                    server.login(username, password)
                    server.sendmail(sender_email, to_email, message.as_string())
            else:
                with smtplib.SMTP(smtp_host, smtp_port) as server:
                    server.login(username, password)
                    server.sendmail(sender_email, to_email, message.as_string())

            return {'success': True, 'message': f'Email sent to {to_email}'}

        except Exception as e:
            return {'success': False, 'error': str(e)}

    @classmethod
    def test_connection(cls, to_email):
        """Test email connection by sending a test email."""
        return cls.send_email(
            to_email=to_email,
            subject='KaizenFlow - Test Email',
            body='This is a test email from KaizenFlow notification system.',
            html_body='<h2>KaizenFlow Test Email</h2><p>Email configuration is working correctly.</p>'
        )

class WhatsAppNotificationService:
    """Service for sending WhatsApp notifications (RAW SQL)."""

    @staticmethod
    def is_enabled():
        """Check if WhatsApp notifications are enabled."""
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT enabled, config
                    FROM notificationsetting
                    WHERE channel = %s
                    LIMIT 1
                """, ['WHATSAPP'])

                row = cursor.fetchone()
                if not row:
                    return False

                enabled, config = row
                return bool(enabled and config)

        except Exception:
            return False

    @staticmethod
    def get_config():
        """Get WhatsApp configuration."""
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT enabled, config
                    FROM notificationsetting
                    WHERE channel = %s
                    LIMIT 1
                """, ['WHATSAPP'])

                row = cursor.fetchone()
                if not row:
                    return None

                enabled, config = row
                return config if enabled else None

        except Exception:
            return None

    @classmethod
    def send_message(cls, to_number, message):
        """Send a WhatsApp message."""
        if not cls.is_enabled():
            return {'success': False, 'error': 'WhatsApp notifications are disabled'}

        config = cls.get_config()
        if not config:
            return {'success': False, 'error': 'WhatsApp configuration not found'}

        # MySQL safety (JSON may come as string)
        if isinstance(config, str):
            config = json.loads(config)

        try:
            provider = config.get('provider', 'twilio')
            api_url = config.get('api_url', '')
            account_sid = config.get('account_sid', '')
            auth_token = config.get('auth_token', '')
            sender_number = config.get('sender_number', '')
            default_country_code = config.get('default_country_code', '+91')

            if not to_number.startswith('+'):
                to_number = default_country_code + to_number

            if provider.lower() == 'twilio':
                return cls._send_via_twilio(
                    api_url, account_sid, auth_token,
                    sender_number, to_number, message
                )

            elif provider.lower() == 'meta':
                return cls._send_via_meta(
                    api_url, auth_token,
                    sender_number, to_number, message
                )

            else:
                return cls._send_via_generic(
                    api_url, auth_token,
                    sender_number, to_number, message
                )

        except Exception as e:
            return {'success': False, 'error': str(e)}

    # ---------------- PROVIDERS ---------------- #

    @staticmethod
    def _send_via_twilio(api_url, account_sid, auth_token, sender_number, to_number, message):
        try:
            url = api_url or f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"

            response = requests.post(
                url,
                auth=(account_sid, auth_token),
                data={
                    'From': f'whatsapp:{sender_number}',
                    'To': f'whatsapp:{to_number}',
                    'Body': message
                },
                timeout=30
            )

            if response.status_code in (200, 201):
                return {'success': True, 'message': f'WhatsApp message sent to {to_number}'}
            else:
                return {'success': False, 'error': f'Twilio error: {response.text}'}

        except Exception as e:
            return {'success': False, 'error': str(e)}

    @staticmethod
    def _send_via_meta(api_url, auth_token, sender_number, to_number, message):
        try:
            url = api_url or f"https://graph.facebook.com/v17.0/{sender_number}/messages"

            headers = {
                'Authorization': f'Bearer {auth_token}',
                'Content-Type': 'application/json'
            }

            payload = {
                'messaging_product': 'whatsapp',
                'to': to_number.replace('+', ''),
                'type': 'text',
                'text': {'body': message}
            }

            response = requests.post(url, headers=headers, json=payload, timeout=30)

            if response.status_code in (200, 201):
                return {'success': True, 'message': f'WhatsApp message sent to {to_number}'}
            else:
                return {'success': False, 'error': f'Meta API error: {response.text}'}

        except Exception as e:
            return {'success': False, 'error': str(e)}

    @staticmethod
    def _send_via_generic(api_url, auth_token, sender_number, to_number, message):
        try:
            headers = {
                'Authorization': f'Bearer {auth_token}',
                'Content-Type': 'application/json'
            }

            payload = {
                'from': sender_number,
                'to': to_number,
                'message': message
            }

            response = requests.post(api_url, headers=headers, json=payload, timeout=30)

            if response.status_code in (200, 201):
                return {'success': True, 'message': f'WhatsApp message sent to {to_number}'}
            else:
                return {'success': False, 'error': f'API error: {response.text}'}

        except Exception as e:
            return {'success': False, 'error': str(e)}

    @classmethod
    def test_connection(cls, to_number):
        return cls.send_message(
            to_number=to_number,
            message='This is a test message from KaizenFlow notification system.'
        )

class NotificationService:
    """Unified notification service that handles all channels."""

    @classmethod
    def send_notification(cls, user, subject, message, html_message=None):
        """
        Send notification via all enabled channels.
        Assumes:
        - user.email
        - user.phone_number
        """
        results = {}

        # EMAIL
        if EmailNotificationService.is_enabled() and getattr(user, 'email', None):
            results['email'] = EmailNotificationService.send_email(
                to_email=user.email,
                subject=subject,
                body=message,
                html_body=html_message
            )

        # WHATSAPP
        if (
            WhatsAppNotificationService.is_enabled()
            and hasattr(user, 'phone_number')
            and user.phone_number
        ):
            results['whatsapp'] = WhatsAppNotificationService.send_message(
                to_number=user.phone_number,
                message=f"{subject}\n\n{message}"
            )

        return results
