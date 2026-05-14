from ipware import get_client_ip


class IPDetectionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        client_ip, _ = get_client_ip(request)
        request.user_ip = client_ip  # Attach IP to request
        return self.get_response(request)
