import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Comment, Course, Enrollment

User = get_user_model()

# Save uploaded test files in a temp folder, not in the real media folder
TEST_MEDIA_ROOT = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class CourseAccessTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.student = User.objects.create_user(username='student', password='pass12345')
        self.buyer = User.objects.create_user(username='buyer', password='pass12345')
        self.staff = User.objects.create_user(username='staff', password='pass12345', is_staff=True)
        self.course = Course.objects.create(
            title='Django Basics',
            slug='django-basics',
            description='Learn Django',
            price='20.00',
            video=SimpleUploadedFile('lesson.mp4', b'video-bytes', content_type='video/mp4'),
        )
        Enrollment.objects.create(user=self.buyer, course=self.course)
        self.detail_url = reverse('courses:course_detail', args=[self.course.slug])
        self.video_url = reverse('courses:course_video', args=[self.course.slug])

    # Course page

    def test_visitor_sees_locked_course(self):
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context['has_access'])
        self.assertNotContains(response, self.video_url)

    def test_buyer_sees_video(self):
        self.client.login(username='buyer', password='pass12345')
        response = self.client.get(self.detail_url)
        self.assertTrue(response.context['has_access'])
        self.assertContains(response, self.video_url)

    def test_unpublished_course_returns_404(self):
        self.course.is_published = False
        self.course.save()
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 404)

    # Video file

    def test_visitor_cannot_open_video_link(self):
        response = self.client.get(self.video_url)
        self.assertEqual(response.status_code, 403)

    def test_student_who_did_not_buy_cannot_open_video_link(self):
        self.client.login(username='student', password='pass12345')
        response = self.client.get(self.video_url)
        self.assertEqual(response.status_code, 403)

    def test_buyer_can_open_video_link(self):
        self.client.login(username='buyer', password='pass12345')
        response = self.client.get(self.video_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'video-bytes')

    def test_staff_can_open_video_link(self):
        self.client.login(username='staff', password='pass12345')
        response = self.client.get(self.video_url)
        self.assertEqual(response.status_code, 200)

    def test_video_file_is_not_public_in_media(self):
        response = self.client.get('/media/' + self.course.video.name)
        self.assertEqual(response.status_code, 404)

    # Comments

    def test_student_who_did_not_buy_cannot_comment(self):
        self.client.login(username='student', password='pass12345')
        self.client.post(self.detail_url, {'body': 'Hello'})
        self.assertEqual(Comment.objects.count(), 0)

    def test_visitor_cannot_comment(self):
        self.client.post(self.detail_url, {'body': 'Hello'})
        self.assertEqual(Comment.objects.count(), 0)

    def test_buyer_can_comment_and_reply(self):
        self.client.login(username='buyer', password='pass12345')
        self.client.post(self.detail_url, {'body': 'First comment'})
        comment = Comment.objects.get()

        self.client.post(self.detail_url, {'body': 'A reply', 'parent_id': comment.id})
        reply = Comment.objects.get(body='A reply')
        self.assertEqual(reply.parent, comment)
        self.assertEqual(reply.user, self.buyer)

    def test_cannot_reply_to_comment_from_another_course(self):
        other_course = Course.objects.create(title='Other', description='x', price='5.00')
        other_comment = Comment.objects.create(course=other_course, user=self.staff, body='x')

        self.client.login(username='buyer', password='pass12345')
        response = self.client.post(self.detail_url, {'body': 'reply', 'parent_id': other_comment.id})
        self.assertEqual(response.status_code, 404)


class CourseSlugTests(TestCase):
    def test_same_title_gets_different_slug(self):
        first = Course.objects.create(title='Python', description='x', price='10.00')
        second = Course.objects.create(title='Python', description='x', price='10.00')
        self.assertEqual(first.slug, 'python')
        self.assertEqual(second.slug, 'python-2')
