import os
import img2pdf
from PIL import Image
from pdf2docx import Converter
from docx2pdf import convert as docx_convert

class DocumentConverter:
    """Handles the actual file format conversions."""

    def convert(self, input_path, output_format):
        """
        Detects input type and converts to output format.
        Supported: pdf->docx, docx->pdf, jpg->pdf
        """
        filename, ext = os.path.splitext(input_path)
        ext = ext.lower()
        output_path = f"{filename}.{output_format}"

        print(f"Converting {input_path} to {output_path}...")

        try:
            if ext == '.pdf' and output_format == 'docx':
                self._pdf_to_docx(input_path, output_path)
            elif ext == '.docx' and output_format == 'pdf':
                self._docx_to_pdf(input_path, output_path)
            elif ext in ['.jpg', '.jpeg'] and output_format == 'pdf':
                self._jpg_to_pdf(input_path, output_path)
            else:
                raise ValueError(f"Unsupported conversion: {ext} to {output_format}")
            
            print("Conversion successful.")
            return output_path
        except Exception as e:
            print(f"Conversion failed: {e}")
            return None

    def _pdf_to_docx(self, input_path, output_path):
        cv = Converter(input_path)
        cv.convert(output_path, start=0, end=None)
        cv.close()

    def _docx_to_pdf(self, input_path, output_path):
        # Note: Requires MS Word installed on Windows/macOS
        docx_convert(input_path, output_path)

    def _jpg_to_pdf(self, input_path, output_path):
        # Open image to verify it exists and is valid
        image = Image.open(input_path)
        pdf_bytes = img2pdf.convert(image.filename)
        with open(output_path, "wb") as file:
            file.write(pdf_bytes)
        image.close()