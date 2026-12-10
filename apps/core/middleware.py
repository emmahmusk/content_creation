class AdminNoIndexMiddleware:
    """Keep Django staff pages out of search indexes without changing access."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if "/admin/" in request.path or request.path.rstrip("/") == "/admin":
            response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
        return response
