"""Shared version fitting and rendering rules for Micro QR and rMQR."""

from __future__ import annotations

from typing import Any

from qrcode import exceptions, util
from qrcode.main import GenericImage, QRCode


class VersionChunksQRCode(QRCode[GenericImage]):
    """Fit data to formats with version-specific modes and count widths."""

    _title: str
    _most_chars: int

    def _write_chunks(self, buffer: util.BitBuffer, chunks, version) -> None:
        """Write the chunks with this version's mode and count widths."""
        raise NotImplementedError  # pragma: no cover

    def _create_data(self, version) -> list[int]:
        """Encode data_list for this version."""
        raise NotImplementedError  # pragma: no cover

    def _split_items(self, version, previous=None) -> list[util.QRData]:
        """Optimize supported inputs and leave oversized chunks for validation."""
        mode_sizes, indicator_bits = self._count_sizes(version)
        header = {
            mode: (indicator_bits + size) * 6
            for mode, size in mode_sizes.items()
            if mode in util._SIXTH_BITS
        }
        if previous is None:
            chunks, items = [], self._items
        else:
            chunks, items = previous, self._items[-1:]
        for item in items:
            if isinstance(item, util.QRData):
                chunks.append(item)
            elif not item:
                continue
            elif item.isdigit():
                # Nothing beats one numeric chunk, so there is no need to look.
                chunks.append(
                    util.QRData(item, mode=util.MODE_NUMBER, check_data=False)
                )
            elif (
                len(item) > self._most_chars
                or util.optimal_mode(item) not in mode_sizes
            ):
                chunks.append(util.QRData(item, check_data=False))
            else:
                chunks.extend(util._optimal_chunks(item, header))
        return chunks

    def _best_of(self, candidates, kind: str):
        """Choose the first fit from (version, name, capacity in bits).

        The last candidate has the most capacity and supplies the overflow
        message if none fit.
        """
        self._sync_items()
        # The bits of the data (or why it can't be written) are the same for
        # versions with the same sizes, so are found once for them all.
        sizes: dict[tuple[int, ...], tuple[list[util.QRData], int | None, str]] = {}
        reason = ""
        last = len(candidates) - 1
        for i, (version, name, bit_limit) in enumerate(candidates):
            mode_sizes, indicator_bits = self._count_sizes(version)
            key = self._split_key(mode_sizes, indicator_bits)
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
                try:
                    bits = util._data_bits(
                        chunks, mode_sizes, indicator_bits, self._write_chunks, version
                    )
                except exceptions.DataOverflowError as e:
                    sizes[key] = chunks, None, str(e)
                else:
                    sizes[key] = chunks, bits, ""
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
        # A Micro QR Code with no level asked for has tried them all.
        level = (
            "" if self.error_correction is None else " at this error correction level"
        )
        raise exceptions.DataOverflowError(
            f"Data too large for {kind}{level}. {reason}"
        )

    def _compile_data(self, version) -> None:
        """Compile the codewords once per symbol."""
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
