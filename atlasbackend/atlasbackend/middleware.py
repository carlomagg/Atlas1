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
        img_src = "img-src https://res.cloudinary.com data: blob:;"
        media_src = "media-src https://res.cloudinary.com;"

        directives = []
        # If CSP already present, append/merge conservatively
        if csp:
            directives.append(csp.rstrip(';'))
        directives.append(img_src)
        directives.append(media_src)

        response["Content-Security-Policy"] = "; ".join(directives)
        return response
