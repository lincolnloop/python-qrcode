<div class="atelier-page-head" markdown>

<div class="atelier-art atelier-page-head__art" aria-hidden="true">
--8<-- "web.svg"
</div>

<div class="atelier-page-head__copy" markdown>

# On the Web

Put a QR code in a page, or serve one from its own URL, with Django, Flask, FastAPI or anything else that speaks HTTP.
{ .qr-intro }

</div>

</div>

## Choose how to serve it

| | Good for | How |
| --- | --- | --- |
| **Inline SVG** | A code on one page, sharp at any size | `str(img)` in the template, marked as safe HTML |
| **Data URI** | An `<img>` without a second request | `<img src="...">` with `img.to_data_uri()` |
| **Its own URL** | Codes which are cached, downloaded or linked to | A view returning `img.to_bytes()` |

If in doubt, use inline SVG. The examples use the `"svg-path-fill"` factory, which is compact and has a white background. `"svg-path"` has a transparent one, so its dark modules disappear on a dark page.

## Framework examples

Each example has a page at `/events/1/` with its own QR code inline, and the same code as an image at `/events/1/qr.svg`.

=== "Django"

    ```python title="views.py"
    import qrcode
    from django.http import HttpResponse
    from django.shortcuts import render
    from django.urls import reverse
    from django.utils.safestring import mark_safe


    def event_code(request, pk):
        url = request.build_absolute_uri(reverse("event", args=[pk]))
        return qrcode.make(url, image_factory="svg-path-fill")


    def event(request, pk):
        qr = mark_safe(str(event_code(request, pk)))
        return render(request, "event.html", {"qr": qr})


    def event_qr(request, pk):
        return HttpResponse(
            event_code(request, pk).to_bytes(),
            content_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=86400"},
        )
    ```

    ```python title="urls.py"
    from django.urls import path

    from . import views

    urlpatterns = [
        path("events/<int:pk>/", views.event, name="event"),
        path("events/<int:pk>/qr.svg", views.event_qr, name="event-qr"),
    ]
    ```

=== "Flask"

    ```python title="app.py"
    import qrcode
    from flask import Flask, Response, render_template, url_for
    from markupsafe import Markup

    app = Flask(__name__)


    def event_code(pk):
        url = url_for("event", pk=pk, _external=True)
        return qrcode.make(url, image_factory="svg-path-fill")


    @app.get("/events/<int:pk>/")
    def event(pk):
        return render_template("event.html", qr=Markup(str(event_code(pk))))


    @app.get("/events/<int:pk>/qr.svg")
    def event_qr(pk):
        return Response(
            event_code(pk).to_bytes(),
            mimetype="image/svg+xml",
            headers={"Cache-Control": "public, max-age=86400"},
        )
    ```

=== "FastAPI"

    ```python title="main.py"
    import qrcode
    from fastapi import FastAPI, Request, Response
    from fastapi.templating import Jinja2Templates
    from markupsafe import Markup

    app = FastAPI()
    templates = Jinja2Templates(directory="templates")


    def event_code(request, pk):
        url = str(request.url_for("event", pk=pk))
        return qrcode.make(url, image_factory="svg-path-fill")


    @app.get("/events/{pk}/")
    def event(request: Request, pk: int):
        qr = Markup(str(event_code(request, pk)))
        return templates.TemplateResponse(request, "event.html", {"qr": qr})


    @app.get("/events/{pk}/qr.svg")
    def event_qr(request: Request, pk: int):
        return Response(
            event_code(request, pk).to_bytes(),
            media_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=86400"},
        )
    ```

    Making a code is CPU work, so use `def` rather than `async def`: FastAPI then runs it in a thread, and other requests aren't held up. Templates need `jinja2` installed. The same `Response` and `Jinja2Templates` come from Starlette, if you use it directly.

=== "Anything else"

    All a framework needs is the bytes and their content type. This is a whole WSGI app, using only the standard library:

    ```python title="wsgi.py"
    import qrcode


    def application(environ, start_response):
        img = qrcode.make("https://example.com/", image_factory="svg-path-fill")
        body = img.to_bytes()
        start_response(
            "200 OK",
            [
                ("Content-Type", "image/svg+xml"),
                ("Content-Length", str(len(body))),
                ("Cache-Control", "public, max-age=86400"),
            ],
        )
        return [body]


    if __name__ == "__main__":
        from wsgiref.simple_server import make_server

        make_server("127.0.0.1", 8000, application).serve_forever()
    ```

    Run it with `python wsgi.py` to try it, and with a production WSGI server to deploy it.

The template is the same for Django, Flask and FastAPI:

```html title="templates/event.html"
<div class="qr" role="img" aria-label="QR code for this event's page">
  {{ qr }}
</div>

<style>
  .qr svg { display: block; width: 12rem; height: auto; }
</style>
```

SVGs have no size of their own, so set one in CSS. For the image view, use an `<img>` with a `width`:

```html
<img src="/events/1/qr.svg" width="192" height="192" alt="QR code for this event's page">
```

Marking the SVG as safe is fine here: the data is drawn as modules, not written into the markup. Don't mark anything else in the page as safe along with it.

### PNG and data URIs

For a PNG, use `image_factory="png"` and the `image/png` content type. A data URI needs no view of its own, and no marking as safe. Pass `img.to_data_uri()` to the template as `src`:

```html
<img src="{{ src }}" width="192" height="192" alt="QR code for this event's page">
```

If your site has a Content Security Policy, its `img-src` must allow `data:`. Inline SVG doesn't need that.

### Downloads

Add a `Content-Disposition` header to the image view to save the file rather than show it:

```python
headers = {"Content-Disposition": 'attachment; filename="event-qr.svg"'}
```

## Before you go live

### Choose the data yourself

Build the data on the server, from an ID or a route as above. A view like `/qr?data=...` lets anyone make codes for any site from your domain, with your colors and logo.

The examples take the domain from the request's `Host` header. Tell your framework which hosts to accept, or a forged one could end up in a cached code: `ALLOWED_HOSTS` in Django, `TRUSTED_HOSTS` in Flask 3.1+ and `TrustedHostMiddleware` in FastAPI.

### Limit visitors' input

If visitors do supply the data, cap its length. Long data is slow to encode, and makes a code too dense to scan easily. Data which can't fit at all raises `qrcode.DataOverflowError`, a `ValueError`.

```python
import qrcode

MAX_LENGTH = 300


def visitor_code(data):
    if not data or len(data) > MAX_LENGTH:
        raise ValueError(f"Enter 1 to {MAX_LENGTH} characters.")
    return qrcode.make(data, image_factory="svg-path-fill")
```

Turn that `ValueError` into a 400 response. Don't pass options such as `box_size`, `border` or `image_factory` straight from the request, and never `embedded_image_path`, which opens a file on your server. Offer a few named sizes or styles instead.

### Keep secrets out of URLs and caches

Codes for two-factor setup, sign-in links and Wi-Fi passwords contain the secret itself. Put them inline in a page only that person can see, and send that page with `Cache-Control: no-store`. Don't give them a URL with the secret in it, which ends up in logs and browser history, and don't send the secret to an outside QR code service.

### Make it usable without scanning

Someone reading on their phone can't scan its own screen. Put a normal link next to the code, and describe where it goes in the `alt` text or `aria-label`. Leave the quiet zone (`border`) in place, and don't let dark mode styles invert the code.

## Email

Many email clients block data URIs and don't show SVG, so attach a PNG and refer to it by its content ID:

```python
from email.message import EmailMessage
from email.utils import make_msgid

import qrcode

img = qrcode.make("https://example.com/tickets/1/", image_factory="png")
cid = make_msgid()

msg = EmailMessage()
msg["Subject"] = "Your ticket"
msg.set_content("Your ticket: https://example.com/tickets/1/")
msg.add_alternative(
    f'<img src="cid:{cid[1:-1]}" width="290" alt="QR code for your ticket">',
    subtype="html",
)
msg.get_payload()[1].add_related(
    img.to_bytes(), maintype="image", subtype="png", cid=cid
)
```
