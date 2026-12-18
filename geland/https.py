"""HTTPS transport with a public trust-store fallback for expired chains."""
import ssl
import urllib.error
import urllib.request

import certifi


def open_https(request, redirect_handler, *, timeout):
    try:
        return urllib.request.build_opener(redirect_handler()).open(request, timeout=timeout)
    except urllib.error.URLError as exc:
        reason = exc.reason
        if not isinstance(reason, ssl.SSLCertVerificationError) or reason.verify_code != 10:
            raise

    context = ssl.create_default_context(cafile=certifi.where())
    return urllib.request.build_opener(
        redirect_handler(), urllib.request.HTTPSHandler(context=context)
    ).open(request, timeout=timeout)
