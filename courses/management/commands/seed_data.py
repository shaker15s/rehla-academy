import json
from pathlib import Path

from django.core.management.base import BaseCommand

from blog.models import Post
from courses.models import Course

DATA_FILE = Path(__file__).resolve().parent / 'seed_data.json'


class Command(BaseCommand):
    help = 'Add demo courses and blog posts to the database.'

    def handle(self, *args, **options):
        data = json.loads(DATA_FILE.read_text(encoding='utf-8'))

        for item in data['courses']:
            slug = item.pop('slug')
            course, created = Course.objects.update_or_create(slug=slug, defaults=item)
            self.stdout.write(f"{'Created' if created else 'Updated'} course: {course.title}")

        for item in data['posts']:
            slug = item.pop('slug')
            post, created = Post.objects.update_or_create(slug=slug, defaults=item)
            self.stdout.write(f"{'Created' if created else 'Updated'} post: {post.title}")

        self.stdout.write(self.style.SUCCESS('Demo data is ready.'))
