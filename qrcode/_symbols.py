"""
What ``MicroQRCode`` and ``RMQRCode`` share: the symbols which have a handful
of versions of their own, each taking its own bits for the mode and the length
of a chunk of data, and a single finder pattern.
"""

from __future__ import annotations

from typing import Any

from qrcode import exceptions, util
from qrcode.main import GenericImage, QRCode


class VersionChunksQRCode(QRCode[GenericImage]):
    """
    A code whose data is split into chunks for each version it is tried in,
    as the best split depends on the bits which that version takes for the
    mode and length of a chunk.

    A subclass says how the versions count and write the data (see
    ``_count_sizes()``, ``_write_chunks()`` and ``_create_data()``), the most
    characters it will split, and calls ``_best_of()`` to fit the data.
    """

    # The version to split the data for until the version is known.
    _any_version: Any
    # What the code is called at the start of a sentence, as "A Micro QR Code".
    _title: str
    # The most characters any version holds. Longer data isn't split, as
    # however it is split it won't fit.
    _most_chars: int

    def _count_sizes(self, version) -> tuple[dict[int, int], int]:
        """
        The bits of the character count of each mode which this version has,
        and the bits of its mode indicator.
        """
        raise NotImplementedError  # pragma: no cover

    def _write_chunks(self, buffer: util.BitBuffer, chunks, version) -> None:
        """
        Write the chunks as this version has them, or raise a data overflow
        if it can't hold them.
        """
        raise NotImplementedError  # pragma: no cover

    def _create_data(self, version) -> list[int]:
        """
        The codewords of ``data_list`` for this version.
        """
        raise NotImplementedError  # pragma: no cover

    def clear(self) -> None:
        super().clear()
        # QRData to keep as they are, and bytes to split (as _AddedData has).
        self._items: list[util.QRData | bytes] = []
        # A copy of data_list as it was last set here.
        self._chunks: list[util.QRData] = []
        # The items as split for versions with the same sizes, by those.
        self._splits: dict[tuple[int, ...], list[util.QRData]] = {}

    def _sync_items(self) -> None:
        """
        Start again from ``data_list`` if something else has changed it.
        """
        if self.data_list != self._chunks:
            self._items = list(self.data_list)
            self._splits = {}

    def _chunks_for(self, version) -> list[util.QRData]:
        """
        The data as chunks for this version, split into the modes it has to
        take the fewest bits.
        """
        mode_sizes, indicator_bits = self._count_sizes(version)
        # Versions which have the same sizes get the same split.
        key = (indicator_bits, *mode_sizes.values())
        chunks = self._splits.get(key)
        if chunks is None:
            header = {
                mode: (indicator_bits + size) * 6
                for mode, size in mode_sizes.items()
                if mode in util._SIXTH_BITS
            }
            chunks = self._splits[key] = self._split_items(
                header,
                self._most_chars,
                lambda item: util.optimal_mode(item) in mode_sizes,
            )
        return list(chunks)

    def _split_items(self, header, most_chars, can_hold=None) -> list[util.QRData]:
        """
        Split the bytes of the data into chunks which take the fewest bits,
        given the bits which the mode and length of a chunk take in each mode
        (the ``header``, in sixths of a bit, as ``util._optimal_chunks()``
        has it). Data of more than ``most_chars`` characters, or that which
        ``can_hold`` (if it is given) says the version can't, isn't split,
        as writing it will say it doesn't fit.
        """
        chunks = []
        for item in self._items:
            if isinstance(item, util.QRData):
                chunks.append(item)
            elif not item:
                continue
            elif item.isdigit():
                # Nothing beats one numeric chunk, so there is no need to look.
                chunks.append(
                    util.QRData(item, mode=util.MODE_NUMBER, check_data=False)
                )
            elif len(item) > most_chars or (
                can_hold is not None and not can_hold(item)
            ):
                chunks.append(util.QRData(item, check_data=False))
            else:
                chunks.extend(util._optimal_chunks(item, header))
        return chunks

    def _keep_chunks(self, chunks: list[util.QRData]) -> None:
        self._chunks = list(chunks)
        self.data_list = chunks

    def add_data(self, data: Any, optimize: bool | int = True) -> None:
        """
        Add data to this code.

        :param optimize: Split the data into the chunks of numeric,
            alphanumeric and byte data which make the smallest symbol. Set to
            ``0`` or ``False`` to encode it as a single chunk.
        """
        self._sync_items()
        if isinstance(data, util.QRData):
            self._items.append(data)
        elif optimize:
            self._items.append(util.to_bytestring(data))
        else:
            self._items.append(util.QRData(data))
        self._splits = {}
        self._keep_chunks(
            self._chunks_for(self._requested_version or self._any_version)
        )
        self.data_cache = None

    def _best_of(self, candidates, kind: str):
        """
        Keep the chunks for the first of the candidates which the data fits in
        and use it as the version, which is returned.

        :param candidates: The versions to try, in the order of preference, as
            (version, the name of the symbol, the bits of data it holds). The
            last of them is the one with the most room, as that is the one
            whose reason for not fitting is the error's.
        :param kind: What the error calls this code: "a Micro QR code".
        """
        self._sync_items()
        # The bits of the data (or why it can't be written) are the same for
        # versions with the same sizes, so are found once for them all.
        sizes: dict[tuple[int, ...], tuple[list[util.QRData], int | None, str]] = {}
        reason = ""
        last = len(candidates) - 1
        for i, (version, name, bit_limit) in enumerate(candidates):
            mode_sizes, indicator_bits = self._count_sizes(version)
            key = (indicator_bits, *mode_sizes.values())
            if key not in sizes:
                if (
                    i < last
                    and util.fewest_bits(self._items, mode_sizes, indicator_bits)
                    > bit_limit
                ):
                    # Too much data for this version however it is split, so
                    # it isn't split or written, which takes time for a lot.
                    continue
                chunks = self._chunks_for(version)
                buffer = util.BitBuffer()
                try:
                    self._write_chunks(buffer, chunks, version)
                except exceptions.DataOverflowError as e:
                    sizes[key] = chunks, None, str(e)
                else:
                    sizes[key] = chunks, len(buffer), ""
            chunks, bits, error = sizes[key]
            if bits is None:
                reason = error
            elif bits <= bit_limit:
                self._keep_chunks(chunks)
                self._set_version(version)
                return version
            else:
                reason = (
                    f"Data size ({bits} bits) > size available in version "
                    f"{name} ({bit_limit} bits)"
                )
        raise exceptions.DataOverflowError(
            f"Data too large for {kind} at this error correction level. {reason}"
        )

    def _compile_data(self, version) -> None:
        """
        Make the codewords for this version if they aren't made yet.
        """
        if self.data_cache is None:
            # Split for this version, as it may not be the one last split for.
            self._sync_items()
            self._keep_chunks(self._chunks_for(version))
            self.data_cache = self._create_data(version)

    def _image_kwargs(self) -> dict[str, Any]:
        # Its one finder pattern, where the image factories expect three.
        return {"qrcode_eyes": ((0, 0),)}

    def _check_image_options(self, options: dict[str, Any]) -> None:
        """
        Raise a ``ValueError`` for an option which styles the frame of the
        finder pattern: a scanner finds the symbol by the outline of its one
        finder pattern.
        """
        for option in ("eye", "eye_drawer"):
            if options.get(option) not in (None, "square"):
                raise ValueError(
                    f"{self._title} can't have a styled eye frame ({option}), "
                    "as scanners find it by the outline of its one finder "
                    "pattern. Use eye_center and body to style it."
                )
