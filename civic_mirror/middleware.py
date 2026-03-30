from django.http import HttpResponsePermanentRedirect


class CanonicalDomainMiddleware:
    """Redirect Railway subdomain to civic-mirror.com for SEO."""

    CANONICAL_HOST = 'civic-mirror.com'

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().split(':')[0]
        if host.endswith('.railway.app') or host.endswith('.up.railway.app'):
            return HttpResponsePermanentRedirect(
                f'https://{self.CANONICAL_HOST}{request.get_full_path()}'
            )
        return self.get_response(request)


class CSPMiddleware:
    """Add Content-Security-Policy header to all responses."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        is_contribute = request.path.startswith('/contribute')
        if is_contribute:
            response['Permissions-Policy'] = (
                "camera=(self), microphone=(self), geolocation=(self), "
                "payment=(), usb=(), interest-cohort=()"
            )
        else:
            response['Permissions-Policy'] = (
                "camera=(), microphone=(), geolocation=(self), "
                "payment=(), usb=(), interest-cohort=()"
            )
        response['Content-Security-Policy'] = (
            "default-src 'self'; "
            "script-src 'self' https://unpkg.com https://maps.googleapis.com https://www.instagram.com; "
            "style-src 'self' 'unsafe-inline' https://unpkg.com; "
            "img-src 'self' data: blob: https://pub-87d3112d621c45cc877443c5097f0d26.r2.dev https://*.basemaps.cartocdn.com; "
            "font-src 'self'; "
            "connect-src 'self' https://maps.googleapis.com; "
            "media-src 'self' blob: https://pub-87d3112d621c45cc877443c5097f0d26.r2.dev; "
            "frame-src 'self' https://www.youtube.com https://youtube.com "
            "https://www.tiktok.com https://www.youtube-nocookie.com "
            "https://www.facebook.com https://www.instagram.com; "
            "form-action 'self'; "
            "base-uri 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'none';"
        )
        return response
