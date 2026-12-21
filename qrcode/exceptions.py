class DataOverflowError(ValueError):
    """
    The data is too large for the QR code.

    A ``ValueError``, as that is what 8.x releases raised for oversized data.
    """


class ViewerError(RuntimeError):
    """No graphical display or suitable image viewer was available."""
