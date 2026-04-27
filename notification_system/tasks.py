from celery import shared_task
from celery.utils.log import get_task_logger
from django.utils import timezone

logger = get_task_logger(__name__)


@shared_task
def check_overdue_items_task():
    logger.info(f"开始执行超期检查任务: {timezone.now()}")
    try:
        from .utils import check_overdue_items
        check_overdue_items()
        logger.info("超期检查任务执行完成")
        return True
    except Exception as e:
        logger.error(f"超期检查任务执行失败: {str(e)}")
        return False


@shared_task
def check_meeting_reminders_task():
    logger.info(f"开始执行会议提醒任务: {timezone.now()}")
    try:
        from .utils import check_meeting_reminders
        check_meeting_reminders()
        logger.info("会议提醒任务执行完成")
        return True
    except Exception as e:
        logger.error(f"会议提醒任务执行失败: {str(e)}")
        return False


@shared_task
def check_supply_reminders_task():
    logger.info(f"开始执行库存提醒任务: {timezone.now()}")
    try:
        from .utils import check_supply_reminders
        check_supply_reminders()
        logger.info("库存提醒任务执行完成")
        return True
    except Exception as e:
        logger.error(f"库存提醒任务执行失败: {str(e)}")
        return False


@shared_task
def run_all_scheduled_tasks_task():
    logger.info(f"开始执行所有定时任务: {timezone.now()}")
    try:
        check_overdue_items_task.delay()
        check_meeting_reminders_task.delay()
        check_supply_reminders_task.delay()
        logger.info("所有定时任务已提交执行")
        return True
    except Exception as e:
        logger.error(f"定时任务提交失败: {str(e)}")
        return False


@shared_task
def send_scheduled_notification(notification_id):
    logger.info(f"开始发送定时通知: notification_id={notification_id}")
    try:
        from .models import Notification
        from .utils import send_notification
        
        notification = Notification.objects.get(id=notification_id)
        
        if notification.status == 'pending':
            result = send_notification(
                recipient=notification.recipient,
                notification_type=notification.notification_type,
                title=notification.title,
                message=notification.message,
                channel=notification.channel,
                is_urgent=notification.is_urgent,
                related_type=notification.related_type,
                related_id=notification.related_id
            )
            
            if result:
                notification.mark_as_sent(True, '')
                logger.info(f"通知发送成功: notification_id={notification_id}")
            else:
                notification.mark_as_sent(False, '发送失败')
                logger.warning(f"通知发送失败: notification_id={notification_id}")
            
            return result
        else:
            logger.info(f"通知已处理，跳过: notification_id={notification_id}, status={notification.status}")
            return None
            
    except Notification.DoesNotExist:
        logger.error(f"通知不存在: notification_id={notification_id}")
        return False
    except Exception as e:
        logger.error(f"发送通知失败: notification_id={notification_id}, error={str(e)}")
        return False
