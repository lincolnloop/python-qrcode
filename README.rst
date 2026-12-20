=============================
Pure python QR Code generator
=============================

Generate QR codes.

A standard install can render QR codes directly to the console or generate SVG
files without any extra dependencies::

    pip install qrcode

PNG output needs no extra dependencies either.

For more image functionality, install qrcode with the ``pil`` dependency so
that pillow_ is installed and can be used for generating images::

    pip install "qrcode[pil]"

.. _pillow: https://pypi.python.org/pypi/Pillow


What is a QR Code?
==================

A Quick Response code is a two-dimensional pictographic code used for its fast
readability and comparatively large storage capacity. The code consists of
black modules arranged in a square pattern on a white background. The
information encoded can be made up of any kind of data (e.g., binary,
alphanumeric, or Kanji symbols)

Usage
=====

From the command line, use the installed ``qr`` script::

    qr "Some text" > test.png

Use ``--box-size`` and ``--border`` to change the size of the image, which is
``(modules + 2 * border) * box_size`` pixels square::

    qr --box-size=20 --border=2 "Some text" > test.png

Or in Python, use the ``make`` shortcut function:

.. code:: python

    import qrcode
    img = qrcode.make('Some data here')
    type(img)  # qrcode.image.pil.PilImage
    img.save("some_file.png")

Advanced Usage
--------------

For more control, use the ``QRCode`` class. For example:

.. code:: python

    import qrcode
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data('Some data')
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

The ``version`` parameter is an integer from 1 to 40 that controls the size of
the QR Code (the smallest, version 1, is a 21x21 matrix).
Set to ``None`` and use the ``fit`` parameter when making the code to determine
this automatically.

``fill_color`` and ``back_color`` change the color of the modules and of the
background, with the Pillow factories (``PilImage``, the default when Pillow is
installed, and ``StyledPilImage``). Both accept color names, hex strings and RGB
tuples, and ``back_color`` may be ``"transparent"``. The pure Python PNG factory
takes them too. SVG factories ignore them (see SVG_ below for coloring an SVG).

.. code:: python


    img = qr.make_image(back_color=(255, 195, 235), fill_color=(55, 95, 35))

The ``error_correction`` parameter controls the error correction used for the
QR Code. The following four constants are made available on the ``qrcode``
package:

``ERROR_CORRECT_L``
    About 7% or less errors can be corrected.
``ERROR_CORRECT_M`` (default)
    About 15% or less errors can be corrected.
``ERROR_CORRECT_Q``
    About 25% or less errors can be corrected.
``ERROR_CORRECT_H``.
    About 30% or less errors can be corrected.

The ``box_size`` parameter controls how many pixels each "box" of the QR code
is. For SVG images it sets the units of the ``viewBox`` rather than the size on
screen.

The ``border`` parameter controls how many boxes thick the border should be
(the default is 4, which is the minimum according to the specs).

With the Pillow image factory, ``make_image()`` returns a wrapper around the
Pillow image. The wrapper's ``width`` is not in pixels: it counts QR modules,
without the border. For the size of the image in pixels, including the border,
use ``pixel_size`` when laying out or pasting the QR code.

.. code:: python

    img = qrcode.make("Some data")
    img.width  # 21 modules
    img.pixel_size  # 290 pixels, as is img.size[0]

To put the image straight into a page, ``to_data_uri()`` gives a ``data:`` URI
for an ``<img src>`` or a CSS ``url()``. A PNG one is the smallest: less than
half the size of the same code from the SVG path factory, and a small fraction
of the size of one from the simple SVG factory. Email clients usually block
them: attach the image and refer to it by Content-ID there instead.

.. code:: python

    img = qrcode.make("Some data")
    html = f'<img src="{img.to_data_uri()}" alt="QR code">'

Other image factories
=====================

You can encode as SVG or HTML, or use a new pure Python image processor to
encode to PNG images.

The Python examples below use the ``make`` shortcut. The same ``image_factory``
keyword argument is a valid option for the ``QRCode`` class for more advanced
usage.

SVG
---

You can create the entire SVG or an SVG fragment. When building an entire SVG
image, you can use the factory that combines as a path (recommended, and
default for the script) or a factory that creates a simple set of rectangles.

From your command line::

    qr --factory=svg-path "Some text" > test.svg
    qr --factory=svg "Some text" > test.svg
    qr --factory=svg-fragment "Some text" > test.svg

Or in Python:

.. code:: python


    import qrcode
    import qrcode.image.svg
    
    method = input("What method? (basic, fragment, path): ")
    
    if method == 'basic':
        # Simple factory, just a set of rects.
        factory = qrcode.image.svg.SvgImage
    elif method == 'fragment':
        # Fragment factory (no standalone header)
        factory = qrcode.image.svg.SvgFragmentImage
    else:
        # Combined path factory, fixes white space that may occur when zooming
        factory = qrcode.image.svg.SvgPathImage
    
    img = qrcode.make('Some data here', image_factory=factory)
    
    img.save('some_file.svg')

The path factory draws the outlines of the dark areas rather than a square for
each module, in a single ``<path>`` with ``fill-rule="evenodd"``. This makes a
file about a sixteenth of the size of the one from the simple factory, and
leaves no hairlines between modules at any zoom level. A module drawer other
than the default (see `Styled Image`_) draws each module separately instead.

Two other related factories are available that work the same, but also fill the
background of the SVG with white::

    qrcode.image.svg.SvgFillImage
    qrcode.image.svg.SvgPathFillImage

SVG images have no fixed size, so they scale to fill the space they are shown
in. To give one a size, pass ``width`` and ``height``:

.. code:: python

    import qrcode
    from qrcode.image.svg import SvgPathImage

    qr = qrcode.QRCode(image_factory=SvgPathImage)
    qr.add_data('Some data here')
    img = qr.make_image(width='29mm', height='29mm')

To color an SVG, subclass a factory:

.. code:: python

    from qrcode.image.svg import SvgPathImage

    class ColoredSvg(SvgPathImage):
        QR_PATH_STYLE = {**SvgPathImage.QR_PATH_STYLE, 'fill': 'darkblue'}
        background = 'ivory'

    img = qrcode.make('Some data here', image_factory=ColoredSvg)

With the SVG factories, additional keyword arguments to ``QRCode.make_image()``
set attributes on the root element of the SVG. Their values must be strings and
their names may not contain an underscore. Use ``attrib`` for names which are not
valid in Python:

.. code:: python

    import qrcode
    qr = qrcode.QRCode(image_factory=qrcode.image.svg.SvgPathImage)
    qr.add_data('Some data')
    qr.make(fit=True)

    img = qr.make_image(attrib={'class': 'some-css-class'})

You can convert the SVG image into strings using the ``to_string()`` method.
Additional keyword arguments are forwarded to ElementTrees ``tostring()``:

.. code:: python

    img.to_string(encoding='unicode')


Pure Python PNG
---------------

If Pillow is not installed, the default image factory is a pure Python PNG
encoder which needs no other library. It takes ``fill_color`` and
``back_color`` (names other than black, white and transparent need Pillow; hex
strings and RGB(A) tuples always work).

You can use the factory explicitly from your command line::

    qr --factory=png "Some text" > test.png

Or in Python:

.. code:: python

    import qrcode
    from qrcode.image.pure import PurePngImage
    img = qrcode.make('Some data here', image_factory=PurePngImage)


HTML
----

You can render the QR code as an HTML fragment, to embed in a document instead
of referencing an image. The code is drawn as a table of cells, which is the
only markup that email clients render reliably: inline SVG and ``data:`` URIs
are not supported by Outlook or Gmail.

From your command line::

    qr --factory=html "Some text" > test.html

Or in Python:

.. code:: python

    import qrcode
    from qrcode.image.html import HtmlImage

    img = qrcode.make('Some data here', image_factory=HtmlImage)
    img.save('some_file.html')

Use ``to_string()`` to get the markup, for example to pass it to a template:

.. code:: python

    import qrcode
    from qrcode.image.html import HtmlImage

    qr = qrcode.QRCode(box_size=4, image_factory=HtmlImage)
    qr.add_data('Some data')

    img = qr.make_image(fill_color="#375f23", back_color="#ffc3eb")
    html = img.to_string()

The ``box_size`` parameter sets the size of each module in pixels and
``border`` sets the width of the quiet zone, as with the other image factories.

``make_image()`` also accepts an ``alt`` argument, used as the ``aria-label``
of the table (it defaults to ``"QR Code"``), and an ``attrib`` dictionary of
extra attributes for the ``<table>`` element:

.. code:: python

    img = qr.make_image(alt="Scan to pay", attrib={"class": "qr-code"})


Styled Image
------------

Works only with versions_ >=7.2 (SVG styled images require 7.4).

.. _versions: https://github.com/lincolnloop/python-qrcode/blob/master/CHANGES.rst#72-19-july-2021

To apply styles to the QRCode, use the ``StyledPilImage`` or one of the
standard SVG_ image factories. These accept an optional ``module_drawer``
parameter to control the shape of the QR Code.

These QR Codes are not guaranteed to work with all readers, so do some
experimentation and set the error correction to high (especially if embedding
an image).

Other PIL module drawers:

    .. image:: doc/module_drawers.png

For SVGs, use ``SvgSquareDrawer``, ``SvgCircleDrawer``,
``SvgPathSquareDrawer``, or ``SvgPathCircleDrawer``.

These all accept a ``size_ratio`` argument which allows for "gapped" squares or
circles by reducing this less than the default of ``Decimal(1)``.


The ``StyledPilImage`` additionally accepts an optional ``color_mask``
parameter to change the colors of the QR Code (or ``fill_color`` and
``back_color`` for plain colors, but not both), and an optional
``embedded_image_path`` to embed an image in the center of the code.
Rectangular images keep their proportions, with the longest side sized by
``embedded_image_ratio``.

Other color masks:

    .. image:: doc/color_masks.png

Here is a code example to draw a QR code with rounded corners, radial gradient
and an embedded image:

.. code:: python

    import qrcode
    from qrcode.image.styledpil import StyledPilImage
    from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer
    from qrcode.image.styles.colormasks import RadialGradiantColorMask

    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H)
    qr.add_data('Some data')

    img_1 = qr.make_image(image_factory=StyledPilImage, module_drawer=RoundedModuleDrawer())
    img_2 = qr.make_image(image_factory=StyledPilImage, color_mask=RadialGradiantColorMask())
    img_3 = qr.make_image(image_factory=StyledPilImage, embedded_image_path="/path/to/image.png")

Examples
========

Get a QR code as an ASCII string:

.. code:: python

    import qrcode
    qr = qrcode.QRCode()
    qr.add_data("Some text")
    ascii_qr = qr.get_ascii()
    print(ascii_qr)

The `add_data` method will append data to the current QR object. To add new data by replacing previous content in the same object, first use clear method:

.. code:: python

    import qrcode
    qr = qrcode.QRCode()
    qr.add_data('Some data')
    img = qr.make_image()
    qr.clear()
    qr.add_data('New data')
    other_img = qr.make_image()

Pipe ascii output to text file in command line::

    qr --ascii "Some data" > "test.txt"
    cat test.txt

Alternative to piping output to file to avoid PowerShell issues::

    # qr "Some data" > test.png
    qr --output=test.png "Some data"
