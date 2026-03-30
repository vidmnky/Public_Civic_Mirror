from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django_ratelimit.decorators import ratelimit
from core.views import signup

# Rate-limit login to prevent brute-force attacks
_login_view = ratelimit(key='ip', rate='10/m', method='POST', block=True)(
    auth_views.LoginView.as_view(template_name='core/login.html')
)

from core.views import robots_txt, sitemap_xml, sitemap_pages_xml, sitemap_officials_xml

urlpatterns = [
    path('robots.txt', robots_txt, name='robots_txt'),
    path('sitemap.xml', sitemap_xml, name='sitemap_xml'),
    path('sitemap-pages.xml', sitemap_pages_xml, name='sitemap_pages_xml'),
    path('sitemap-officials-<int:chunk>.xml', sitemap_officials_xml, name='sitemap_officials_xml'),
    path('admin/', admin.site.urls),
    path('login/', _login_view, name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('signup/', signup, name='signup'),
    path('', include('core.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
