from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'core'
    default_auto_field = 'django.db.models.BigAutoField'

    def ready(self):
        from django.contrib.auth.models import User
        from django.db.models.signals import post_save

        def create_user_profile(sender, instance, created, **kwargs):
            if created:
                from core.models import UserProfile
                UserProfile.objects.get_or_create(user=instance)

        post_save.connect(create_user_profile, sender=User)
