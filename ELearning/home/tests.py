from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from django.core import mail


class StudentRegistrationEmailTest(TestCase):
    def test_student_signup_sends_welcome_email(self):
        # Ensure outbox is empty initially
        self.assertEqual(len(mail.outbox), 0)

        # Post registration data to student signup page
        response = self.client.post(reverse('signup'), {
            'name': 'Test Student',
            'email': 'student@example.com',
            'password': 'password123'
        })

        # Assert correct redirection and that user was created in DB
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse('profile')))

        # Assert student user details
        user = User.objects.get(email='student@example.com')
        self.assertEqual(user.first_name, 'Test Student')
        self.assertFalse(user.is_staff)

        # Assert email was sent
        self.assertEqual(len(mail.outbox), 1)
        welcome_email = mail.outbox[0]

        # Verify subject & recipients
        self.assertEqual(welcome_email.subject, 'Welcome to TechNova, Test Student!')
        self.assertEqual(welcome_email.to, ['student@example.com'])
        self.assertIn('Test Student', welcome_email.body)
        self.assertIn('student@example.com', welcome_email.body)
