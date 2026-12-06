import os

from waitress import serve

from canteen.wsgi import application


def main():
    options = {
        "host": os.environ.get("CANTEEN_BIND", "127.0.0.1"),
        "port": int(os.environ.get("PORT", "8000")),
        "max_request_body_size": 3 * 1024 * 1024,
        "clear_untrusted_proxy_headers": True,
    }
    trusted_proxy = os.environ.get("CANTEEN_TRUSTED_PROXY")
    if trusted_proxy:
        options["trusted_proxy"] = trusted_proxy
        options["trusted_proxy_headers"] = {"x-forwarded-proto"}
    if os.environ.get("CANTEEN_EDGE_HTTPS") == "1":
        options["url_scheme"] = "https"
    serve(application, **options)


if __name__ == "__main__":
    main()
