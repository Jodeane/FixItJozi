from django.http import JsonResponse
from django.shortcuts import render


def response(request, status):
    titles = {400: "We could not read that request.", 403: "You cannot perform that action.",
        404: "That page could not be found.", 500: "Something went wrong on our side."}
    if request.path.startswith("/api/"):
        return JsonResponse({"error": {"code": f"http_{status}", "message": titles[status]}}, status=status)
    return render(request, "core/error.html", {"error_status": status, "error_title": titles[status]}, status=status)


def bad_request(request, exception):
    return response(request, 400)


def forbidden(request, exception):
    return response(request, 403)


def not_found(request, exception):
    return response(request, 404)


def server_error(request):
    return response(request, 500)


def csrf_failure(request, reason=""):
    if request.path.startswith("/api/"):
        return JsonResponse({"error": {"code": "csrf_failed", "message": "Refresh your CSRF token and try again."}}, status=403)
    return render(request, "core/error.html", {"error_status": 403,
        "error_title": "Your session needs a refresh.",
        "error_description": "Refresh the previous page before trying again. Your saved reports are safe."}, status=403)
