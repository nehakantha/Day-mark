from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import TaskForm
from .models import Task


class RegisterView(View):
    template_name = "registration/register.html"

    def get(self, request):
        if request.user.is_authenticated:
            return redirect("tasks:dashboard")
        return render(request, self.template_name, {"form": UserCreationForm()})

    def post(self, request):
        if request.user.is_authenticated:
            return redirect("tasks:dashboard")
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Your account is ready. Welcome!")
            return redirect("tasks:dashboard")
        return render(request, self.template_name, {"form": form})


@login_required
def dashboard(request):
    user_tasks = Task.objects.filter(user=request.user)
    context = {
        "total_count": user_tasks.count(),
        "completed_count": user_tasks.filter(is_completed=True).count(),
        "pending_count": user_tasks.filter(is_completed=False).count(),
        "pending_tasks": user_tasks.filter(is_completed=False)[:5],
        "completed_tasks": user_tasks.filter(is_completed=True)[:5],
    }
    return render(request, "tasks/dashboard.html", context)


class TaskListView(LoginRequiredMixin, ListView):
    model = Task
    template_name = "tasks/task_list.html"
    context_object_name = "tasks"
    paginate_by = 10

    def get_queryset(self):
        queryset = Task.objects.filter(user=self.request.user)
        search = self.request.GET.get("q", "").strip()
        status = self.request.GET.get("status", "")
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) | Q(description__icontains=search)
            )
        if status == "completed":
            queryset = queryset.filter(is_completed=True)
        elif status == "pending":
            queryset = queryset.filter(is_completed=False)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_query"] = self.request.GET.get("q", "").strip()
        context["selected_status"] = self.request.GET.get("status", "")
        return context


class TaskCreateView(LoginRequiredMixin, CreateView):
    model = Task
    form_class = TaskForm
    template_name = "tasks/task_form.html"
    success_url = reverse_lazy("tasks:task_list")

    def form_valid(self, form):
        form.instance.user = self.request.user
        messages.success(self.request, "Task added successfully.")
        return super().form_valid(form)


class TaskUpdateView(LoginRequiredMixin, UpdateView):
    model = Task
    form_class = TaskForm
    template_name = "tasks/task_form.html"
    success_url = reverse_lazy("tasks:task_list")

    def get_queryset(self):
        return Task.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "Task updated successfully.")
        return super().form_valid(form)


class TaskDeleteView(LoginRequiredMixin, DeleteView):
    model = Task
    template_name = "tasks/task_confirm_delete.html"
    success_url = reverse_lazy("tasks:task_list")

    def get_queryset(self):
        return Task.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "Task deleted.")
        return super().form_valid(form)


@login_required
def toggle_task_status(request, pk):
    if request.method != "POST":
        return redirect("tasks:task_list")
    task = get_object_or_404(Task, pk=pk, user=request.user)
    task.is_completed = not task.is_completed
    task.save(update_fields=["is_completed"])
    status = "completed" if task.is_completed else "pending"
    messages.success(request, f'Task marked as {status}.')
    return redirect("tasks:task_list")
