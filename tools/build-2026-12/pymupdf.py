"""Minimal stand-in for the parts of PyMuPDF the November 2026 build tools use (open, page_count, pages, get_text,
metadata['producer']), on pypdfium2: PyMuPDF's DLL is blocked by app control on this laptop."""
import pypdfium2 as _pdfium


class _Page:
    def __init__(self, doc, i):
        self._d, self._i = doc, i

    def get_text(self):
        p = self._d[self._i]
        try:
            return p.get_textpage().get_text_range().replace("\r\n", "\n").replace("\r", "\n")
        finally:
            p.close()


class Document:
    def __init__(self, path):
        self._d = _pdfium.PdfDocument(path)
        self.page_count = len(self._d)
        try:
            md = self._d.get_metadata_dict()
        except Exception:
            md = {}
        self.metadata = {k.lower(): v for k, v in md.items()}

    def __iter__(self):
        return (_Page(self._d, i) for i in range(self.page_count))

    def __len__(self):
        return self.page_count

    def __getitem__(self, i):
        return _Page(self._d, i)


def open(path):
    return Document(path)
