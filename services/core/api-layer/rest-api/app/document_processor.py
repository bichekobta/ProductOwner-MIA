"""
Document processing service for REST API.

This module handles document vectorization for project creation:
1. Extract text from documents (PDF, DOCX, TXT, MD)
2. Extract text from images using OCR (PNG, JPG, JPEG, TIFF, BMP, GIF)
3. Chunk text into manageable pieces
4. Generate embeddings using Gemini API
5. Create Qdrant collection for project
6. Upload vectors to Qdrant
"""

from __future__ import annotations

import hashlib
import io
import logging
import os
import uuid
from typing import Any, Dict, List

import httpx
import numpy as np
from PIL import Image
from PyPDF2 import PdfReader

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("PyMuPDF (fitz) not available - PDF image extraction disabled")

try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("pytesseract not available - OCR functionality disabled")

logger = logging.getLogger(__name__)

# Configuration
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = int(os.getenv("EMBEDDING_DIMENSIONS", "768"))
EMBEDDING_TASK_TYPE = "RETRIEVAL_DOCUMENT"
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))


class DocumentProcessor:
    """Service for processing and vectorizing documents."""

    def __init__(self):
        self.client = httpx.AsyncClient(timeout=300.0)

    async def process_document(
        self,
        project_id: str,
        file_content: bytes,
        filename: str,
        content_type: str,
        storage_key: str,
    ) -> Dict[str, Any]:
        """
        Process a document: extract text, chunk, vectorize, and upload to Qdrant.

        Args:
            project_id: Project ID
            file_content: File content in bytes
            filename: Original filename
            content_type: MIME type
            storage_key: MinIO storage key

        Returns:
            Dictionary with processing results
        """
        try:
            logger.info(
                "Processing document | project=%s | file=%s",
                project_id,
                filename,
            )

            # 1. Extract text
            text = await self._extract_text(file_content, filename, content_type)
            if not text or len(text.strip()) < 10:
                logger.warning(
                    "No text extracted | file=%s | length=%d",
                    filename,
                    len(text) if text else 0,
                )
                return {
                    "success": False,
                    "error": "No text could be extracted from document",
                    "filename": filename,
                }

            logger.info(
                "Text extracted | file=%s | length=%d chars",
                filename,
                len(text),
            )

            # 2. Chunk text
            chunks = self._chunk_text(text)
            logger.info("Text chunked | file=%s | chunks=%d", filename, len(chunks))

            if not chunks:
                return {
                    "success": False,
                    "error": "No chunks created from text",
                    "filename": filename,
                }

            # 3. Generate embeddings
            embeddings = await self._generate_embeddings(chunks)
            logger.info(
                "Embeddings generated | file=%s | count=%d",
                filename,
                len(embeddings),
            )

            # 4. Ensure Qdrant collection exists
            collection_name = f"project-{project_id}"
            await self._ensure_collection_exists(collection_name)

            # 5. Upload vectors to Qdrant
            await self._upload_vectors_to_qdrant(
                collection_name=collection_name,
                chunks=chunks,
                embeddings=embeddings,
                metadata={
                    "project_id": project_id,
                    "filename": filename,
                    "storage_key": storage_key,
                    "content_type": content_type,
                    "source": "project_creation",
                },
            )

            logger.info(
                "Document processing completed | project=%s | file=%s | chunks=%d",
                project_id,
                filename,
                len(chunks),
            )

            return {
                "success": True,
                "filename": filename,
                "chunks_count": len(chunks),
                "collection": collection_name,
            }

        except Exception as exc:
            logger.error(
                "Error processing document | project=%s | file=%s | error=%s",
                project_id,
                filename,
                exc,
                exc_info=True,
            )
            return {
                "success": False,
                "error": str(exc),
                "filename": filename,
            }

    async def _extract_text(
        self, file_content: bytes, filename: str, content_type: str
    ) -> str:
        """Extract text from file based on type."""
        try:
            filename_lower = filename.lower()

            # PDF
            if content_type == "application/pdf" or filename_lower.endswith(".pdf"):
                return await self._extract_text_from_pdf(file_content)

            # DOCX
            elif (
                content_type
                == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                or filename_lower.endswith(".docx")
            ):
                return await self._extract_text_from_docx(file_content)

            # Images - OCR extraction
            elif self._is_image_file(content_type, filename_lower):
                return await self._extract_text_from_image(file_content, filename)

            # Plain text
            elif content_type.startswith("text/") or filename_lower.endswith(
                (".txt", ".md")
            ):
                return await self._extract_text_from_plain(file_content)

            else:
                logger.warning(
                    "Unsupported file type | file=%s | content_type=%s",
                    filename,
                    content_type,
                )
                return await self._extract_text_from_plain(file_content)

        except Exception as exc:
            logger.error(
                "Error extracting text | file=%s | error=%s",
                filename,
                exc,
                exc_info=True,
            )
            return ""

    async def _extract_text_from_pdf(self, file_content: bytes) -> str:
        """Extract text from PDF file, including OCR on images."""
        try:
            # Usar PyMuPDF (fitz) para extracción completa de imágenes
            if PYMUPDF_AVAILABLE and TESSERACT_AVAILABLE:
                return await self._extract_text_from_pdf_with_fitz(file_content)

            # Fallback: solo extraer texto sin imágenes
            pdf_file = io.BytesIO(file_content)
            reader = PdfReader(pdf_file)

            text_parts = []
            for page_num, page in enumerate(reader.pages):
                try:
                    text = page.extract_text()
                    if text:
                        text_parts.append(text)
                except Exception as exc:
                    logger.warning(
                        "Error extracting text from PDF page %d | error=%s",
                        page_num,
                        exc,
                    )
                    continue

            return "\n\n".join(text_parts)
        except Exception as exc:
            logger.error("Error reading PDF | error=%s", exc)
            return ""

    async def _extract_text_from_docx(self, file_content: bytes) -> str:
        """Extract text from DOCX file, including tables and embedded images (OCR)."""
        try:
            from docx import Document

            docx_file = io.BytesIO(file_content)
            doc = Document(docx_file)

            text_parts = []

            # Extract paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text)

            # Extract table contents
            for table in doc.tables:
                table_text = self._extract_table_text(table)
                if table_text:
                    text_parts.append(table_text)

            # Extract embedded images via OCR
            images_text = await self._extract_images_from_docx(doc)
            if images_text:
                text_parts.extend(images_text)

            return "\n\n".join(text_parts)
        except Exception as exc:
            logger.error("Error reading DOCX | error=%s", exc)
            return ""

    def _extract_table_text(self, table) -> str:
        """
        Extract text from a Word table.

        Args:
            table: python-docx Table object

        Returns:
            Readable string with table contents
        """
        try:
            rows_text = []
            for row in table.rows:
                cells_text = []
                for cell in row.cells:
                    cell_text = cell.text.strip()
                    if cell_text:
                        cells_text.append(cell_text)

                if cells_text:
                    rows_text.append(" | ".join(cells_text))

            if rows_text:
                return "[TABLA]\n" + "\n".join(rows_text) + "\n[FIN TABLA]"

            return ""
        except Exception as exc:
            logger.warning("Error extracting table text | error=%s", exc)
            return ""

    async def _extract_images_from_docx(self, doc) -> List[str]:
        """
        Extract embedded images from a DOCX and apply OCR.

        Args:
            doc: python-docx Document object

        Returns:
            List of OCR text snippets for each embedded image
        """
        if not TESSERACT_AVAILABLE:
            logger.debug("OCR not available, skipping image extraction from DOCX")
            return []

        try:
            images_text = []
            image_count = 0

            for rel in doc.part.rels.values():
                if "image" in rel.target_ref:
                    try:
                        image_data = rel.target_part.blob
                        image = Image.open(io.BytesIO(image_data))

                        if image.mode not in ("RGB", "L"):
                            image = image.convert("RGB")

                        ocr_text = pytesseract.image_to_string(
                            image,
                            lang="eng+spa",
                            config="--psm 3",
                        ).strip()

                        if ocr_text:
                            image_count += 1
                            formatted_text = (
                                f"[IMAGEN {image_count} - OCR]\n"
                                f"{ocr_text}\n"
                                f"[FIN IMAGEN {image_count}]"
                            )
                            images_text.append(formatted_text)
                            logger.debug(
                                "OCR extracted from embedded image | image_num=%d | chars=%d",
                                image_count,
                                len(ocr_text),
                            )
                    except Exception as img_exc:
                        logger.warning("Error processing embedded image | error=%s", img_exc)
                        continue

            if images_text:
                logger.info("Extracted text from %d embedded images via OCR", len(images_text))

            return images_text
        except Exception as exc:
            logger.warning("Error extracting images from DOCX | error=%s", exc)
            return []

    async def _extract_text_from_plain(self, file_content: bytes) -> str:
        """Extract text from plain text file."""
        try:
            encodings = ["utf-8", "latin-1", "cp1252", "iso-8859-1"]

            for encoding in encodings:
                try:
                    return file_content.decode(encoding)
                except UnicodeDecodeError:
                    continue

            import chardet

            detected = chardet.detect(file_content)
            encoding = detected.get("encoding", "utf-8")

            try:
                return file_content.decode(encoding, errors="ignore")
            except Exception:
                return file_content.decode("utf-8", errors="ignore")

        except Exception as exc:
            logger.error("Error reading plain text | error=%s", exc)
            return ""

    def _is_image_file(self, content_type: str, filename_lower: str) -> bool:
        """Check if file is an image based on content type and extension."""
        image_content_types = [
            "image/png",
            "image/jpeg",
            "image/jpg",
            "image/tiff",
            "image/bmp",
            "image/gif",
            "image/webp",
        ]
        image_extensions = (".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp", ".gif", ".webp")

        return (
            content_type in image_content_types
            or filename_lower.endswith(image_extensions)
        )

    async def _extract_text_from_pdf_with_fitz(self, file_content: bytes) -> str:
        """
        Extract text from PDF using PyMuPDF (fitz), including OCR on images.

        PyMuPDF supports extraction of ALL images, including inline images,
        which PyPDF2 3.0.1 cannot extract.

        Args:
            file_content: PDF content in bytes

        Returns:
            Complete extracted text from PDF
        """
        try:
            # Open PDF with PyMuPDF
            pdf_document = fitz.open(stream=file_content, filetype="pdf")

            text_parts = []
            total_images = 0

            for page_num in range(len(pdf_document)):
                page = pdf_document[page_num]

                try:
                    # 1. Extract normal text from page
                    text = page.get_text()
                    if text and text.strip():
                        text_parts.append(text)

                    # 2. Extract and process images with OCR
                    image_list = page.get_images(full=True)

                    if image_list:
                        logger.debug(
                            "Found %d images on page %d",
                            len(image_list),
                            page_num + 1
                        )

                    for img_index, img_info in enumerate(image_list):
                        try:
                            # Get image reference
                            xref = img_info[0]

                            # Extract the image
                            base_image = pdf_document.extract_image(xref)
                            image_bytes = base_image["image"]

                            # Load image with PIL
                            image = Image.open(io.BytesIO(image_bytes))

                            # Convert to RGB if necessary
                            if image.mode not in ("RGB", "L"):
                                image = image.convert("RGB")

                            # Apply OCR
                            ocr_text = pytesseract.image_to_string(
                                image,
                                lang="eng+spa",
                                config="--psm 3"
                            ).strip()

                            if ocr_text:
                                total_images += 1
                                formatted_text = (
                                    f"\n\n{'='*60}\n"
                                    f"TEXTO EXTRAÍDO DE IMAGEN (OCR) - Página {page_num + 1}, Imagen #{img_index + 1}\n"
                                    f"{'='*60}\n"
                                    f"{ocr_text}\n"
                                    f"{'='*60}\n"
                                    f"FIN DEL TEXTO EXTRAÍDO DE IMAGEN\n"
                                    f"{'='*60}\n\n"
                                )
                                text_parts.append(formatted_text)

                                logger.debug(
                                    "OCR extracted from PDF image | page=%d | image=%d | chars=%d",
                                    page_num + 1,
                                    img_index + 1,
                                    len(ocr_text)
                                )

                        except Exception as img_exc:
                            logger.warning(
                                "Error processing PDF image | page=%d | image=%d | error=%s",
                                page_num + 1,
                                img_index + 1,
                                img_exc
                            )
                            continue

                except Exception as page_exc:
                    logger.warning(
                        "Error processing PDF page %d | error=%s",
                        page_num + 1,
                        page_exc
                    )
                    continue

            # Close the document
            pdf_document.close()

            if total_images > 0:
                logger.info(
                    "Successfully extracted text from %d images using PyMuPDF + OCR",
                    total_images
                )

            return "\n\n".join(text_parts)

        except Exception as exc:
            logger.error("Error reading PDF with PyMuPDF | error=%s", exc, exc_info=True)
            return ""

    async def _extract_text_from_image(self, file_content: bytes, filename: str) -> str:
        """Extract text from image file using OCR (Tesseract)."""
        if not TESSERACT_AVAILABLE:
            logger.error(
                "OCR extraction requested but pytesseract not available | file=%s",
                filename,
            )
            return ""

        try:
            # Load image from bytes
            image = Image.open(io.BytesIO(file_content))

            # Convert to RGB if necessary (for PNG with alpha, etc.)
            if image.mode not in ("RGB", "L"):
                image = image.convert("RGB")

            # Perform OCR with language support (English and Spanish)
            # You can add more languages by installing them in tesseract
            text = pytesseract.image_to_string(
                image,
                lang="eng+spa",  # English + Spanish
                config="--psm 3"  # Page segmentation mode: fully automatic
            )

            logger.info(
                "OCR extraction completed | file=%s | length=%d chars",
                filename,
                len(text),
            )

            return text.strip()

        except Exception as exc:
            logger.error(
                "Error extracting text from image via OCR | file=%s | error=%s",
                filename,
                exc,
                exc_info=True,
            )
            return ""

    def _chunk_text(self, text: str) -> List[str]:
        """Chunk text into manageable pieces with overlap."""
        if len(text) <= CHUNK_SIZE:
            return [text]

        chunks = []
        start = 0

        while start < len(text):
            end = start + CHUNK_SIZE

            if end < len(text):
                last_space = text.rfind(" ", start, end)
                if last_space > start:
                    end = last_space

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)

            start = end - CHUNK_OVERLAP if end < len(text) else end

        return chunks

    async def _generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using Gemini API."""
        try:
            if not GEMINI_API_KEY:
                raise ValueError("GEMINI_API_KEY is not configured")

            url = f"https://generativelanguage.googleapis.com/v1beta/models/{EMBEDDING_MODEL}:batchEmbedContents"

            requests = [
                {
                    "model": f"models/{EMBEDDING_MODEL}",
                    "content": {"parts": [{"text": text}]},
                    "taskType": EMBEDDING_TASK_TYPE,
                    "outputDimensionality": EMBEDDING_DIMENSIONS,
                }
                for text in texts
            ]

            response = await self.client.post(
                url,
                json={"requests": requests},
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": GEMINI_API_KEY,
                },
            )
            response.raise_for_status()

            result = response.json()

            embeddings = []
            for embedding_result in result.get("embeddings", []):
                values = embedding_result.get("values", [])

                # Normalize embedding if dimensions != 3072
                if EMBEDDING_DIMENSIONS != 3072:
                    values_np = np.array(values)
                    norm = np.linalg.norm(values_np)
                    if norm > 0:
                        values = (values_np / norm).tolist()

                embeddings.append(values)

            logger.info(
                "Generated %d embeddings using Gemini | dimensions=%d",
                len(embeddings),
                EMBEDDING_DIMENSIONS,
            )

            return embeddings

        except httpx.HTTPStatusError as exc:
            logger.error(
                "Gemini API error | status=%d | response=%s",
                exc.response.status_code,
                exc.response.text,
            )
            raise
        except Exception as exc:
            logger.error(
                "Error generating embeddings | error=%s",
                exc,
                exc_info=True,
            )
            raise

    async def _ensure_collection_exists(self, collection_name: str) -> None:
        """Ensure Qdrant collection exists, create if not."""
        try:
            response = await self.client.get(
                f"{QDRANT_URL}/collections/{collection_name}"
            )

            if response.status_code == 200:
                logger.info("Collection exists | collection=%s", collection_name)
                return

            if response.status_code == 404:
                logger.info("Creating collection | collection=%s", collection_name)

                create_response = await self.client.put(
                    f"{QDRANT_URL}/collections/{collection_name}",
                    json={
                        "vectors": {
                            "default": {
                                "size": EMBEDDING_DIMENSIONS,
                                "distance": "Cosine",
                            }
                        }
                    },
                )
                create_response.raise_for_status()

                logger.info("Collection created | collection=%s", collection_name)
            else:
                response.raise_for_status()

        except Exception as exc:
            logger.error(
                "Error ensuring collection | collection=%s | error=%s",
                collection_name,
                exc,
                exc_info=True,
            )
            raise

    async def _upload_vectors_to_qdrant(
        self,
        collection_name: str,
        chunks: List[str],
        embeddings: List[List[float]],
        metadata: Dict[str, Any],
    ) -> None:
        """Upload vectors to Qdrant."""
        try:
            if len(chunks) != len(embeddings):
                raise ValueError(
                    f"Chunks and embeddings mismatch: {len(chunks)} != {len(embeddings)}"
                )

            points = []
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                point_id = self._generate_point_id(metadata["storage_key"], chunk, i)

                point_payload = {
                    **metadata,
                    "chunk_index": i,
                    "chunk_text": chunk,
                    "total_chunks": len(chunks),
                }

                points.append(
                    {
                        "id": point_id,
                        "vector": {"default": embedding},
                        "payload": point_payload,
                    }
                )

            # Upload in batches of 100
            batch_size = 100
            for i in range(0, len(points), batch_size):
                batch = points[i : i + batch_size]

                response = await self.client.put(
                    f"{QDRANT_URL}/collections/{collection_name}/points",
                    json={"points": batch},
                    params={"wait": "true"},
                )
                response.raise_for_status()

                logger.info(
                    "Uploaded batch to Qdrant | collection=%s | batch=%d/%d | points=%d",
                    collection_name,
                    (i // batch_size) + 1,
                    (len(points) + batch_size - 1) // batch_size,
                    len(batch),
                )

        except Exception as exc:
            logger.error(
                "Error uploading vectors | collection=%s | error=%s",
                collection_name,
                exc,
                exc_info=True,
            )
            raise

    def _generate_point_id(self, storage_key: str, chunk: str, index: int) -> str:
        """Generate unique ID for a Qdrant point."""
        content = f"{storage_key}:{index}:{chunk[:100]}"
        hash_bytes = hashlib.sha256(content.encode()).digest()
        return str(uuid.UUID(bytes=hash_bytes[:16]))

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
