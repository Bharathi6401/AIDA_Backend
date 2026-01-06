from rest_framework.views import APIView
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from django.utils import timezone
import json
from django.db import connection, transaction
from .services import EmailNotificationService, WhatsAppNotificationService


class AuditLogListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        request_id = request.query_params.get('request_id')
        action = request.query_params.get('action')

        sql = """
            SELECT
                a.id,
                a.kaizen_request_id,
                k.request_id AS request_identifier,
                a.user_id,
                u.first_name || ' ' || u.last_name AS user_name,
                a.action,
                a.details,
                a.created_at
            FROM audit_auditlog a
            JOIN auth_user u ON a.user_id = u.id
            JOIN kaizen_requests_kaizenrequest k ON a.kaizen_request_id = k.id
            WHERE 1=1
        """
        params = []

        if request_id:
            sql += " AND k.request_id = %s"
            params.append(request_id)

        if action:
            sql += " AND a.action = %s"
            params.append(action)

        sql += " ORDER BY a.created_at DESC LIMIT 100"

        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            columns = [col[0] for col in cursor.description]
            logs = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return Response(logs)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_settings(request):
    import json
    from django.db import connection

    flat_settings = {}

    # 🔹 RAW SQL QUERY
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT key, value
            FROM core_setting
        """)
        rows = cursor.fetchall()

    # 🔹 Same processing logic as ORM version
    for key, value in rows:
        try:
            flat_settings[key] = json.loads(value) if value else value
        except (json.JSONDecodeError, TypeError):
            flat_settings[key] = value

    # 🔹 Reconstruct nested structure from flat key-value pairs
    result = {}
    for key, value in flat_settings.items():
        parts = key.split('.')
        current = result
        for part in parts[:-1]:
            if part not in current:
                current[part] = {}
            current = current[part]
        current[parts[-1]] = value

    return Response(result)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def update_setting(request):
    from django.db import connection
    import json

    if request.user.role != 'ADMIN':
        return Response({'error': 'Unauthorized'}, status=403)

    key = request.data.get('key')
    value = request.data.get('value')

    if not key:
        return Response({'error': 'Key is required'}, status=400)

    # Convert value to JSON string for consistent storage
    if value is not None and not isinstance(value, str):
        value = json.dumps(value)

    with connection.cursor() as cursor:
        # 🔹 Check if key exists
        cursor.execute("""
            SELECT id
            FROM core_setting
            WHERE key = %s
        """, [key])

        row = cursor.fetchone()

        if row:
            # 🔹 UPDATE
            cursor.execute("""
                UPDATE core_setting
                SET value = %s,
                    updated_at = NOW()
                WHERE key = %s
                RETURNING id, key, value, updated_at
            """, [value, key])
        else:
            # 🔹 INSERT
            cursor.execute("""
                INSERT INTO core_setting (key, value, updated_at)
                VALUES (%s, %s, NOW())
                RETURNING id, key, value, updated_at
            """, [key, value])

        setting_row = cursor.fetchone()

    # 🔹 Serialize manually (since ORM instance not used)
    setting_data = {
        "key": setting_row[1],
        "value": setting_row[2],
        "updated_at": setting_row[3]
    }

    return Response(setting_data)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_notification_settings(request):
    """Get all notification settings (Admin only)."""
    
    if request.user.role != 'ADMIN':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    now = timezone.now()

    with connection.cursor() as cursor:

        # 🔹 EMAIL get_or_create
        cursor.execute("""
            INSERT INTO core_notificationsetting (channel, enabled, config, updated_at)
            VALUES ('EMAIL', FALSE, '{}'::jsonb, %s)
            ON CONFLICT (channel)
            DO UPDATE SET channel = EXCLUDED.channel
            RETURNING id, enabled, config, updated_at, updated_by_id;
        """, [now])

        email_row = cursor.fetchone()

        # 🔹 WHATSAPP get_or_create
        cursor.execute("""
            INSERT INTO core_notificationsetting (channel, enabled, config, updated_at)
            VALUES ('WHATSAPP', FALSE, '{}'::jsonb, %s)
            ON CONFLICT (channel)
            DO UPDATE SET channel = EXCLUDED.channel
            RETURNING id, enabled, config, updated_at, updated_by_id;
        """, [now])

        whatsapp_row = cursor.fetchone()

        # 🔹 Fetch updated_by full names
        user_ids = [row[4] for row in [email_row, whatsapp_row] if row[4]]

        users = {}
        if user_ids:
            cursor.execute("""
                SELECT id, first_name, last_name
                FROM auth_user
                WHERE id IN %s
            """, [tuple(user_ids)])

            for uid, first, last in cursor.fetchall():
                users[uid] = f"{first} {last}".strip()

    # 🔹 Build response (same as ORM)
    response = {
        'email': {
            'enabled': email_row[1],
            'config': email_row[2],  # masking happens in model normally
            'updated_at': email_row[3],
            'updated_by': users.get(email_row[4])
        },
        'whatsapp': {
            'enabled': whatsapp_row[1],
            'config': whatsapp_row[2],
            'updated_at': whatsapp_row[3],
            'updated_by': users.get(whatsapp_row[4])
        }
    }

    return Response(response)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def save_email_settings(request):
    """Save email notification settings (Admin only)."""
    

    if request.user.role != 'ADMIN':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    enabled = request.data.get('enabled', False)
    config = request.data.get('config', {})

    now = timezone.now()
    user_id = request.user.id
    ip_address = request.META.get('REMOTE_ADDR')

    with transaction.atomic():
        with connection.cursor() as cursor:

            # ------------------------------------------------------------------
            # 1️⃣ GET OR CREATE EMAIL SETTING (UPSERT)
            # ------------------------------------------------------------------
            cursor.execute("""
                INSERT INTO core_notificationsetting
                    (channel, enabled, config, created_by_id, updated_by_id, updated_at)
                VALUES
                    ('EMAIL', FALSE, '{}'::jsonb, %s, %s, %s)
                ON CONFLICT (channel)
                DO UPDATE SET channel = EXCLUDED.channel
                RETURNING
                    id, enabled, config, created_by_id;
            """, [user_id, user_id, now])

            setting_id, old_enabled, old_config, created_by_id = cursor.fetchone()
            old_config = old_config or {}

            # ------------------------------------------------------------------
            # 2️⃣ MERGE CONFIG (MASKED VALUES SKIPPED)
            # ------------------------------------------------------------------
            new_config = dict(old_config)

            if isinstance(config, dict):
                for key, value in config.items():
                    if value is not None and not (
                        isinstance(value, str) and value.startswith('••••')
                    ):
                        new_config[key] = value

            # ------------------------------------------------------------------
            # 3️⃣ UPDATE SETTING
            # ------------------------------------------------------------------
            cursor.execute("""
                UPDATE core_notificationsetting
                SET
                    enabled = %s,
                    config = %s::jsonb,
                    updated_by_id = %s,
                    updated_at = %s
                WHERE id = %s
                RETURNING enabled, config;
            """, [
                enabled,
                json.dumps(new_config),
                user_id,
                now,
                setting_id
            ])

            new_enabled, final_config = cursor.fetchone()

            # ------------------------------------------------------------------
            # 4️⃣ CREATE AUDIT LOG
            # ------------------------------------------------------------------
            cursor.execute("""
                INSERT INTO audit_auditlog
                    (user_id, action, details, ip_address, created_at)
                VALUES
                    (%s, %s, %s::jsonb, %s, %s);
            """, [
                user_id,
                'EMAIL_SETTINGS_UPDATED',
                json.dumps({
                    'enabled_changed': old_enabled != new_enabled,
                    'old_enabled': old_enabled,
                    'new_enabled': new_enabled,
                    'config_updated': old_config != final_config
                }),
                ip_address,
                now
            ])

    # ----------------------------------------------------------------------
    # 5️⃣ MASK CONFIG (MODEL METHOD LOGIC DONE IN PYTHON)
    # ----------------------------------------------------------------------
    masked_config = {}
    for k, v in (final_config or {}).items():
        if isinstance(v, str) and len(v) > 4:
            masked_config[k] = '••••' + v[-4:]
        else:
            masked_config[k] = v

    return Response({
        'success': True,
        'enabled': new_enabled,
        'config': masked_config
    })

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def save_whatsapp_settings(request):
    """Save WhatsApp notification settings (Admin only)."""
    
    if request.user.role != 'ADMIN':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    enabled = request.data.get('enabled', False)
    config = request.data.get('config', {})

    now = timezone.now()
    user_id = request.user.id
    ip_address = request.META.get('REMOTE_ADDR')

    with transaction.atomic():
        with connection.cursor() as cursor:

            # ------------------------------------------------------------------
            # 1️⃣ GET OR CREATE WHATSAPP SETTING (UPSERT)
            # ------------------------------------------------------------------
            cursor.execute("""
                INSERT INTO core_notificationsetting
                    (channel, enabled, config, created_by_id, updated_by_id, updated_at)
                VALUES
                    ('WHATSAPP', FALSE, '{}'::jsonb, %s, %s, %s)
                ON CONFLICT (channel)
                DO UPDATE SET channel = EXCLUDED.channel
                RETURNING
                    id, enabled, config, created_by_id;
            """, [user_id, user_id, now])

            setting_id, old_enabled, old_config, created_by_id = cursor.fetchone()
            old_config = old_config or {}

            # ------------------------------------------------------------------
            # 2️⃣ MERGE CONFIG (IGNORE MASKED VALUES)
            # ------------------------------------------------------------------
            new_config = dict(old_config)

            if isinstance(config, dict):
                for key, value in config.items():
                    if value is not None and not (
                        isinstance(value, str) and value.startswith('••••')
                    ):
                        new_config[key] = value

            # ------------------------------------------------------------------
            # 3️⃣ UPDATE SETTING
            # ------------------------------------------------------------------
            cursor.execute("""
                UPDATE core_notificationsetting
                SET
                    enabled = %s,
                    config = %s::jsonb,
                    updated_by_id = %s,
                    updated_at = %s
                WHERE id = %s
                RETURNING enabled, config;
            """, [
                enabled,
                json.dumps(new_config),
                user_id,
                now,
                setting_id
            ])

            new_enabled, final_config = cursor.fetchone()

            # ------------------------------------------------------------------
            # 4️⃣ CREATE AUDIT LOG
            # ------------------------------------------------------------------
            cursor.execute("""
                INSERT INTO audit_auditlog
                    (user_id, action, details, ip_address, created_at)
                VALUES
                    (%s, %s, %s::jsonb, %s, %s);
            """, [
                user_id,
                'WHATSAPP_SETTINGS_UPDATED',
                json.dumps({
                    'enabled_changed': old_enabled != new_enabled,
                    'old_enabled': old_enabled,
                    'new_enabled': new_enabled,
                    'config_updated': old_config != final_config
                }),
                ip_address,
                now
            ])

    # ----------------------------------------------------------------------
    # 5️⃣ MASK CONFIG (MODEL LOGIC REPLACED IN PYTHON)
    # ----------------------------------------------------------------------
    masked_config = {}
    for k, v in (final_config or {}).items():
        if isinstance(v, str) and len(v) > 4:
            masked_config[k] = '••••' + v[-4:]
        else:
            masked_config[k] = v

    return Response({
        'success': True,
        'enabled': new_enabled,
        'config': masked_config
    })

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def test_email(request):
    """Test email notification (Admin only)."""

    if request.user.role != 'ADMIN':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    to_email = request.data.get('to_email', request.user.email)

    if not to_email:
        return Response({'error': 'Email address required'}, status=status.HTTP_400_BAD_REQUEST)

    # 🔹 Email sending is NOT a DB operation
    result = EmailNotificationService.test_connection(to_email)

    # 🔹 RAW SQL: Audit log insert
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO audit_auditlog
                (user_id, action, details, ip_address, created_at)
            VALUES
                (%s, %s, %s::jsonb, %s, %s);
        """, [
            request.user.id,
            'EMAIL_TEST_SENT',
            json.dumps({
                'to_email': to_email,
                'success': result.get('success', False)
            }),
            request.META.get('REMOTE_ADDR'),
            timezone.now()
        ])

    if result.get('success'):
        return Response(result)
    else:
        return Response(result, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def test_whatsapp(request):
    """Test WhatsApp notification (Admin only)."""
    from django.db import connection
    from django.utils import timezone
    import json

    if request.user.role != 'ADMIN':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    to_number = request.data.get('to_number')

    if not to_number:
        return Response({'error': 'Phone number required'}, status=status.HTTP_400_BAD_REQUEST)

    # 🔹 External service call (NOT SQL)
    result = WhatsAppNotificationService.test_connection(to_number)

    # 🔹 RAW SQL: Audit log insert
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO audit_auditlog
                (user_id, action, details, ip_address, created_at)
            VALUES
                (%s, %s, %s::jsonb, %s, %s);
        """, [
            request.user.id,
            'WHATSAPP_TEST_SENT',
            json.dumps({
                'to_number': to_number,
                'success': result.get('success', False)
            }),
            request.META.get('REMOTE_ADDR'),
            timezone.now()
        ])

    if result.get('success'):
        return Response(result)
    else:
        return Response(result, status=status.HTTP_400_BAD_REQUEST)
