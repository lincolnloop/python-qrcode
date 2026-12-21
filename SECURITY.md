# Security policy

## Reporting a vulnerability

Please report a vulnerability privately, not in a public issue: use [Report a vulnerability](https://github.com/lincolnloop/python-qrcode/security/advisories/new) on GitHub.

Say which version you use, and include the smallest example which shows the problem. We'll reply in the report, and credit you in the advisory unless you'd rather we didn't.

## Supported versions

Security fixes are released for the current major version and for the one before it.

## What counts

From version 9.0, the library is meant to be safe with these from someone you don't trust:

- **The data to encode.** Data which is too long for a QR code raises `DataOverflowError` before any of it is encoded.
- **Sizes**, such as `box_size`, `border` and `version`. PNG, Pillow and text output [have a largest size](docs/guides/output-formats.md#image-dimensions) and raise `ValueError` past it. SVG has none, as a larger size doesn't make a larger file.
- **Colors and SVG attribute values**, which are escaped. SVG tag and attribute names are checked.
- **Logo and image mask artwork** given to the PNG and SVG factories, which [has size limits](docs/guides/styling.md#artwork-for-masks-and-logos). The Pillow factory opens artwork with Pillow, under Pillow's own limits.

So a report is welcome when one of those runs code, puts markup into an SVG, or uses far more time or memory than its size explains.

These need to come from you, or to be checked by you first:

- **Image factory names.** `image_factory="package.module.Class"` and `qr --factory` import the path they are given, which runs its code.
- **File paths**, for artwork and for output. They are opened as given.
- **Arguments to `qr`.** Put `--` before data which may start with a dash. See [data and options from elsewhere](docs/reference/cli.md#data-and-options-from-elsewhere).

What a QR code says is up to whoever made it. The library encodes any data, a link to somewhere harmful included, and that isn't a vulnerability in the library.
