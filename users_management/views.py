from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Q
from .models import Employee, Department, PositionLevel
from .forms import EmployeeLoginForm, EmployeeForm, DepartmentForm, PositionLevelForm


def user_login(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = EmployeeLoginForm(request.POST)
        if form.is_valid():
            employee_id = form.cleaned_data['employee_id']
            password = form.cleaned_data['password']
            user = authenticate(request, employee_id=employee_id, password=password)
            
            if user is not None:
                if user.is_active:
                    login(request, user)
                    messages.success(request, f'欢迎回来，{user.name}！')
                    return redirect('dashboard')
                else:
                    messages.error(request, '您的账户已被禁用，请联系管理员。')
            else:
                messages.error(request, '工号或密码错误。')
    else:
        form = EmployeeLoginForm()
    
    return render(request, 'users/login.html', {'form': form})


def user_logout(request):
    logout(request)
    messages.success(request, '您已成功登出。')
    return redirect('login')


@login_required
def dashboard(request):
    return render(request, 'dashboard.html')


@login_required
def employee_list(request):
    employees = Employee.objects.select_related('department', 'position_level').all()
    
    search_query = request.GET.get('search', '')
    if search_query:
        employees = employees.filter(
            Q(name__icontains=search_query) |
            Q(employee_id__icontains=search_query) |
            Q(email__icontains=search_query)
        )
    
    department_filter = request.GET.get('department', '')
    if department_filter:
        employees = employees.filter(department_id=department_filter)
    
    paginator = Paginator(employees, 20)
    page = request.GET.get('page')
    employees_page = paginator.get_page(page)
    
    departments = Department.objects.all()
    
    context = {
        'employees': employees_page,
        'departments': departments,
        'search_query': search_query,
        'department_filter': department_filter,
    }
    
    return render(request, 'users/employee_list.html', context)


@login_required
def employee_detail(request, pk):
    employee = get_object_or_404(Employee, pk=pk)
    
    context = {
        'employee': employee,
    }
    
    return render(request, 'users/employee_detail.html', context)


@login_required
def employee_create(request):
    if not request.user.is_staff:
        messages.error(request, '您没有权限进行此操作。')
        return redirect('employee_list')
    
    if request.method == 'POST':
        form = EmployeeForm(request.POST, request.FILES)
        if form.is_valid():
            employee = form.save(commit=False)
            employee.set_password(form.cleaned_data.get('password'))
            employee.save()
            messages.success(request, f'员工 {employee.name} 创建成功。')
            return redirect('employee_detail', pk=employee.pk)
    else:
        form = EmployeeForm()
    
    context = {
        'form': form,
        'title': '创建员工',
    }
    
    return render(request, 'users/employee_form.html', context)


@login_required
def employee_edit(request, pk):
    employee = get_object_or_404(Employee, pk=pk)
    
    if not request.user.is_staff and request.user != employee:
        messages.error(request, '您没有权限编辑此员工信息。')
        return redirect('employee_list')
    
    if request.method == 'POST':
        form = EmployeeForm(request.POST, request.FILES, instance=employee, is_edit=True)
        if form.is_valid():
            employee = form.save(commit=False)
            password = form.cleaned_data.get('password')
            if password:
                employee.set_password(password)
            employee.save()
            messages.success(request, f'员工 {employee.name} 信息更新成功。')
            return redirect('employee_detail', pk=employee.pk)
    else:
        form = EmployeeForm(instance=employee, is_edit=True)
    
    context = {
        'form': form,
        'title': '编辑员工',
        'employee': employee,
    }
    
    return render(request, 'users/employee_form.html', context)


@login_required
def department_list(request):
    departments = Department.objects.prefetch_related('children', 'employees').all()
    
    context = {
        'departments': departments,
    }
    
    return render(request, 'users/department_list.html', context)


@login_required
def department_detail(request, pk):
    department = get_object_or_404(Department, pk=pk)
    employees = Employee.objects.filter(department=department).select_related('position_level')
    remaining_quota = department.get_remaining_quota()
    
    context = {
        'department': department,
        'employees': employees,
        'remaining_quota': remaining_quota,
    }
    
    return render(request, 'users/department_detail.html', context)


@login_required
def department_create(request):
    if not request.user.is_staff:
        messages.error(request, '您没有权限进行此操作。')
        return redirect('department_list')
    
    if request.method == 'POST':
        form = DepartmentForm(request.POST)
        if form.is_valid():
            department = form.save()
            messages.success(request, f'部门 {department.name} 创建成功。')
            return redirect('department_detail', pk=department.pk)
    else:
        form = DepartmentForm()
    
    context = {
        'form': form,
        'title': '创建部门',
    }
    
    return render(request, 'users/department_form.html', context)


@login_required
def department_edit(request, pk):
    if not request.user.is_staff:
        messages.error(request, '您没有权限进行此操作。')
        return redirect('department_list')
    
    department = get_object_or_404(Department, pk=pk)
    
    if request.method == 'POST':
        form = DepartmentForm(request.POST, instance=department)
        if form.is_valid():
            department = form.save()
            messages.success(request, f'部门 {department.name} 更新成功。')
            return redirect('department_detail', pk=department.pk)
    else:
        form = DepartmentForm(instance=department)
    
    context = {
        'form': form,
        'title': '编辑部门',
        'department': department,
    }
    
    return render(request, 'users/department_form.html', context)


@login_required
def position_level_list(request):
    position_levels = PositionLevel.objects.all()
    
    context = {
        'position_levels': position_levels,
    }
    
    return render(request, 'users/position_level_list.html', context)


@login_required
def profile(request):
    employee = request.user
    
    context = {
        'employee': employee,
    }
    
    return render(request, 'users/profile.html', context)


@login_required
def profile_edit(request):
    employee = request.user
    
    if request.method == 'POST':
        form = EmployeeForm(request.POST, request.FILES, instance=employee, is_edit=True, is_profile=True)
        if form.is_valid():
            employee = form.save(commit=False)
            password = form.cleaned_data.get('password')
            if password:
                employee.set_password(password)
            employee.save()
            messages.success(request, '个人信息更新成功。')
            return redirect('profile')
    else:
        form = EmployeeForm(instance=employee, is_edit=True, is_profile=True)
    
    context = {
        'form': form,
        'title': '编辑个人信息',
    }
    
    return render(request, 'users/profile_form.html', context)
