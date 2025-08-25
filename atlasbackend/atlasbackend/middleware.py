from django.utils.deprecation import MiddlewareMixin


class CloudinaryCSPMiddleware(MiddlewareMixin):
    """
    Adds minimal CSP directives to allow Cloudinary-hosted assets for images and media.
    If you already manage CSP at your proxy (e.g., Nginx) or via django-csp, you can remove this
    and configure it there instead.
    """

    def process_response(self, request, response):
        csp = response.get("Content-Security-Policy", "")
        # Desired directives
        # Allow admin/static icons (self) and Cloudinary-hosted assets
        img_src = "img-src 'self' https://res.cloudinary.com data: blob:;"
        media_src = "media-src 'self' https://res.cloudinary.com;"
        # Reasonable defaults for fonts/styles used by admin
        font_src = "font-src 'self' data:;"
        style_src = "style-src 'self' 'unsafe-inline';"

        directives = []
        # If CSP already present, append/merge conservatively
        if csp:
            directives.append(csp.rstrip(';'))
        directives.append(img_src)
        directives.append(media_src)
        directives.append(font_src)
        directives.append(style_src)

        response["Content-Security-Policy"] = "; ".join(directives)
        return response
