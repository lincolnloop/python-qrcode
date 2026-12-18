import warnings

from PIL import Image, ImageDraw

import qrcode.image.base
from qrcode.image.base import _external_stacklevel


class PilImage(qrcode.image.base.BaseImage):
    """
    PIL image builder, default format is PNG.
    """

    kind = "PNG"
    accepted_options = frozenset({"fill_color", "back_color"})

    def new_image(self, **kwargs):
        back_color = kwargs.get("back_color", "white")
        fill_color = kwargs.get("fill_color", "black")

        try:
            fill_color = fill_color.lower()
        except AttributeError:
            pass

        try:
            back_color = back_color.lower()
        except AttributeError:
            pass

        # L mode (1 mode) color = (r*299 + g*587 + b*114)//1000
        if fill_color == "black" and back_color == "white":
            mode = "1"
            fill_color = 0
            back_color = 255
        elif back_color == "transparent":
            mode = "RGBA"
            back_color = None
        else:
            mode = "RGB"

        img = Image.new(mode, (self.pixel_size, self.pixel_size), back_color)
        self.fill_color = fill_color
        self._idr = ImageDraw.Draw(img)
        return img

    def drawrect(self, row, col):
        box = self.pixel_box(row, col)
        self._idr.rectangle(box, fill=self.fill_color)

    def save(self, stream, format=None, **kwargs):
        kind = kwargs.pop("kind", self.kind)
        if format is None:
            format = kind
        self._img.save(stream, format=format, **kwargs)

    def __getattr__(self, name):
        # Look _img up directly: when it isn't set yet (as on a copy, before
        # its state is restored), getattr(self, "_img") would come back here.
        try:
            img = self.__dict__["_img"]
        except KeyError:
            raise AttributeError(name) from None
        if name == "height":
            warnings.warn(
                f"{type(self).__name__}.height returns pixels from Pillow while "
                f"{type(self).__name__}.width returns QR modules. Use "
                "img.pixel_size, img.size, or img.get_image().height instead.",
                UserWarning,
                stacklevel=_external_stacklevel(),
            )
        return getattr(img, name)
