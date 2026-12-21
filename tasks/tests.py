from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Task


class TaskManagementTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="StrongPass123!")
        self.other_user = User.objects.create_user(
            username="bob", password="StrongPass123!"
        )
        self.task = Task.objects.create(
            user=self.user,
            title="Prepare report",
            description="Quarterly report",
            due_date=date(2026, 12, 31),
            priority=Task.Priority.HIGH,
        )

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("tasks:dashboard"))
        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("tasks:dashboard")}',
        )

    def test_registration_creates_and_logs_in_user(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "charlie",
                "password1": "A-Valid-Password-984!",
                "password2": "A-Valid-Password-984!",
            },
        )
        self.assertRedirects(response, reverse("tasks:dashboard"))
        self.assertTrue(User.objects.filter(username="charlie").exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), User.objects.get(username="charlie").pk)

    def test_task_list_only_shows_current_users_tasks(self):
        Task.objects.create(user=self.other_user, title="Private task")
        self.client.force_login(self.user)
        response = self.client.get(reverse("tasks:task_list"))
        self.assertContains(response, "Prepare report")
        self.assertNotContains(response, "Private task")

    def test_search_and_status_filters(self):
        Task.objects.create(user=self.user, title="Buy groceries", is_completed=True)
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("tasks:task_list"),
            {"q": "groceries", "status": "completed"},
        )
        self.assertContains(response, "Buy groceries")
        self.assertNotContains(response, "Prepare report")

    def test_create_task_assigns_logged_in_user(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("tasks:task_create"),
            {
                "title": "Call the dentist",
                "description": "",
                "due_date": "",
                "priority": Task.Priority.MEDIUM,
            },
        )
        self.assertRedirects(response, reverse("tasks:task_list"))
        task = Task.objects.get(title="Call the dentist")
        self.assertEqual(task.user, self.user)

    def test_owner_can_edit_task(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("tasks:task_update", kwargs={"pk": self.task.pk}),
            {
                "title": "Prepare final report",
                "description": "Updated details",
                "due_date": "2027-01-15",
                "priority": Task.Priority.MEDIUM,
            },
        )
        self.assertRedirects(response, reverse("tasks:task_list"))
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Prepare final report")
        self.assertEqual(self.task.priority, Task.Priority.MEDIUM)

    def test_owner_can_confirm_and_delete_task(self):
        self.client.force_login(self.user)
        delete_url = reverse("tasks:task_delete", kwargs={"pk": self.task.pk})
        response = self.client.get(delete_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Delete this task?")
        response = self.client.post(delete_url)
        self.assertRedirects(response, reverse("tasks:task_list"))
        self.assertFalse(Task.objects.filter(pk=self.task.pk).exists())

    def test_login_and_logout(self):
        response = self.client.post(
            reverse("login"),
            {"username": "alice", "password": "StrongPass123!"},
        )
        self.assertRedirects(response, reverse("tasks:dashboard"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_whitespace_title_is_rejected(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("tasks:task_create"),
            {"title": "   ", "description": "", "due_date": "", "priority": "low"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Task.objects.filter(title="   ").exists())

    def test_user_cannot_edit_or_delete_another_users_task(self):
        self.client.force_login(self.other_user)
        self.assertEqual(
            self.client.get(
                reverse("tasks:task_update", kwargs={"pk": self.task.pk})
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("tasks:task_delete", kwargs={"pk": self.task.pk})
            ).status_code,
            404,
        )
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())

    def test_toggle_requires_post_and_changes_task_state(self):
        self.client.force_login(self.user)
        toggle_url = reverse("tasks:task_toggle", kwargs={"pk": self.task.pk})
        self.client.get(toggle_url)
        self.task.refresh_from_db()
        self.assertFalse(self.task.is_completed)
        self.client.post(toggle_url)
        self.task.refresh_from_db()
        self.assertTrue(self.task.is_completed)
        self.client.post(toggle_url)
        self.task.refresh_from_db()
        self.assertFalse(self.task.is_completed)

    def test_dashboard_counts_only_current_users_tasks(self):
        Task.objects.create(user=self.user, title="Finished", is_completed=True)
        Task.objects.create(user=self.other_user, title="Other user's task")
        self.client.force_login(self.user)
        response = self.client.get(reverse("tasks:dashboard"))
        self.assertEqual(response.context["total_count"], 2)
        self.assertEqual(response.context["completed_count"], 1)
        self.assertEqual(response.context["pending_count"], 1)
