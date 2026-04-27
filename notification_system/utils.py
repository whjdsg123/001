import os
import requests
import logging
from datetime import datetime
from django.conf import settings
from django.utils import timezone
from django.core.mail import send_mail as django_send_mail
from django.template import Context, Template
from .models import (
    Notification, NotificationTemplate, TodoItem,
    NotificationLog, EscalationRecord
)

logger = logging.getLogger(__name__)


class WeChatWorkClient:
    _access_token = None
    _token_expire_time = None

    @classmethod
    def get_access_token(cls):
        if cls._access_token and cls._token_expire_time and timezone.now() < cls._token_expire_time:
            return cls._access_token

        corp_id = settings.WECHAT_WORK.get('CORP_ID', '')
        agent_secret = settings.WECHAT_WORK.get('AGENT_SECRET', '')

        if not corp_id or not agent_secret:
            logger.warning("企业微信配置不完整，使用模拟模式")
            return None

        try:
            url = f"https://qyapi.weixin.qq.com/cgi-bin/gettoken?corpid={corp_id}&corpsecret={agent_secret}"
            response = requests.get(url, timeout=10)
            data = response.json()

            if data.get('errcode') == 0:
                cls._access_token = data.get('access_token')
                expires_in = data.get('expires_in', 7200)
                cls._token_expire_time = timezone.now() + timezone.timedelta(seconds=expires_in - 300)
                return cls._access_token
            else:
                logger.error(f"获取企业微信AccessToken失败: {data}")
                return None
        except Exception as e:
            logger.error(f"获取企业微信AccessToken异常: {str(e)}")
            return None

    @classmethod
    def send_text_message(cls, userid, content):
        access_token = cls.get_access_token()

        if not access_token:
            logger.info("企业微信模拟发送消息（无有效配置）")
            return True

        try:
            agent_id = settings.WECHAT_WORK.get('AGENT_ID', '')
            url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={access_token}"

            data = {
                "touser": userid,
                "msgtype": "text",
                "agentid": int(agent_id) if agent_id else 0,
                "text": {
                    "content": content
                },
                "safe": 0
            }

            response = requests.post(url, json=data, timeout=10)
            result = response.json()

            if result.get('errcode') == 0:
                logger.info(f"企业微信消息发送成功: {userid}")
                return True
            else:
                logger.error(f"企业微信消息发送失败: {result}")
                return False
        except Exception as e:
            logger.error(f"企业微信消息发送异常: {str(e)}")
            return False

    @classmethod
    def send_markdown_message(cls, userid, content):
        access_token = cls.get_access_token()

        if not access_token:
            logger.info("企业微信模拟发送Markdown消息（无有效配置）")
            return True

        try:
            agent_id = settings.WECHAT_WORK.get('AGENT_ID', '')
            url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={access_token}"

            data = {
                "touser": userid,
                "msgtype": "markdown",
                "agentid": int(agent_id) if agent_id else 0,
                "markdown": {
                    "content": content
                }
            }

            response = requests.post(url, json=data, timeout=10)
            result = response.json()

            if result.get('errcode') == 0:
                logger.info(f"企业微信Markdown消息发送成功: {userid}")
                return True
            else:
                logger.error(f"企业微信Markdown消息发送失败: {result}")
                return False
        except Exception as e:
            logger.error(f"企业微信Markdown消息发送异常: {str(e)}")
            return False


class EmailClient:
    @classmethod
    def send_email(cls, to_email, subject, message, html_message=None):
        if not to_email:
            logger.warning("邮件接收人地址为空")
            return False

        try:
            if settings.EMAIL_BACKEND == 'django.core.mail.backends.console.EmailBackend':
                logger.info(f"邮件模拟发送（控制台模式）:\nTo: {to_email}\nSubject: {subject}\nMessage: {message}")
                return True

            sent_count = django_send_mail(
                subject=subject,
                message=message,
                from_email=settings.EMAIL_HOST_USER,
                recipient_list=[to_email],
                html_message=html_message,
                fail_silently=False,
            )

            if sent_count > 0:
                logger.info(f"邮件发送成功: {to_email}")
                return True
            else:
                logger.warning(f"邮件发送失败: {to_email}")
                return False
        except Exception as e:
            logger.error(f"邮件发送异常: {str(e)}")
            return False


class SMSClient:
    @classmethod
    def send_sms(cls, phone, message, template_params=None):
        if not phone:
            logger.warning("短信接收人手机号为空")
            return False

        provider = settings.SMS.get('PROVIDER', 'none')

        if provider == 'none':
            logger.info(f"短信模拟发送（无有效配置）:\nPhone: {phone}\nMessage: {message}")
            return True

        try:
            if provider == 'aliyun':
                return cls._send_aliyun_sms(phone, template_params or {})
            elif provider == 'tencent':
                return cls._send_tencent_sms(phone, template_params or {})
            else:
                logger.warning(f"不支持的短信服务商: {provider}")
                return False
        except Exception as e:
            logger.error(f"短信发送异常: {str(e)}")
            return False

    @classmethod
    def _send_aliyun_sms(cls, phone, template_params):
        logger.info(f"阿里云短信模拟发送:\nPhone: {phone}\nParams: {template_params}")
        return True

    @classmethod
    def _send_tencent_sms(cls, phone, template_params):
        logger.info(f"腾讯云短信模拟发送:\nPhone: {phone}\nParams: {template_params}")
        return True


def send_notification(
    recipient=None,
    notification_type='system',
    title='',
    message='',
    channel='in_app',
    is_urgent=False,
    send_email=False,
    send_sms=False,
    send_wechat=False,
    related_type=None,
    related_id=None,
    send_to_managers=False
):
    from users_management.models import Employee, PositionLevel

    recipients = []

    if recipient:
        recipients.append(recipient)

    if send_to_managers:
        try:
            managers = Employee.objects.filter(
                position_level__level__gte=3,
                is_active=True,
                is_staff=True
            )
            recipients.extend(list(managers))
        except Exception as e:
            logger.error(f"获取管理人员失败: {str(e)}")

    recipients = list(set(recipients))

    if not recipients:
        logger.warning("没有有效的通知接收人")
        return False

    results = []

    for user in recipients:
        notification = Notification.objects.create(
            recipient=user,
            notification_type=notification_type,
            channel=channel,
            title=title,
            message=message,
            is_urgent=is_urgent,
            related_type=related_type,
            related_id=related_id
        )

        success = True
        error_msg = ''

        if send_wechat and user.wechat_userid:
            wechat_success = WeChatWorkClient.send_text_message(
                user.wechat_userid,
                f"【{title}】\n{message}"
            )
            if not wechat_success:
                success = False
                error_msg += '企业微信发送失败;'

        if send_email and user.email:
            email_success = EmailClient.send_email(
                user.email,
                title,
                message
            )
            if not email_success:
                success = False
                error_msg += '邮件发送失败;'

        if send_sms and is_urgent and user.phone:
            sms_success = SMSClient.send_sms(
                user.phone,
                title
            )
            if not sms_success:
                success = False
                error_msg += '短信发送失败;'

        notification.mark_as_sent(success, error_msg)

        NotificationLog.objects.create(
            notification=notification,
            level='success' if success else 'error',
            message=message[:200],
            channel=channel,
            recipient_info=f"{user.name}({user.employee_id})",
            error_details=error_msg if error_msg else None
        )

        results.append(success)

    return all(results)


def create_todo(
    assignee,
    todo_type,
    title,
    description='',
    priority=2,
    due_date=None,
    related_type=None,
    related_id=None
):
    todo = TodoItem.objects.create(
        assignee=assignee,
        todo_type=todo_type,
        title=title,
        description=description,
        priority=priority,
        due_date=due_date,
        related_type=related_type,
        related_id=related_id
    )

    send_notification(
        recipient=assignee,
        notification_type='system',
        title=f'新待办事项：{title}',
        message=description,
        is_urgent=priority >= 3
    )

    return todo


def create_escalation(
    original_notification,
    escalation_type,
    original_approver,
    title,
    message,
    original_due_date
):
    from users_management.models import Employee, PositionLevel

    higher_level_approvers = Employee.objects.filter(
        position_level__level__gte=(
            original_approver.position_level.level + 1 if original_approver.position_level else 4
        ),
        is_active=True,
        is_staff=True
    )

    if not higher_level_approvers.exists():
        higher_level_approvers = Employee.objects.filter(
            is_staff=True,
            is_superuser=True
        )

    results = []
    for escalated_to in higher_level_approvers:
        escalation = EscalationRecord.objects.create(
            original_record=original_notification,
            escalation_type=escalation_type,
            original_approver=original_approver,
            escalated_to=escalated_to,
            title=title,
            message=message,
            original_due_date=original_due_date
        )

        send_notification(
            recipient=escalated_to,
            notification_type='urgent',
            title=f'【超期督办】{title}',
            message=f'原审批人：{original_approver.name}\n原截止时间：{original_due_date.strftime("%Y-%m-%d %H:%M")}\n\n{message}',
            is_urgent=True,
            send_sms=True,
            send_wechat=True,
            send_email=True
        )

        results.append(escalation)

    return results


def check_overdue_items():
    from document_management.models import Document

    now = timezone.now()

    overdue_documents = Document.objects.filter(
        status__in=['in_approval', 'escalated'],
        approval_deadline__lt=now,
        is_escalated=False
    )

    for doc in overdue_documents:
        doc.is_escalated = True
        doc.status = 'escalated'
        doc.save()

        notification = Notification.objects.create(
            recipient=doc.current_node.approvers.first() if doc.current_node else None,
            notification_type='urgent',
            title=f'公文超期提醒：{doc.title}',
            message=f'公文《{doc.title}》已超过审批截止时间，请及时处理。',
            is_urgent=True,
            status='sent',
            sent_at=now,
            related_type='document',
            related_id=doc.id
        )

        if doc.current_node and doc.current_node.approvers.exists():
            approver = doc.current_node.approvers.first()
            create_escalation(
                original_notification=notification,
                escalation_type='document',
                original_approver=approver,
                title=f'公文超期督办：{doc.title}',
                message=f'原审批人 {approver.name} 未在规定时间内审批公文《{doc.title}》，请上级督办。',
                original_due_date=doc.approval_deadline
            )

    pending_todos = TodoItem.objects.filter(
        status='pending',
        due_date__lt=now
    )
    for todo in pending_todos:
        todo.status = 'overdue'
        todo.save()

        send_notification(
            recipient=todo.assignee,
            notification_type='urgent',
            title=f'待办超期提醒：{todo.title}',
            message=f'您的待办事项《{todo.title}》已超期，请及时处理。',
            is_urgent=True,
            send_wechat=True
        )

    return True


def get_user_notifications(user, unread_only=True, limit=None):
    notifications = Notification.objects.filter(recipient=user)

    if unread_only:
        notifications = notifications.filter(is_read=False)

    notifications = notifications.order_by('-created_at')

    if limit:
        notifications = notifications[:limit]

    return notifications


def get_user_todos(user, pending_only=True, limit=None):
    todos = TodoItem.objects.filter(assignee=user)

    if pending_only:
        todos = todos.filter(status__in=['pending', 'in_progress'])

    todos = todos.order_by('-priority', 'due_date')

    if limit:
        todos = todos[:limit]

    return todos
