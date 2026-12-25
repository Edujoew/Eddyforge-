from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from .models import (
    ClientProject,
    ContactMessage,
    LabExperiment,
    Milestone,
    NowUpdate,
    Post,
    Project,
    ProjectInquiry,
    Service,
    SharedLink,
)
from .views import portal_dashboard


class PublicPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.project = Project.objects.create(
            title="Example project",
            slug="example-project",
            description="An example case study.",
            is_published=True,
        )
        cls.service = Service.objects.create(
            title="Example service",
            slug="example-service",
            description="An example service.",
            is_published=True,
        )
        cls.post = Post.objects.create(
            title="Example post",
            slug="example-post",
            excerpt="An example article.",
            body="Article body.",
            is_published=True,
            published_at=timezone.now(),
        )
        LabExperiment.objects.create(
            title="Contrast checker",
            slug="contrast-checker",
            summary="Check text contrast.",
            demo_path="lab/contrast-checker/index.html",
            is_published=True,
        )
        NowUpdate.objects.create(body="Working on the portfolio.", is_published=True)

    def test_public_pages_render(self):
        paths = (
            "/",
            "/about/",
            "/contact/",
            "/projects/",
            self.project.get_absolute_url(),
            "/start/",
            "/start/thanks/",
            "/blog/",
            self.post.get_absolute_url(),
            "/blog/feed.xml",
            "/services/",
            self.service.get_absolute_url(),
            "/resume/",
            "/privacy/",
            "/uses/",
            "/now/",
            "/lab/",
            "/lab/contrast-checker/",
            "/robots.txt",
            "/sitemap.xml",
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_contact_form_persists_valid_message(self):
        response = self.client.post(
            "/contact/",
            {
                "first_name": "Ada",
                "last_name": "Lovelace",
                "email": "ada@example.com",
                "service_needed": "custom_software",
                "project_brief": "Build a useful application.",
            },
        )
        self.assertRedirects(response, "/contact/")
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_project_inquiry_persists_valid_submission(self):
        response = self.client.post(
            "/start/",
            {
                "name": "Ada Lovelace",
                "email": "ada@example.com",
                "company": "Analytical Engines",
                "project_type": "custom_software",
                "budget_range": "500_1500",
                "timeline": "2_4_weeks",
                "description": "Build a useful application.",
                "reference_links": "https://example.com",
                "website": "",
            },
        )
        self.assertRedirects(response, "/start/thanks/")
        self.assertEqual(ProjectInquiry.objects.count(), 1)

    @override_settings(DEBUG=False)
    def test_unknown_page_uses_branded_not_found_response(self):
        response = self.client.get("/does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page not found", status_code=404)

    def test_privacy_notice_describes_actual_storage_and_external_assets(self):
        response = self.client.get("/privacy/")
        for expected in (
            "project brief",
            "reference links",
            "eddyforge_content_override",
            "fonts.googleapis.com",
            "cdn.jsdelivr.net",
            "cdnjs.cloudflare.com",
            "does not configure analytics",
            "configured database",
        ):
            with self.subTest(expected=expected):
                self.assertContains(response, expected, status_code=200)

    def test_main_navigation_hides_admin_entry_points_from_non_staff(self):
        response = self.client.get("/")
        self.assertNotContains(response, 'href="/admin/"')
        self.assertNotContains(response, 'href="/admin-panel/login/"')
        admin_response = self.client.get("/admin/")
        self.assertEqual(admin_response.status_code, 302)
        self.assertEqual(admin_response["Location"], "/admin/login/?next=/admin/")

        regular_user = get_user_model().objects.create_user(
            username="regular-navigation-user",
            password="safe-test-password",
        )
        self.client.force_login(regular_user)
        response = self.client.get("/")
        self.assertNotContains(response, 'href="/admin/"')
        self.assertNotContains(response, 'href="/admin-panel/login/"')

        staff_user = get_user_model().objects.create_user(
            username="staff-navigation-user",
            password="safe-test-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)
        response = self.client.get("/")
        self.assertContains(response, 'href="/admin/"')
        self.assertContains(response, 'href="/admin-panel/login/"')

    def test_resume_uses_published_database_projects(self):
        response = self.client.get("/resume/")
        self.assertContains(response, self.project.title)
        self.assertNotContains(response, "University Resource Booking System (URBS)")
        self.assertContains(response, "2+ years")


class ClientPortalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.client_user = user_model.objects.create_user(
            username="client",
            password="safe-test-password",
        )
        cls.other_user = user_model.objects.create_user(
            username="another-client",
            password="safe-test-password",
        )
        cls.staff_user = user_model.objects.create_user(
            username="staff",
            password="safe-test-password",
            is_staff=True,
        )
        cls.project = ClientProject.objects.create(
            client=cls.client_user,
            title="Private project",
            slug="private-project",
            summary="A client-only project.",
            status="in_progress",
        )
        cls.other_project = ClientProject.objects.create(
            client=cls.other_user,
            title="Another private project",
            slug="another-private-project",
        )
        cls.milestone = Milestone.objects.create(
            project=cls.project,
            title="First milestone",
            details="Project work is underway.",
            status="in_progress",
        )
        SharedLink.objects.create(
            project=cls.project,
            title="Active resource",
            url="https://example.com/resource",
        )
        SharedLink.objects.create(
            project=cls.project,
            title="Expired resource",
            url="https://example.com/expired",
            expires_at=timezone.now() - timedelta(days=1),
        )

    def test_anonymous_portal_requests_redirect_to_login(self):
        for path in (
            "/portal/",
            "/portal/password/",
            self.project.get_absolute_url(),
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertRedirects(
                    response,
                    f"/portal/login/?next={path}",
                    fetch_redirect_response=False,
                )

    def test_portal_login_authenticates_and_redirects_to_dashboard(self):
        response = self.client.post(
            "/portal/login/",
            {"username": "client", "password": "safe-test-password"},
        )
        self.assertRedirects(response, "/portal/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/portal/").status_code, 403)

        self.client.force_login(self.staff_user)
        self.assertContains(self.client.get("/portal/"), "Private project")

    def test_inactive_staff_cannot_open_portal_dashboard(self):
        inactive_staff = get_user_model().objects.create_user(
            username="inactive-staff",
            password="safe-test-password",
            is_active=False,
            is_staff=True,
        )
        request = RequestFactory().get("/portal/")
        request.user = inactive_staff

        with self.assertRaises(PermissionDenied):
            portal_dashboard(request)

    def test_client_cannot_view_another_clients_project(self):
        self.client.force_login(self.client_user)
        response = self.client.get(self.other_project.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_project_detail_shows_milestones_and_only_current_links(self):
        self.client.force_login(self.client_user)
        response = self.client.get(self.project.get_absolute_url())
        self.assertContains(response, self.milestone.title)
        self.assertContains(response, "Active resource")
        self.assertNotContains(response, "Expired resource")

    def test_legacy_admin_panel_is_staff_only(self):
        anonymous_response = self.client.get("/admin-panel/")
        self.assertEqual(anonymous_response.status_code, 302)
        self.assertEqual(
            anonymous_response["Location"],
            "/admin-panel/login/?next=/admin-panel/",
        )
        self.client.force_login(self.client_user)
        self.assertNotEqual(self.client.get("/admin-panel/").status_code, 200)
        self.client.force_login(self.staff_user)
        self.assertEqual(self.client.get("/admin-panel/").status_code, 200)

    def test_admin_panel_login_accepts_staff_and_returns_to_panel(self):
        response = self.client.post(
            "/admin-panel/login/",
            {"username": "staff", "password": "safe-test-password"},
        )
        self.assertRedirects(response, "/admin-panel/")
        self.assertEqual(self.client.get("/admin-panel/").status_code, 200)

    def test_admin_panel_login_rejects_non_staff_users(self):
        response = self.client.post(
            "/admin-panel/login/",
            {"username": "client", "password": "safe-test-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_admin_panel_logout_uses_its_own_route(self):
        self.client.force_login(self.staff_user)
        self.assertEqual(self.client.get("/admin-panel/logout/").status_code, 405)
        response = self.client.post("/admin-panel/logout/")
        self.assertRedirects(response, "/admin-panel/login/")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_uses_post_and_clears_authentication(self):
        self.client.force_login(self.client_user)
        self.assertEqual(self.client.get("/portal/logout/").status_code, 405)
        response = self.client.post("/portal/logout/")
        self.assertRedirects(response, "/portal/login/")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_client_cannot_open_django_admin(self):
        self.client.force_login(self.client_user)
        self.assertNotEqual(self.client.get("/admin/").status_code, 200)

    def test_client_can_change_password(self):
        self.client.force_login(self.client_user)
        self.assertEqual(self.client.get("/portal/password/").status_code, 200)
        response = self.client.post(
            "/portal/password/",
            {
                "old_password": "safe-test-password",
                "new_password1": "new-safe-test-password-123",
                "new_password2": "new-safe-test-password-123",
            },
        )
        self.assertRedirects(response, "/portal/", fetch_redirect_response=False)
        self.client.logout()
        self.assertTrue(
            get_user_model().objects.get(pk=self.client_user.pk).check_password(
                "new-safe-test-password-123"
            )
        )
        self.assertTrue(
            self.client.login(
                username="client",
                password="new-safe-test-password-123",
            )
        )


class LaunchManagementCommandsTests(TestCase):
    def test_create_client_is_idempotent_and_prints_password_only_once(self):
        first_output = StringIO()
        call_command(
            "create_client",
            username="launch-client",
            email="launch@example.com",
            project_title="Launch Project",
            stdout=first_output,
        )
        temporary_password = first_output.getvalue().split(
            "Temporary password (shown once): ", 1
        )[1].splitlines()[0]
        self.assertGreaterEqual(len(temporary_password), 16)

        second_output = StringIO()
        call_command(
            "create_client",
            username="launch-client",
            email="changed@example.com",
            project_title="Launch Project",
            status="complete",
            stdout=second_output,
        )
        self.assertNotIn("password", second_output.getvalue().lower())
        user = get_user_model().objects.get(username="launch-client")
        self.assertEqual(user.email, "launch@example.com")
        self.assertTrue(user.check_password(temporary_password))
        self.assertEqual(ClientProject.objects.filter(client=user).count(), 1)

    def test_create_client_refuses_to_modify_staff_account(self):
        staff = get_user_model().objects.create_user(
            username="protected-staff",
            email="staff@example.com",
            password="safe-test-password",
            is_staff=True,
        )
        with self.assertRaises(CommandError):
            call_command(
                "create_client",
                username=staff.username,
                email="attacker@example.com",
                project_title="Do not create",
            )
        staff.refresh_from_db()
        self.assertEqual(staff.email, "staff@example.com")

    def test_content_gaps_is_read_only_and_reports_empty_sections(self):
        Project.objects.create(
            title="Content gap test",
            slug="content-gap-test",
            description="A test project.",
        )
        output = StringIO()
        before = Project.objects.count()
        call_command("content_gaps", stdout=output)
        self.assertEqual(Project.objects.count(), before)
        self.assertIn("Hardware", output.getvalue())
        self.assertIn("experience", output.getvalue())
        self.assertIn(", results, stack, cover", output.getvalue())
