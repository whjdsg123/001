from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Q
from django.db import transaction
import hashlib
from .models import (
    ApprovalWorkflow, ApprovalNode, Document, 
    ApprovalRecord, ElectronicSignature, DocumentCC
)
from .forms import (
    DocumentForm, ApprovalActionForm, DocumentCCForm, DocumentSearchForm
)
from notification_system.utils import send_notification, create_todo, resolve_pending_escalations


@login_required
def document_list(request):
    documents = Document.objects.select_related('author', 'department', 'workflow', 'current_node').all()
    
    search_form = DocumentSearchForm(request.GET)
    
    if search_form.is_valid():
        keyword = search_form.cleaned_data.get('keyword')
        document_type = search_form.cleaned_data.get('document_type')
        status = search_form.cleaned_data.get('status')
        date_from = search_form.cleaned_data.get('date_from')
        date_to = search_form.cleaned_data.get('date_to')
        
        if keyword:
            documents = documents.filter(
                Q(title__icontains=keyword) |
                Q(content__icontains=keyword)
            )
        if document_type:
            documents = documents.filter(document_type=document_type)
        if status:
            documents = documents.filter(status=status)
        if date_from:
            documents = documents.filter(created_at__date__gte=date_from)
        if date_to:
            documents = documents.filter(created_at__date__lte=date_to)
    
    filter_type = request.GET.get('filter', 'all')
    if filter_type == 'my':
        documents = documents.filter(author=request.user)
    elif filter_type == 'pending':
        documents = documents.filter(
            Q(status='in_approval') | Q(status='escalated')
        )
        if not request.user.is_staff:
            pending_doc_ids = []
            for doc in documents:
                approvers = doc.get_approvers()
                if request.user in approvers:
                    pending_doc_ids.append(doc.id)
            documents = documents.filter(id__in=pending_doc_ids)
    elif filter_type == 'cc':
        cc_docs = DocumentCC.objects.filter(employee=request.user).values_list('document', flat=True)
        documents = documents.filter(id__in=cc_docs)
    
    documents = documents.order_by('-created_at')
    paginator = Paginator(documents, 15)
    page = request.GET.get('page')
    documents_page = paginator.get_page(page)
    
    context = {
        'documents': documents_page,
        'search_form': search_form,
        'filter_type': filter_type,
    }
    
    return render(request, 'documents/document_list.html', context)


@login_required
def document_detail(request, pk):
    document = get_object_or_404(Document, pk=pk)
    approval_records = document.approval_records.select_related('approver', 'node').all()
    cc_recipients = document.cc_recipients.select_related('employee').all()
    esignatures = document.esignatures.select_related('signatory').all()
    
    approvers = document.get_approvers()
    can_approve = request.user in approvers and document.status in ['in_approval', 'escalated']
    is_author = document.author == request.user
    can_edit = is_author and document.status == 'draft'
    is_cc = DocumentCC.objects.filter(document=document, employee=request.user).exists()
    
    context = {
        'document': document,
        'approval_records': approval_records,
        'cc_recipients': cc_recipients,
        'esignatures': esignatures,
        'can_approve': can_approve,
        'is_author': is_author,
        'can_edit': can_edit,
        'is_cc': is_cc,
    }
    
    return render(request, 'documents/document_detail.html', context)


@login_required
def document_create(request):
    if request.method == 'POST':
        form = DocumentForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            document = form.save(commit=False)
            document.author = request.user
            document.department = request.user.department
            document.status = 'draft'
            document.save()
            messages.success(request, f'公文 "{document.title}" 创建成功。')
            return redirect('document_detail', pk=document.pk)
    else:
        form = DocumentForm(user=request.user)
    
    context = {
        'form': form,
        'title': '新建公文',
    }
    
    return render(request, 'documents/document_form.html', context)


@login_required
def document_edit(request, pk):
    document = get_object_or_404(Document, pk=pk)
    
    if document.author != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限编辑此公文。')
        return redirect('document_detail', pk=pk)
    
    if document.status != 'draft':
        messages.error(request, '只能编辑草稿状态的公文。')
        return redirect('document_detail', pk=pk)
    
    if request.method == 'POST':
        form = DocumentForm(request.POST, request.FILES, instance=document, user=request.user)
        if form.is_valid():
            document = form.save()
            messages.success(request, f'公文 "{document.title}" 更新成功。')
            return redirect('document_detail', pk=document.pk)
    else:
        form = DocumentForm(instance=document, user=request.user)
    
    context = {
        'form': form,
        'title': '编辑公文',
        'document': document,
    }
    
    return render(request, 'documents/document_form.html', context)


@login_required
def document_submit(request, pk):
    document = get_object_or_404(Document, pk=pk)
    
    if document.author != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限提交此公文。')
        return redirect('document_detail', pk=pk)
    
    if document.status != 'draft':
        messages.error(request, '只能提交草稿状态的公文。')
        return redirect('document_detail', pk=pk)
    
    if document.submit_for_approval():
        messages.success(request, f'公文 "{document.title}" 已提交审批。')
        
        approvers = document.get_approvers()
        for approver in approvers:
            create_todo(
                assignee=approver,
                todo_type='document_approval',
                title=f'公文审批：{document.title}',
                description=f'您有新的公文需要审批：{document.title}\n公文类型：{document.get_document_type_display()}\n拟稿人：{document.author.name}',
                priority=4 if document.priority >= 3 else 2,
                due_date=document.approval_deadline,
                related_type='document',
                related_id=document.id
            )
            
            send_notification(
                recipient=approver,
                notification_type='document',
                title='新公文待审批',
                message=f'您有新的公文需要审批：{document.title}（{document.get_document_type_display()}）\n拟稿人：{document.author.name}\n请及时处理。',
                send_email=True,
                send_sms=document.priority >= 3,
                send_wechat=document.priority >= 3
            )
    else:
        messages.warning(request, f'公文 "{document.title}" 因无需审批已自动通过。')
    
    return redirect('document_detail', pk=pk)


def _check_user_already_approved(document, user):
    return document.approval_records.filter(
        node=document.current_node,
        approver=user,
        action__in=['approve', 'reject']
    ).exists()


def _move_to_next_node(document):
    current_node = document.current_node
    if not current_node:
        document.status = 'approved'
        document.approved_at = timezone.now()
        document.current_node = None
        document.save()
        
        resolve_pending_escalations(
            related_type='document',
            related_id=document.id,
            resolved_by=None,
            notes=f'公文审批通过，自动关闭督办记录'
        )
        return 'approved'
    
    workflow = current_node.workflow
    next_nodes = workflow.nodes.filter(
        order__gt=current_node.order,
        node_type__in=['approval', 'end']
    ).order_by('order')
    
    if not next_nodes.exists():
        document.status = 'approved'
        document.approved_at = timezone.now()
        document.current_node = None
        document.save()
        
        resolve_pending_escalations(
            related_type='document',
            related_id=document.id,
            resolved_by=None,
            notes=f'公文审批通过，自动关闭督办记录'
        )
        return 'approved'
    
    next_node = next_nodes.first()
    
    if next_node.node_type == 'end':
        document.status = 'approved'
        document.approved_at = timezone.now()
        document.current_node = None
        document.save()
        
        send_notification(
            recipient=document.author,
            notification_type='document',
            title='公文审批通过',
            message=f'恭喜！您的公文 "{document.title}" 已审批通过。',
            send_email=True
        )
        
        resolve_pending_escalations(
            related_type='document',
            related_id=document.id,
            resolved_by=None,
            notes=f'公文审批通过，自动关闭督办记录'
        )
        return 'approved'
    else:
        document.current_node = next_node
        document.save()
        
        next_approvers = document.get_approvers()
        for approver in next_approvers:
            create_todo(
                assignee=approver,
                todo_type='document_approval',
                title=f'公文审批：{document.title}',
                description=f'您有新的公文需要审批：{document.title}\n公文类型：{document.get_document_type_display()}\n拟稿人：{document.author.name}',
                priority=3 if document.priority >= 3 else 2,
                due_date=document.approval_deadline,
                related_type='document',
                related_id=document.id
            )
        
        return 'next_node'


@login_required
def document_approve(request, pk):
    document = get_object_or_404(Document, pk=pk)
    
    approvers = document.get_approvers()
    if request.user not in approvers:
        messages.error(request, '您没有权限审批此公文。')
        return redirect('document_detail', pk=pk)
    
    if document.status not in ['in_approval', 'escalated']:
        messages.error(request, '此公文不在待审批状态。')
        return redirect('document_detail', pk=pk)
    
    if _check_user_already_approved(document, request.user):
        messages.warning(request, '您已经审批过此公文，无需重复审批。')
        return redirect('document_detail', pk=pk)
    
    if request.method == 'POST':
        form = ApprovalActionForm(request.POST)
        if form.is_valid():
            action = form.cleaned_data.get('action')
            comment = form.cleaned_data.get('comment', '')
            
            with transaction.atomic():
                ApprovalRecord.objects.create(
                    document=document,
                    node=document.current_node,
                    approver=request.user,
                    action=action,
                    comment=comment
                )
                
                if action == 'reject':
                    document.status = 'rejected'
                    document.save()
                    
                    send_notification(
                        recipient=document.author,
                        notification_type='document',
                        title='公文审批驳回',
                        message=f'您的公文 "{document.title}" 已被驳回。\n审批人：{request.user.name}\n审批意见：{comment}',
                        send_email=True,
                        send_wechat=True
                    )
                    
                    remaining_approvers = document.get_remaining_approvers()
                    for approver in remaining_approvers:
                        send_notification(
                            recipient=approver,
                            notification_type='document',
                            title='公文已被驳回',
                            message=f'公文 "{document.title}" 已被 {request.user.name} 驳回，无需继续审批。',
                        )
                    
                    resolve_pending_escalations(
                        related_type='document',
                        related_id=document.id,
                        resolved_by=request.user,
                        notes=f'公文被驳回，关闭督办记录。驳回人：{request.user.name}，意见：{comment}'
                    )
                    
                    messages.success(request, '公文已驳回。')
                
                else:
                    if document.is_approval_complete():
                        result = _move_to_next_node(document)
                        
                        if result == 'approved':
                            messages.success(request, '公文已审批通过。')
                        else:
                            messages.success(request, '审批通过，已流转至下一节点。')
                    else:
                        approval_progress = document.get_approval_progress()
                        remaining_count = approval_progress['remaining']
                        mode_display = approval_progress['mode_display']
                        
                        messages.success(
                            request, 
                            f'您已通过审批。当前为{mode_display}模式，还需等待 {remaining_count} 位审批人完成审批。'
                        )
                        
                        remaining_approvers = document.get_remaining_approvers()
                        for approver in remaining_approvers:
                            send_notification(
                                recipient=approver,
                                notification_type='document',
                                title='提醒：公文待审批',
                                message=f'{request.user.name} 已完成审批，公文 "{document.title}" 还需您的审批。\n请及时处理。',
                            )
            
            return redirect('document_detail', pk=pk)
    else:
        form = ApprovalActionForm()
    
    approval_progress = document.get_approval_progress()
    
    context = {
        'form': form,
        'document': document,
        'title': '审批公文',
        'approval_progress': approval_progress,
    }
    
    return render(request, 'documents/approval_form.html', context)


@login_required
def document_add_cc(request, pk):
    document = get_object_or_404(Document, pk=pk)
    
    if document.author != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限操作此公文。')
        return redirect('document_detail', pk=pk)
    
    if request.method == 'POST':
        form = DocumentCCForm(request.POST, user=request.user)
        if form.is_valid():
            employees = form.cleaned_data.get('employees', [])
            added_count = 0
            
            for employee in employees:
                _, created = DocumentCC.objects.get_or_create(
                    document=document,
                    employee=employee
                )
                if created:
                    added_count += 1
                    send_notification(
                        recipient=employee,
                        notification_type='document',
                        title='公文抄送通知',
                        message=f'您收到公文抄送：{document.title}\n请及时查阅。',
                    )
            
            messages.success(request, f'已添加 {added_count} 位抄送人。')
            return redirect('document_detail', pk=pk)
    else:
        form = DocumentCCForm(user=request.user)
    
    context = {
        'form': form,
        'document': document,
        'title': '添加抄送人',
    }
    
    return render(request, 'documents/cc_form.html', context)


@login_required
def document_esign(request, pk):
    document = get_object_or_404(Document, pk=pk)
    
    if document.status != 'approved':
        messages.error(request, '只能对已通过的公文进行签章。')
        return redirect('document_detail', pk=pk)
    
    if not request.user.is_staff:
        messages.error(request, '您没有签章权限。')
        return redirect('document_detail', pk=pk)
    
    if request.method == 'POST':
        timestamp = timezone.now().isoformat()
        signature_data = f'{document.id}:{document.title}:{request.user.id}:{timestamp}'
        signature_hash = hashlib.sha256(signature_data.encode()).hexdigest()
        
        ElectronicSignature.objects.create(
            document=document,
            signatory=request.user,
            signature_hash=signature_hash,
            ip_address=request.META.get('REMOTE_ADDR'),
            device_info=request.META.get('HTTP_USER_AGENT', '')[:200]
        )
        
        document.has_esignature = True
        document.save()
        
        messages.success(request, '电子签章成功。')
        return redirect('document_detail', pk=pk)
    
    context = {
        'document': document,
        'title': '电子签章',
    }
    
    return render(request, 'documents/esign_form.html', context)


@login_required
def document_archive(request, pk):
    document = get_object_or_404(Document, pk=pk)
    
    if not request.user.is_staff:
        messages.error(request, '您没有权限归档公文。')
        return redirect('document_detail', pk=pk)
    
    if document.status not in ['approved', 'rejected']:
        messages.error(request, '只能归档已通过或已驳回的公文。')
        return redirect('document_detail', pk=pk)
    
    document.status = 'archived'
    document.archived_at = timezone.now()
    document.save()
    
    messages.success(request, f'公文 "{document.title}" 已归档。')
    return redirect('document_detail', pk=pk)


@login_required
def document_cc_mark_read(request, pk):
    cc = get_object_or_404(DocumentCC, pk=pk, employee=request.user)
    
    if not cc.is_read:
        cc.is_read = True
        cc.read_at = timezone.now()
        cc.save()
    
    return redirect('document_detail', pk=cc.document.pk)


@login_required
def workflow_list(request):
    if not request.user.is_staff:
        messages.error(request, '您没有权限查看审批流程。')
        return redirect('document_list')
    
    workflows = ApprovalWorkflow.objects.prefetch_related('nodes').all()
    
    context = {
        'workflows': workflows,
    }
    
    return render(request, 'documents/workflow_list.html', context)
