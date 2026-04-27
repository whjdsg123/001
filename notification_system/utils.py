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
    _aliyun_client = None
    _tencent_client = None

    @classmethod
    def get_aliyun_client(cls):
        if cls._aliyun_client is None:
            try:
                from aliyunsdkcore.client import AcsClient
                from aliyunsdkcore.request import CommonRequest
                
                access_key_id = settings.SMS.get('ACCESS_KEY_ID', '')
                access_key_secret = settings.SMS.get('ACCESS_KEY_SECRET', '')
                
                if not access_key_id or not access_key_secret:
                    logger.warning("阿里云短信配置不完整")
                    return None
                
                cls._aliyun_client = AcsClient(
                    access_key_id,
                    access_key_secret,
                    'cn-hangzhou'
                )
            except ImportError:
                logger.warning("阿里云短信SDK未安装，请安装: pip install aliyun-python-sdk-core aliyun-python-sdk-dysmsapi")
                return None
            except Exception as e:
                logger.error(f"初始化阿里云短信客户端失败: {str(e)}")
                return None
        
        return cls._aliyun_client

    @classmethod
    def get_tencent_client(cls):
        if cls._tencent_client is None:
            try:
                from tencentcloud.common import credential
                from tencentcloud.sms.v20210111 import sms_client
                
                secret_id = settings.SMS.get('ACCESS_KEY_ID', '')
                secret_key = settings.SMS.get('ACCESS_KEY_SECRET', '')
                
                if not secret_id or not secret_key:
                    logger.warning("腾讯云短信配置不完整")
                    return None
                
                cred = credential.Credential(secret_id, secret_key)
                cls._tencent_client = sms_client.SmsClient(cred, "ap-guangzhou")
            except ImportError:
                logger.warning("腾讯云短信SDK未安装，请安装: pip install tencentcloud-sdk-python")
                return None
            except Exception as e:
                logger.error(f"初始化腾讯云短信客户端失败: {str(e)}")
                return None
        
        return cls._tencent_client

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
                return cls._send_aliyun_sms(phone, template_params or {}, message)
            elif provider == 'tencent':
                return cls._send_tencent_sms(phone, template_params or {}, message)
            else:
                logger.warning(f"不支持的短信服务商: {provider}")
                return False
        except Exception as e:
            logger.error(f"短信发送异常: {str(e)}")
            return False

    @classmethod
    def _send_aliyun_sms(cls, phone, template_params, message=''):
        client = cls.get_aliyun_client()
        
        if client is None:
            logger.info(f"阿里云短信模拟发送（无有效客户端）:\nPhone: {phone}\nParams: {template_params}\nMessage: {message}")
            return True

        try:
            from aliyunsdkcore.request import CommonRequest
            
            sign_name = settings.SMS.get('SIGN_NAME', '')
            template_code = settings.SMS.get('TEMPLATE_CODE', '')
            
            if not sign_name or not template_code:
                logger.warning("阿里云短信签名或模板未配置，使用模拟模式")
                logger.info(f"阿里云短信模拟发送:\nPhone: {phone}\nParams: {template_params}")
                return True

            request = CommonRequest()
            request.set_accept_format('json')
            request.set_domain('dysmsapi.aliyuncs.com')
            request.set_method('POST')
            request.set_protocol_type('https')
            request.set_version('2017-05-25')
            request.set_action_name('SendSms')

            request.add_query_param('RegionId', 'cn-hangzhou')
            request.add_query_param('PhoneNumbers', phone)
            request.add_query_param('SignName', sign_name)
            request.add_query_param('TemplateCode', template_code)
            
            if template_params:
                import json
                request.add_query_param('TemplateParam', json.dumps(template_params, ensure_ascii=False))

            response = client.do_action_with_exception(request)
            
            import json
            result = json.loads(response.decode('utf-8'))
            
            if result.get('Code') == 'OK':
                logger.info(f"阿里云短信发送成功: Phone={phone}, BizId={result.get('BizId')}")
                return True
            else:
                logger.error(f"阿里云短信发送失败: {result.get('Message')}, Code={result.get('Code')}")
                return False

        except Exception as e:
            logger.error(f"阿里云短信发送异常: {str(e)}")
            logger.info(f"阿里云短信模拟发送（异常降级）:\nPhone: {phone}\nParams: {template_params}")
            return True

    @classmethod
    def _send_tencent_sms(cls, phone, template_params, message=''):
        client = cls.get_tencent_client()
        
        if client is None:
            logger.info(f"腾讯云短信模拟发送（无有效客户端）:\nPhone: {phone}\nParams: {template_params}\nMessage: {message}")
            return True

        try:
            from tencentcloud.sms.v20210111 import models
            
            sign_name = settings.SMS.get('SIGN_NAME', '')
            template_code = settings.SMS.get('TEMPLATE_CODE', '')
            sdk_app_id = settings.SMS.get('SDK_APP_ID', '')
            
            if not sign_name or not template_code or not sdk_app_id:
                logger.warning("腾讯云短信配置不完整，使用模拟模式")
                logger.info(f"腾讯云短信模拟发送:\nPhone: {phone}\nParams: {template_params}")
                return True

            req = models.SendSmsRequest()
            
            if phone.startswith('+'):
                req.PhoneNumberSet = [phone]
            else:
                req.PhoneNumberSet = ['+86' + phone]
            
            req.SmsSdkAppId = sdk_app_id
            req.SignName = sign_name
            req.TemplateId = template_code
            
            if template_params:
                req.TemplateParamSet = [str(v) for v in template_params.values()]

            resp = client.SendSms(req)
            
            if resp.SendStatusSet and len(resp.SendStatusSet) > 0:
                status = resp.SendStatusSet[0]
                if status.Code == 'Ok':
                    logger.info(f"腾讯云短信发送成功: Phone={phone}, SerialNo={status.SerialNo}")
                    return True
                else:
                    logger.error(f"腾讯云短信发送失败: {status.Message}, Code={status.Code}")
                    return False
            else:
                logger.error(f"腾讯云短信发送失败: 无返回状态")
                return False

        except Exception as e:
            logger.error(f"腾讯云短信发送异常: {str(e)}")
            logger.info(f"腾讯云短信模拟发送（异常降级）:\nPhone: {phone}\nParams: {template_params}")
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


def _get_escalation_levels():
    return EscalationLevel.objects.filter(is_active=True).order_by('level')


def _get_higher_level_users(employee, level_offset=1):
    from users_management.models import Employee, PositionLevel
    
    if not employee or not employee.position_level:
        return Employee.objects.filter(
            is_staff=True,
            is_active=True
        ).order_by('position_level__level')
    
    target_level = employee.position_level.level + level_offset
    
    higher_users = Employee.objects.filter(
        position_level__level__gte=target_level,
        is_active=True,
        is_staff=True
    ).order_by('position_level__level')
    
    if not higher_users.exists():
        higher_users = Employee.objects.filter(
            is_staff=True,
            is_superuser=True,
            is_active=True
        )
    
    return higher_users


def create_escalation(
    original_notification,
    escalation_type,
    original_approver,
    title,
    message,
    original_due_date,
    related_type=None,
    related_id=None,
    escalation_level_instance=None
):
    from users_management.models import Employee, PositionLevel

    if escalation_level_instance:
        level_offset = escalation_level_instance.level
    else:
        level_offset = 1

    higher_level_approvers = _get_higher_level_users(original_approver, level_offset)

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
            escalation_level=escalation_level_instance,
            original_approver=original_approver,
            escalated_to=escalated_to,
            title=title,
            message=message,
            original_due_date=original_due_date,
            related_type=related_type,
            related_id=related_id
        )

        send_notification(
            recipient=escalated_to,
            notification_type='urgent',
            title=f'【超期督办】{title}',
            message=f'原审批人：{original_approver.name}\n原截止时间：{original_due_date.strftime("%Y-%m-%d %H:%M")}\n\n{message}',
            is_urgent=True,
            send_sms=escalation_level_instance.notify_sms if escalation_level_instance else True,
            send_wechat=escalation_level_instance.notify_wechat if escalation_level_instance else True,
            send_email=escalation_level_instance.notify_email if escalation_level_instance else True
        )

        results.append(escalation)

    return results


def resolve_pending_escalations(related_type, related_id, resolved_by, notes=''):
    EscalationRecord.resolve_all_pending(related_type, related_id, resolved_by, notes)


def check_overdue_items():
    from document_management.models import Document

    now = timezone.now()

    first_escalation_docs = Document.objects.filter(
        status='in_approval',
        approval_deadline__lt=now,
        is_escalated=False
    )

    for doc in first_escalation_docs:
        doc.is_escalated = True
        doc.status = 'escalated'
        doc.save()

        if doc.current_node:
            for approver in doc.get_approvers():
                notification = Notification.objects.create(
                    recipient=approver,
                    notification_type='urgent',
                    title=f'公文超期提醒：{doc.title}',
                    message=f'公文《{doc.title}》已超过审批截止时间，请立即处理。\n公文类型：{doc.get_document_type_display()}\n原截止时间：{doc.approval_deadline.strftime("%Y-%m-%d %H:%M")}',
                    is_urgent=True,
                    status='sent',
                    sent_at=now,
                    related_type='document',
                    related_id=doc.id
                )

                create_escalation(
                    original_notification=notification,
                    escalation_type='document',
                    original_approver=approver,
                    title=f'公文超期督办：{doc.title}',
                    message=f'原审批人 {approver.name} 未在规定时间内审批公文《{doc.title}》，请上级督办。',
                    original_due_date=doc.approval_deadline,
                    related_type='document',
                    related_id=doc.id
                )

                send_notification(
                    recipient=approver,
                    notification_type='urgent',
                    title=f'紧急：公文审批超期',
                    message=f'您审批的公文《{doc.title}》已超期，请立即处理！',
                    is_urgent=True,
                    send_sms=True,
                    send_wechat=True,
                    send_email=True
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


def check_meeting_reminders():
    from meeting_management.models import Meeting, MeetingParticipant

    now = timezone.now()
    reminder_period_start = now + timezone.timedelta(minutes=1)
    reminder_period_end = now + timezone.timedelta(hours=24)

    upcoming_meetings = Meeting.objects.filter(
        status__in=['scheduled', 'in_progress'],
        start_time__gte=reminder_period_start,
        start_time__lte=reminder_period_end
    ).select_related('organizer', 'room')

    for meeting in upcoming_meetings:
        participants = meeting.participants.select_related('employee').all()
        
        for participant in participants:
            employee = participant.employee
            
            time_diff = meeting.start_time - now
            hours_until_start = time_diff.total_seconds() / 3600
            
            if hours_until_start <= 1:
                reminder_type = '1小时内'
                priority = 3
            elif hours_until_start <= 4:
                reminder_type = '4小时内'
                priority = 2
            else:
                reminder_type = '24小时内'
                priority = 1
            
            existing_notification = Notification.objects.filter(
                recipient=employee,
                related_type='meeting',
                related_id=meeting.id,
                title__contains=meeting.title,
                created_at__gte=now - timezone.timedelta(hours=2)
            )
            
            if existing_notification.exists():
                continue
            
            message = f'【会议提醒】{reminder_type}开始\n会议：{meeting.title}\n时间：{meeting.start_time.strftime("%Y-%m-%d %H:%M")} - {meeting.end_time.strftime("%H:%M")}\n地点：{meeting.room.name if meeting.room else '无'}\n组织者：{meeting.organizer.name}'
            
            send_notification(
                recipient=employee,
                notification_type='meeting',
                title=f'会议提醒：{meeting.title}',
                message=message,
                is_urgent=priority >= 3,
                send_wechat=True,
                send_email=priority >= 2,
                related_type='meeting',
                related_id=meeting.id
            )

            if hours_until_start <= 1 and participant.is_confirmed:
                send_notification(
                    recipient=employee,
                    notification_type='urgent',
                    title=f'紧急会议提醒：{meeting.title}',
                    message=f'会议将在{int(time_diff.total_seconds() // 60}分钟后开始，请准时参加！\n{message}',
                    is_urgent=True,
                    send_sms=True,
                    send_wechat=True
                )

    return True


def check_supply_reminders():
    from office_supplies.models import OfficeSupply, PurchaseReminder

    now = timezone.now()

    low_stock_supplies = OfficeSupply.objects.filter(
        status='in_stock',
        current_stock__lte=models.F('minimum_stock')
    )

    for supply in low_stock_supplies:
        existing_reminder = PurchaseReminder.objects.filter(
            supply=supply,
            status='pending'
        ).first()

        if not existing_reminder:
            if supply.current_stock == 0:
                priority = 3
            elif supply.current_stock <= supply.minimum_stock // 2:
                priority = 3
            else:
                priority = 2

            PurchaseReminder.objects.create(
                supply=supply,
                current_stock=supply.current_stock,
                minimum_stock=supply.minimum_stock,
                priority=priority,
                status='pending'
            )

            send_notification(
                recipient=None,
                notification_type='supplies',
                title=f'办公用品库存提醒：{supply.name}',
                message=f'办公用品 "{supply.name}" 库存不足。\n当前库存：{supply.current_stock}\n最低阈值：{supply.minimum_stock}\n请及时采购补充。',
                is_urgent=priority >= 3,
                send_to_managers=True,
                related_type='supply',
                related_id=supply.id
            )

    return True


def run_all_scheduled_tasks():
    logger.info(f"开始执行定时任务: {timezone.now()}")
    
    try:
        check_overdue_items()
        logger.info("超期检查完成")
    except Exception as e:
        logger.error(f"超期检查失败: {str(e)}")
    
    try:
        check_meeting_reminders()
        logger.info("会议提醒完成")
    except Exception as e:
        logger.error(f"会议提醒失败: {str(e)}")
    
    try:
        check_supply_reminders()
        logger.info("库存提醒完成")
    except Exception as e:
        logger.error(f"库存提醒失败: {str(e)}")
    
    logger.info(f"定时任务执行完成: {timezone.now()}")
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
