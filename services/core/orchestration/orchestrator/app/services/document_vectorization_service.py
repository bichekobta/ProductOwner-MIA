"""
Servicio de vectorización de documentos.

Este servicio procesa documentos subidos a MinIO:
1. Descarga el archivo de MinIO
2. Extrae el texto del documento (PDF, DOC, DOCX, TXT, etc.)
3. Extrae el texto de imágenes usando OCR (PNG, JPG, JPEG, TIFF, BMP, GIF)
4. Chunkea el texto en fragmentos manejables
5. Genera embeddings usando el servicio de embeddings
6. Crea/verifica colección en Qdrant por project_id
7. Sube vectores a Qdrant con metadata apropiada
"""

from __future__ import annotations

import hashlib
import io
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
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

# URLs de servicios
STORAGE_SERVICE_URL = os.getenv("STORAGE_SERVICE_URL", "http://storage-service:8206")
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# Configuración de embeddings con Gemini
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = int(
    os.getenv("EMBEDDING_DIMENSIONS", "768")
)  # Recomendado por Gemini
EMBEDDING_TASK_TYPE = "RETRIEVAL_DOCUMENT"  # Para documentos a indexar

# Configuración de chunking
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))


class DocumentVectorizationService:
    """Servicio para procesar y vectorizar documentos."""

    def __init__(self):
        self.client = httpx.AsyncClient(timeout=300.0)

    async def process_document_async(
        self,
        project_id: str,
        conversation_id: str,
        storage_key: str,
        filename: str,
        content_type: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Procesa un documento de forma asíncrona (fire-and-forget).

        Este método se ejecuta en background y no bloquea el endpoint.

        Args:
            project_id: ID del proyecto
            conversation_id: ID de la conversación
            storage_key: Clave del archivo en MinIO
            filename: Nombre del archivo
            content_type: Tipo MIME del archivo
            metadata: Metadata adicional opcional
        """
        try:
            logger.info(
                "🚀 Starting async document vectorization | project=%s | file=%s | key=%s",
                project_id,
                filename,
                storage_key,
            )

            # Validar project_id antes de continuar
            if not project_id or not project_id.strip():
                raise ValueError(
                    f"Invalid project_id: '{project_id}'. "
                    "project_id is required and cannot be empty."
                )

            # 1. Descargar archivo de MinIO
            file_content = await self._download_file_from_minio(storage_key)
            if not file_content:
                logger.error("Failed to download file from MinIO | key=%s", storage_key)
                return

            # 2. Extraer texto del documento
            text = await self._extract_text(file_content, filename, content_type)
            if not text or len(text.strip()) < 10:
                logger.warning(
                    "No text extracted from document | file=%s | text_length=%d",
                    filename,
                    len(text) if text else 0,
                )
                return

            logger.info(
                "✅ Text extracted | file=%s | length=%d chars",
                filename,
                len(text),
            )

            # 3. Chunkear el texto
            chunks = self._chunk_text(text)
            logger.info("📄 Text chunked | file=%s | chunks=%d", filename, len(chunks))

            if not chunks:
                logger.warning("No chunks created from text | file=%s", filename)
                return

            # 4. Generar embeddings para cada chunk
            embeddings = await self._generate_embeddings(chunks)
            logger.info(
                "🧠 Embeddings generated | file=%s | count=%d",
                filename,
                len(embeddings),
            )

            # 5. Verificar/crear colección en Qdrant (SIN FALLBACK)
            # El nombre de la colección DEBE ser específico del proyecto
            collection_name = f"project-{project_id}"

            # Validar que el nombre de la colección es válido antes de intentar crearla
            if not collection_name.startswith("project-"):
                raise ValueError(
                    f"Invalid collection name format: '{collection_name}'. "
                    "Collection name must start with 'project-' prefix."
                )

            # Crear/verificar colección - si falla, se lanza excepción (no hay fallback)
            await self._ensure_collection_exists(collection_name)

            # 6. Determinar campos adicionales según especificación
            source = (metadata or {}).get("source", "conversation_attachment")
            uploaded_by = (metadata or {}).get("uploaded_by", "user")
            is_project_description = filename == "project_description.txt"

            # Inferir doc_type del filename si es documento base
            doc_type = None
            if source == "project_creation" and not is_project_description:
                filename_lower = filename.lower()
                if (
                    "cronograma" in filename_lower
                    or "calendario" in filename_lower
                    or "schedule" in filename_lower
                ):
                    doc_type = "cronograma"
                elif "contrato" in filename_lower or "contract" in filename_lower:
                    doc_type = "contrato"
                elif "propuesta" in filename_lower or "proposal" in filename_lower:
                    doc_type = "propuesta"
                elif (
                    "manual" in filename_lower
                    or "guide" in filename_lower
                    or "guia" in filename_lower
                ):
                    doc_type = "manual"

            # 7. Subir vectores a Qdrant con metadata enriquecida
            await self._upload_vectors_to_qdrant(
                collection_name=collection_name,
                chunks=chunks,
                embeddings=embeddings,
                metadata={
                    # Campos base existentes
                    "project_id": project_id,
                    "conversation_id": conversation_id,
                    "session_id": (metadata or {}).get("session_id"),
                    "filename": filename,
                    "storage_key": storage_key,
                    "content_type": content_type,
                    "processed_at": datetime.utcnow().isoformat(),
                    # Campos adicionales para routing robusto
                    "source": source,
                    "uploaded_by": uploaded_by,
                    "is_project_description": is_project_description,
                    "doc_type": doc_type,
                    **(metadata or {}),
                },
            )

            logger.info(
                "✅ Document vectorization completed | project=%s | file=%s | chunks=%d",
                project_id,
                filename,
                len(chunks),
            )

        except Exception as exc:
            logger.error(
                "❌ Error in async document vectorization | project=%s | file=%s | error=%s",
                project_id,
                filename,
                exc,
                exc_info=True,
            )

    async def process_message_async(
        self,
        project_id: str,
        conversation_id: str,
        message_content: str,
        role: str,
        session_id: str,
        agent: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Procesa un mensaje de forma asíncrona (fire-and-forget) y lo vectoriza en Qdrant.

        Este método se ejecuta en background y no bloquea el endpoint.

        Args:
            project_id: ID del proyecto
            conversation_id: ID de la conversación
            message_content: Contenido del mensaje (texto)
            role: Rol del mensaje (user, project_manager_agent, software_architect_agent, etc.)
            session_id: ID de la sesión
            agent: Agente asociado (opcional)
            metadata: Metadata adicional opcional
        """
        try:
            logger.info(
                "🚀 Starting async message vectorization | project=%s | conversation=%s | role=%s | length=%d",
                project_id,
                conversation_id,
                role,
                len(message_content),
            )

            # Validar project_id antes de continuar
            if not project_id or not project_id.strip():
                raise ValueError(
                    f"Invalid project_id: '{project_id}'. "
                    "project_id is required and cannot be empty."
                )

            # Validar que el mensaje tenga contenido suficiente
            if not message_content or len(message_content.strip()) < 10:
                logger.warning(
                    "Message too short to vectorize | conversation=%s | length=%d",
                    conversation_id,
                    len(message_content) if message_content else 0,
                )
                return

            # 1. Chunkear el texto del mensaje
            chunks = self._chunk_text(message_content)
            logger.info(
                "📄 Message chunked | conversation=%s | chunks=%d",
                conversation_id,
                len(chunks),
            )

            if not chunks:
                logger.warning(
                    "No chunks created from message | conversation=%s", conversation_id
                )
                return

            # 2. Generar embeddings para cada chunk
            embeddings = await self._generate_embeddings(chunks)
            logger.info(
                "🧠 Embeddings generated | conversation=%s | count=%d",
                conversation_id,
                len(embeddings),
            )

            # 3. Verificar/crear colección en Qdrant (SIN FALLBACK)
            # El nombre de la colección DEBE ser específico del proyecto
            collection_name = f"project-{project_id}"

            # Validar que el nombre de la colección es válido antes de intentar crearla
            if not collection_name.startswith("project-"):
                raise ValueError(
                    f"Invalid collection name format: '{collection_name}'. "
                    "Collection name must start with 'project-' prefix."
                )

            # Crear/verificar colección - si falla, se lanza excepción (no hay fallback)
            await self._ensure_collection_exists(collection_name)

            # 4. Determinar source según role para mensajes
            # "user_message" para mensajes del usuario, "agent_response" para agentes
            message_source = "user_message" if role == "user" else "agent_response"

            # 5. Subir vectores a Qdrant con metadata del mensaje enriquecida
            await self._upload_message_vectors_to_qdrant(
                collection_name=collection_name,
                chunks=chunks,
                embeddings=embeddings,
                metadata={
                    # Campos base existentes
                    "project_id": project_id,
                    "conversation_id": conversation_id,
                    "session_id": session_id,
                    "content_type": "text/plain",
                    "processed_at": datetime.utcnow().isoformat(),
                    # Campos adicionales para routing robusto
                    "source": message_source,
                    "message_role": role,
                    "agent": agent,
                    "uploaded_by": "user" if role == "user" else "system",
                    # Campos opcionales para mensajes
                    "is_project_description": False,
                    "doc_type": None,
                    **(metadata or {}),
                },
            )

            logger.info(
                "✅ Message vectorization completed | project=%s | conversation=%s | chunks=%d",
                project_id,
                conversation_id,
                len(chunks),
            )

        except Exception as exc:
            logger.error(
                "❌ Error in async message vectorization | project=%s | conversation=%s | error=%s",
                project_id,
                conversation_id,
                exc,
                exc_info=True,
            )

    async def _download_file_from_minio(self, storage_key: str) -> Optional[bytes]:
        """
        Descarga un archivo de MinIO usando el storage-service.

        Args:
            storage_key: Clave del archivo en MinIO

        Returns:
            Contenido del archivo en bytes o None si falla
        """
        try:
            response = await self.client.get(
                f"{STORAGE_SERVICE_URL}/v1/files/{storage_key}"
            )
            response.raise_for_status()
            return response.content
        except httpx.HTTPStatusError as exc:
            logger.error(
                "HTTP error downloading file from MinIO | key=%s | status=%d",
                storage_key,
                exc.response.status_code,
            )
            return None
        except Exception as exc:
            logger.error(
                "Error downloading file from MinIO | key=%s | error=%s",
                storage_key,
                exc,
            )
            return None

    async def _extract_text(
        self, file_content: bytes, filename: str, content_type: str
    ) -> str:
        """
        Extrae texto de un archivo basándose en su tipo.

        Args:
            file_content: Contenido del archivo en bytes
            filename: Nombre del archivo (para inferir tipo)
            content_type: Tipo MIME del archivo

        Returns:
            Texto extraído del archivo
        """
        try:
            # Determinar tipo de archivo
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

            # DOC (formato antiguo de Word - más difícil de procesar)
            elif content_type == "application/msword" or filename_lower.endswith(
                ".doc"
            ):
                logger.warning(
                    "DOC format not fully supported, attempting text extraction | file=%s",
                    filename,
                )
                # Intentar leer como texto plano
                return await self._extract_text_from_plain(file_content)

            # Images - OCR extraction
            elif self._is_image_file(content_type, filename_lower):
                return await self._extract_text_from_image(file_content, filename)

            # Texto plano
            elif content_type.startswith("text/") or filename_lower.endswith(
                (".txt", ".md", ".csv", ".json", ".xml")
            ):
                return await self._extract_text_from_plain(file_content)

            else:
                logger.warning(
                    "Unsupported file type | file=%s | content_type=%s",
                    filename,
                    content_type,
                )
                # Intentar como texto plano de última instancia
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
        """Extrae texto de un archivo PDF, incluyendo imágenes (OCR)."""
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
                    # Extraer texto normal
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
        """Extrae texto de un archivo DOCX, incluyendo tablas e imágenes (OCR)."""
        try:
            from docx import Document

            docx_file = io.BytesIO(file_content)
            doc = Document(docx_file)

            text_parts = []

            # Extraer párrafos
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text)

            # Extraer contenido de tablas
            for table in doc.tables:
                table_text = self._extract_table_text(table)
                if table_text:
                    text_parts.append(table_text)

            # Extraer texto de imágenes embebidas usando OCR
            images_text = await self._extract_images_from_docx(doc)
            if images_text:
                text_parts.extend(images_text)

            return "\n\n".join(text_parts)
        except Exception as exc:
            logger.error("Error reading DOCX | error=%s", exc)
            return ""

    def _extract_table_text(self, table) -> str:
        """
        Extrae el texto de una tabla de Word.

        Args:
            table: Objeto Table de python-docx

        Returns:
            String con el contenido de la tabla en formato legible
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
                    # Unir celdas con " | " para claridad
                    rows_text.append(" | ".join(cells_text))

            if rows_text:
                # Marcar como tabla para el LLM
                return "[TABLA]\n" + "\n".join(rows_text) + "\n[FIN TABLA]"

            return ""
        except Exception as exc:
            logger.warning("Error extracting table text | error=%s", exc)
            return ""

    async def _extract_images_from_docx(self, doc) -> List[str]:
        """
        Extrae imágenes embebidas de un documento Word y aplica OCR.

        Args:
            doc: Objeto Document de python-docx

        Returns:
            Lista de textos extraídos de las imágenes mediante OCR
        """
        if not TESSERACT_AVAILABLE:
            logger.debug("OCR not available, skipping image extraction from DOCX")
            return []

        try:
            images_text = []
            image_count = 0

            # Iterar sobre todas las relaciones del documento
            for rel in doc.part.rels.values():
                # Buscar relaciones de tipo imagen
                if "image" in rel.target_ref:
                    try:
                        # Obtener el contenido binario de la imagen
                        image_data = rel.target_part.blob

                        # Cargar imagen con PIL
                        image = Image.open(io.BytesIO(image_data))

                        # Convertir a RGB si es necesario
                        if image.mode not in ("RGB", "L"):
                            image = image.convert("RGB")

                        # Aplicar OCR
                        ocr_text = pytesseract.image_to_string(
                            image,
                            lang="eng+spa",  # English + Spanish
                            config="--psm 3"  # Page segmentation mode: fully automatic
                        ).strip()

                        if ocr_text:
                            image_count += 1
                            # Marcar como texto extraído de imagen
                            formatted_text = f"[IMAGEN {image_count} - OCR]\n{ocr_text}\n[FIN IMAGEN {image_count}]"
                            images_text.append(formatted_text)

                            logger.debug(
                                "OCR extracted from embedded image | image_num=%d | chars=%d",
                                image_count,
                                len(ocr_text)
                            )

                    except Exception as img_exc:
                        logger.warning(
                            "Error processing embedded image | error=%s",
                            img_exc
                        )
                        continue

            if images_text:
                logger.info(
                    "Extracted text from %d embedded images via OCR",
                    len(images_text)
                )

            return images_text

        except Exception as exc:
            logger.warning(
                "Error extracting images from DOCX | error=%s",
                exc
            )
            return []

    async def _extract_text_from_pdf_with_fitz(self, file_content: bytes) -> str:
        """
        Extrae texto de un archivo PDF usando PyMuPDF (fitz), incluyendo OCR en imágenes.

        PyMuPDF soporta la extracción de TODAS las imágenes, incluyendo inline images,
        que PyPDF2 3.0.1 no puede extraer.

        Args:
            file_content: Contenido del PDF en bytes

        Returns:
            Texto completo extraído del PDF
        """
        try:
            # Abrir PDF con PyMuPDF
            pdf_document = fitz.open(stream=file_content, filetype="pdf")

            text_parts = []
            total_images = 0

            for page_num in range(len(pdf_document)):
                page = pdf_document[page_num]

                try:
                    # 1. Extraer texto normal de la página
                    text = page.get_text()
                    if text and text.strip():
                        text_parts.append(text)

                    # 2. Extraer y procesar imágenes con OCR
                    image_list = page.get_images(full=True)

                    if image_list:
                        logger.debug(
                            "Found %d images on page %d",
                            len(image_list),
                            page_num + 1
                        )

                    for img_index, img_info in enumerate(image_list):
                        try:
                            # Obtener referencia de la imagen
                            xref = img_info[0]

                            # Extraer la imagen
                            base_image = pdf_document.extract_image(xref)
                            image_bytes = base_image["image"]

                            # Cargar imagen con PIL
                            image = Image.open(io.BytesIO(image_bytes))

                            # Convertir a RGB si es necesario
                            if image.mode not in ("RGB", "L"):
                                image = image.convert("RGB")

                            # Aplicar OCR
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

            # Cerrar el documento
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

    async def _extract_images_from_pdf_page(self, page, page_num: int) -> List[str]:
        """
        Extrae imágenes de una página de PDF y aplica OCR.

        Args:
            page: Objeto Page de PyPDF2
            page_num: Número de página (para logging)

        Returns:
            Lista de textos extraídos de las imágenes mediante OCR
        """
        if not TESSERACT_AVAILABLE:
            return []

        try:
            images_text = []

            # PyPDF2 version 3.x tiene un método diferente para extraer imágenes
            # Intentar con el método más reciente
            if hasattr(page, 'images'):
                for img_index, image in enumerate(page.images):
                    try:
                        # Obtener datos de la imagen
                        image_data = image.data

                        # Cargar imagen con PIL
                        img = Image.open(io.BytesIO(image_data))

                        # Convertir a RGB si es necesario
                        if img.mode not in ("RGB", "L"):
                            img = img.convert("RGB")

                        # Aplicar OCR
                        ocr_text = pytesseract.image_to_string(
                            img,
                            lang="eng+spa",
                            config="--psm 3"
                        ).strip()

                        if ocr_text:
                            formatted_text = f"[IMAGEN PDF Pág.{page_num + 1} #{img_index + 1} - OCR]\n{ocr_text}\n[FIN IMAGEN]"
                            images_text.append(formatted_text)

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

            return images_text

        except Exception as exc:
            logger.warning(
                "Error extracting images from PDF page %d | error=%s",
                page_num + 1,
                exc
            )
            return []

    async def _extract_text_from_plain(self, file_content: bytes) -> str:
        """Extrae texto de un archivo de texto plano."""
        try:
            # Intentar diferentes encodings
            encodings = ["utf-8", "latin-1", "cp1252", "iso-8859-1"]

            for encoding in encodings:
                try:
                    return file_content.decode(encoding)
                except UnicodeDecodeError:
                    continue

            # Si ninguno funciona, usar chardet para detectar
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
        image_extensions = (
            ".png",
            ".jpg",
            ".jpeg",
            ".tiff",
            ".tif",
            ".bmp",
            ".gif",
            ".webp",
        )

        return content_type in image_content_types or filename_lower.endswith(
            image_extensions
        )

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
                config="--psm 3",  # Page segmentation mode: fully automatic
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
        """
        Divide el texto en chunks manejables con overlap.

        Args:
            text: Texto a dividir

        Returns:
            Lista de chunks de texto
        """
        if len(text) <= CHUNK_SIZE:
            return [text]

        chunks = []
        start = 0

        while start < len(text):
            end = start + CHUNK_SIZE

            # Si no es el último chunk, intentar cortar en un espacio
            if end < len(text):
                # Buscar el último espacio en el chunk
                last_space = text.rfind(" ", start, end)
                if last_space > start:
                    end = last_space

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)

            # Mover inicio con overlap
            start = end - CHUNK_OVERLAP if end < len(text) else end

        return chunks

    async def _generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Genera embeddings para una lista de textos usando Gemini Embeddings API.

        Args:
            texts: Lista de textos a vectorizar

        Returns:
            Lista de vectores de embeddings normalizados
        """
        try:
            if not GEMINI_API_KEY:
                raise ValueError("GEMINI_API_KEY no está configurada")

            # Gemini Embeddings API endpoint
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{EMBEDDING_MODEL}:batchEmbedContents"

            # Preparar requests para cada texto
            requests = [
                {
                    "model": f"models/{EMBEDDING_MODEL}",
                    "content": {"parts": [{"text": text}]},
                    "taskType": EMBEDDING_TASK_TYPE,
                    "outputDimensionality": EMBEDDING_DIMENSIONS,
                }
                for text in texts
            ]

            # Llamar a la API de Gemini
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

            # Extraer embeddings de la respuesta
            embeddings = []
            for embedding_result in result.get("embeddings", []):
                values = embedding_result.get("values", [])

                # Normalizar el embedding (recomendado para dimensiones != 3072)
                if EMBEDDING_DIMENSIONS != 3072:
                    import numpy as np

                    values_np = np.array(values)
                    norm = np.linalg.norm(values_np)
                    if norm > 0:
                        values = (values_np / norm).tolist()

                embeddings.append(values)

            logger.info(
                "✅ Generated %d embeddings using Gemini | dimensions=%d",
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
                "Error generating embeddings with Gemini | error=%s",
                exc,
                exc_info=True,
            )
            raise

    async def _ensure_collection_exists(self, collection_name: str) -> None:
        """
        Verifica que existe una colección en Qdrant, si no existe la crea.

        IMPORTANTE: No hay fallback. Si la colección no se puede crear, se lanza una excepción.

        Args:
            collection_name: Nombre de la colección (debe ser específico del proyecto, ej: project-{project_id})

        Raises:
            httpx.HTTPStatusError: Si hay un error HTTP al verificar o crear la colección
            Exception: Si hay cualquier otro error
        """
        # Validar que el nombre de la colección es válido (no debe ser un fallback genérico)
        if not collection_name or collection_name == "ia_factory_context":
            raise ValueError(
                f"Invalid collection name: '{collection_name}'. "
                "Collection name must be project-specific (e.g., 'project-{project_id}'). "
                "No fallback collections allowed."
            )

        try:
            # Verificar si la colección existe usando la API directa de Qdrant
            response = await self.client.get(
                f"{QDRANT_URL}/collections/{collection_name}"
            )

            if response.status_code == 200:
                logger.info(
                    "Collection already exists | collection=%s", collection_name
                )
                # Verificar que realmente existe verificando la respuesta
                collection_info = response.json()
                if collection_info.get("result", {}).get("status") != "green":
                    logger.warning(
                        "Collection exists but status is not green | collection=%s | status=%s",
                        collection_name,
                        collection_info.get("result", {}).get("status"),
                    )
                return

            # Si no existe (404), crear la colección
            if response.status_code == 404:
                logger.info("Creating new collection | collection=%s", collection_name)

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

                # Verificar que la colección se creó correctamente
                verify_response = await self.client.get(
                    f"{QDRANT_URL}/collections/{collection_name}"
                )
                if verify_response.status_code != 200:
                    raise RuntimeError(
                        f"Failed to verify collection creation | collection={collection_name} | "
                        f"status={verify_response.status_code}"
                    )

                logger.info(
                    "✅ Collection created and verified | collection=%s",
                    collection_name,
                )
            else:
                # Cualquier otro código de estado es un error
                response.raise_for_status()

        except httpx.HTTPStatusError as exc:
            logger.error(
                "HTTP error checking/creating collection | collection=%s | status=%d | response=%s",
                collection_name,
                exc.response.status_code,
                exc.response.text[:200] if exc.response.text else "No response body",
            )
            raise RuntimeError(
                f"Failed to ensure collection exists: {collection_name}. "
                f"HTTP {exc.response.status_code}: {exc.response.text[:200] if exc.response.text else 'No details'}"
            ) from exc
        except Exception as exc:
            logger.error(
                "Error ensuring collection exists | collection=%s | error=%s",
                collection_name,
                exc,
                exc_info=True,
            )
            raise RuntimeError(
                f"Failed to ensure collection exists: {collection_name}. Error: {str(exc)}"
            ) from exc

    async def _upload_vectors_to_qdrant(
        self,
        collection_name: str,
        chunks: List[str],
        embeddings: List[List[float]],
        metadata: Dict[str, Any],
    ) -> None:
        """
        Sube vectores a Qdrant con metadata apropiada.

        Args:
            collection_name: Nombre de la colección
            chunks: Lista de chunks de texto
            embeddings: Lista de vectores de embeddings
            metadata: Metadata común para todos los vectores
        """
        try:
            if len(chunks) != len(embeddings):
                raise ValueError(
                    f"Chunks and embeddings count mismatch: {len(chunks)} != {len(embeddings)}"
                )

            # Crear puntos para Qdrant
            points = []
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                # Generar ID único basado en el contenido y metadata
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

            # Subir en batches de 100 puntos para evitar requests muy grandes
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
                    "✅ Uploaded batch to Qdrant | collection=%s | batch=%d/%d | points=%d",
                    collection_name,
                    (i // batch_size) + 1,
                    (len(points) + batch_size - 1) // batch_size,
                    len(batch),
                )

        except Exception as exc:
            logger.error(
                "Error uploading vectors to Qdrant | collection=%s | error=%s",
                collection_name,
                exc,
                exc_info=True,
            )
            raise

    def _generate_point_id(self, storage_key: str, chunk: str, index: int) -> str:
        """
        Genera un ID único para un punto en Qdrant.

        Args:
            storage_key: Clave del archivo en MinIO
            chunk: Texto del chunk
            index: Índice del chunk

        Returns:
            ID único como UUID string
        """
        # Crear hash del contenido para generar ID determinístico
        content = f"{storage_key}:{index}:{chunk[:100]}"
        hash_bytes = hashlib.sha256(content.encode()).digest()

        # Convertir los primeros 16 bytes del hash a UUID
        # Esto genera un UUID válido de forma determinística
        import uuid

        return str(uuid.UUID(bytes=hash_bytes[:16]))

    def _generate_message_point_id(
        self, conversation_id: str, session_id: str, chunk: str, index: int
    ) -> str:
        """
        Genera un ID único para un punto de mensaje en Qdrant.

        Args:
            conversation_id: ID de la conversación
            session_id: ID de la sesión
            chunk: Texto del chunk
            index: Índice del chunk

        Returns:
            ID único como UUID string
        """
        # Crear hash del contenido para generar ID determinístico
        content = f"{conversation_id}:{session_id}:{index}:{chunk[:100]}"
        hash_bytes = hashlib.sha256(content.encode()).digest()

        # Convertir los primeros 16 bytes del hash a UUID
        # Esto genera un UUID válido de forma determinística
        import uuid

        return str(uuid.UUID(bytes=hash_bytes[:16]))

    async def _upload_message_vectors_to_qdrant(
        self,
        collection_name: str,
        chunks: List[str],
        embeddings: List[List[float]],
        metadata: Dict[str, Any],
    ) -> None:
        """
        Sube vectores de mensajes a Qdrant con metadata apropiada.

        Args:
            collection_name: Nombre de la colección
            chunks: Lista de chunks de texto
            embeddings: Lista de vectores de embeddings
            metadata: Metadata común para todos los vectores
        """
        try:
            if len(chunks) != len(embeddings):
                raise ValueError(
                    f"Chunks and embeddings count mismatch: {len(chunks)} != {len(embeddings)}"
                )

            # Crear puntos para Qdrant
            points = []
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                # Generar ID único basado en el contenido y metadata
                point_id = self._generate_message_point_id(
                    metadata["conversation_id"],
                    metadata["session_id"],
                    chunk,
                    i,
                )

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

            # Subir en batches de 100 puntos para evitar requests muy grandes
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
                    "✅ Uploaded message batch to Qdrant | collection=%s | batch=%d/%d | points=%d",
                    collection_name,
                    (i // batch_size) + 1,
                    (len(points) + batch_size - 1) // batch_size,
                    len(batch),
                )

        except Exception as exc:
            logger.error(
                "Error uploading message vectors to Qdrant | collection=%s | error=%s",
                collection_name,
                exc,
                exc_info=True,
            )
            raise

    def _backlog_to_text_chunks(self, backlog: Dict[str, Any]) -> List[str]:
        """
        Convierte el backlog JSON a chunks de texto estructurado para vectorización.

        Usa la estructura real del BacklogUpdate generado por el Owner Agent:
        - risks: List[Dict] con name, description, impact, likelihood, mitigation
        - epics: List[Dict] con name, description, business_value, user_stories
        - user_stories: List[Dict] con title, description, acceptance_criteria, priority, estimate_story_points, technical_tasks
        - technical_tasks: List[Dict] con title, description, type, estimate_hours
        - stakeholders, constraints, open_questions: List[str]

        Args:
            backlog: Diccionario con la estructura completa del backlog (BacklogUpdate)

        Returns:
            Lista de chunks de texto estructurado
        """
        chunks = []

        # Chunk 1: Contexto de negocio (campos de nivel superior)
        business_context_parts = []

        # Campos de business context
        if backlog.get("business_objective"):
            business_context_parts.append(
                f"Objetivo de negocio: {backlog['business_objective']}"
            )
        if backlog.get("target_users"):
            business_context_parts.append(
                f"Usuarios objetivo: {backlog['target_users']}"
            )
        if backlog.get("success_metrics"):
            business_context_parts.append(
                f"Métricas de éxito: {backlog['success_metrics']}"
            )
        if backlog.get("overview"):
            business_context_parts.append(f"Resumen ejecutivo: {backlog['overview']}")

        # Stakeholders: List[str]
        stakeholders = backlog.get("stakeholders")
        if stakeholders:
            if isinstance(stakeholders, list):
                business_context_parts.append(
                    f"Stakeholders: {', '.join(str(s) for s in stakeholders)}"
                )
            elif isinstance(stakeholders, str):
                business_context_parts.append(f"Stakeholders: {stakeholders}")

        # Constraints: List[str]
        constraints = backlog.get("constraints")
        if constraints:
            if isinstance(constraints, list):
                business_context_parts.append(
                    f"Restricciones: {', '.join(str(c) for c in constraints)}"
                )
            elif isinstance(constraints, str):
                business_context_parts.append(f"Restricciones: {constraints}")

        if business_context_parts:
            chunks.append("\n".join(business_context_parts))

        # Chunk 2: Riesgos (List[Dict] con name, description, impact, likelihood, mitigation)
        risks = backlog.get("risks", [])
        if risks and isinstance(risks, list):
            risk_parts = ["Riesgos identificados:"]
            for risk in risks:
                if isinstance(risk, dict):
                    risk_name = risk.get("name", "")
                    if risk_name:  # name es requerido
                        risk_text = f"- {risk_name}"
                        if risk.get("description"):
                            risk_text += f": {risk.get('description')}"
                        if risk.get("impact"):
                            risk_text += f" | Impacto: {risk.get('impact')}"
                        if risk.get("likelihood"):
                            risk_text += f" | Probabilidad: {risk.get('likelihood')}"
                        if risk.get("mitigation"):
                            risk_text += f" | Mitigación: {risk.get('mitigation')}"
                        risk_parts.append(risk_text)
            if len(risk_parts) > 1:
                chunks.append("\n".join(risk_parts))

        # Chunk 3: Preguntas abiertas (List[str])
        open_questions = backlog.get("open_questions", [])
        if open_questions:
            if isinstance(open_questions, list):
                questions_text = "Preguntas abiertas:\n" + "\n".join(
                    f"- {str(q)}" for q in open_questions if q
                )
            elif isinstance(open_questions, str):
                questions_text = f"Preguntas abiertas: {open_questions}"
            else:
                questions_text = None
            if questions_text:
                chunks.append(questions_text)

        # Chunks 4+: Épicas con sus historias y tareas
        # epics: List[Dict] con name, description, business_value, user_stories
        epics = backlog.get("epics", [])
        if epics and isinstance(epics, list):
            for epic_idx, epic in enumerate(epics, 1):
                if not isinstance(epic, dict):
                    continue

                epic_name = epic.get("name", "")
                epic_desc = epic.get("description", "")
                epic_value = epic.get("business_value", "")
                user_stories = epic.get("user_stories", [])

                if not epic_name:
                    continue  # Skip épicas sin nombre

                # Chunk por épica (incluye nombre, descripción, valor de negocio)
                epic_chunk_parts = [f"Épica {epic_idx}: {epic_name}"]
                if epic_desc:
                    epic_chunk_parts.append(f"Descripción: {epic_desc}")
                if epic_value:
                    epic_chunk_parts.append(f"Valor de negocio: {epic_value}")

                # Agregar historias con sus detalles
                if user_stories and isinstance(user_stories, list):
                    epic_chunk_parts.append(
                        f"\nHistorias de usuario ({len(user_stories)}):"
                    )
                    for story_idx, story in enumerate(user_stories, 1):
                        if not isinstance(story, dict):
                            continue

                        story_title = story.get("title", "")
                        story_desc = story.get("description", "")
                        story_priority = story.get("priority", "")
                        story_points = story.get("estimate_story_points")

                        if story_title:
                            story_text = f"  {story_idx}. {story_title}"
                            if story_desc:
                                story_text += f": {story_desc}"
                            if story_priority:
                                story_text += f" [Prioridad: {story_priority}]"
                            if story_points:
                                story_text += f" [Story Points: {story_points}]"
                            epic_chunk_parts.append(story_text)

                            # Criterios de aceptación: List[str]
                            acceptance_criteria = story.get("acceptance_criteria", [])
                            if acceptance_criteria and isinstance(
                                acceptance_criteria, list
                            ):
                                epic_chunk_parts.append("    Criterios de aceptación:")
                                for crit in acceptance_criteria:
                                    if crit:
                                        epic_chunk_parts.append(f"      - {str(crit)}")

                            # Tareas técnicas: List[Dict] con title, description, type, estimate_hours
                            technical_tasks = story.get("technical_tasks", [])
                            if technical_tasks and isinstance(technical_tasks, list):
                                epic_chunk_parts.append(
                                    f"    Tareas técnicas ({len(technical_tasks)}):"
                                )
                                for task in technical_tasks:
                                    if isinstance(task, dict):
                                        task_title = task.get("title", "")
                                        task_desc = task.get("description", "")
                                        task_type = task.get("type", "")
                                        task_hours = task.get("estimate_hours")

                                        if task_title:
                                            task_text = f"      - {task_title}"
                                            if task_desc:
                                                task_text += f": {task_desc}"
                                            if task_type:
                                                task_text += f" [{task_type}]"
                                            if task_hours:
                                                task_text += f" ({task_hours}h)"
                                            epic_chunk_parts.append(task_text)

                chunks.append("\n".join(epic_chunk_parts))

        return chunks

    async def process_backlog_async(
        self,
        project_id: str,
        conversation_id: str,
        session_id: str,
        backlog: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Procesa el backlog completo de forma asíncrona (fire-and-forget) y lo vectoriza en Qdrant.

        Este método se ejecuta en background cuando el Owner Agent completa y hace handoff al Architect.

        Args:
            project_id: ID del proyecto
            conversation_id: ID de la conversación
            session_id: ID de la sesión
            backlog: Diccionario con la estructura completa del backlog (BacklogUpdate)
            metadata: Metadata adicional opcional
        """
        try:
            logger.info(
                "Starting async backlog vectorization | project=%s | conversation=%s | session=%s | epics=%d",
                project_id,
                conversation_id,
                session_id,
                len(backlog.get("epics", [])),
            )

            # Validar project_id
            if not project_id or not project_id.strip():
                raise ValueError(
                    f"Invalid project_id: '{project_id}'. "
                    "project_id is required and cannot be empty."
                )

            # Convertir backlog a chunks de texto estructurado
            chunks = self._backlog_to_text_chunks(backlog)
            logger.info(
                "Backlog converted to chunks | conversation=%s | chunks=%d",
                conversation_id,
                len(chunks),
            )

            if not chunks:
                logger.warning(
                    "No chunks created from backlog | conversation=%s", conversation_id
                )
                return

            # Generar embeddings para cada chunk
            embeddings = await self._generate_embeddings(chunks)
            logger.info(
                "Embeddings generated for backlog | conversation=%s | count=%d",
                conversation_id,
                len(embeddings),
            )

            # Verificar/crear colección en Qdrant
            collection_name = f"project-{project_id}"

            if not collection_name.startswith("project-"):
                raise ValueError(
                    f"Invalid collection name format: '{collection_name}'. "
                    "Collection name must start with 'project-' prefix."
                )

            await self._ensure_collection_exists(collection_name)

            # Preparar metadata rica para Qdrant
            base_metadata = {
                "project_id": project_id,
                "conversation_id": conversation_id,
                "session_id": session_id,
                "source": "STRUCTURED_BACKLOG",
                "doc_type": "backlog",
                "is_backlog": True,  # Campo explícito para identificar backlog
                "content_type": "application/json",
                "processed_at": datetime.utcnow().isoformat(),
                "uploader": "owner_agent",
            }

            # Agregar metadata específica del backlog
            backlog_metadata = {
                "current_phase": backlog.get("current_phase", ""),
                "business_objective": backlog.get("business_objective"),
                "target_users": backlog.get("target_users"),
                "success_metrics": backlog.get("success_metrics"),
                "overview": backlog.get("overview"),
                "has_epics": len(backlog.get("epics", [])) > 0,
                "epics_count": len(backlog.get("epics", [])),
                "total_stories": sum(
                    len(epic.get("user_stories", []))
                    for epic in backlog.get("epics", [])
                    if isinstance(epic, dict)
                ),
                "total_tasks": sum(
                    len(story.get("technical_tasks", []))
                    for epic in backlog.get("epics", [])
                    if isinstance(epic, dict)
                    for story in epic.get("user_stories", [])
                    if isinstance(story, dict)
                ),
                "has_risks": len(backlog.get("risks", [])) > 0,
                "risks_count": len(backlog.get("risks", [])),
                "has_open_questions": len(backlog.get("open_questions", [])) > 0,
                "open_questions_count": len(backlog.get("open_questions", [])),
            }

            # Agregar metadata adicional si se proporciona
            if metadata:
                base_metadata.update(metadata)

            # Combinar metadata base con metadata del backlog
            full_metadata = {**base_metadata, **backlog_metadata}

            # Subir vectores a Qdrant
            await self._upload_backlog_vectors_to_qdrant(
                collection_name=collection_name,
                chunks=chunks,
                embeddings=embeddings,
                backlog=backlog,
                metadata=full_metadata,
            )

            logger.info(
                "Backlog vectorization completed | project=%s | conversation=%s | chunks=%d",
                project_id,
                conversation_id,
                len(chunks),
            )

        except Exception as exc:
            logger.error(
                "Error vectorizing backlog | project=%s | conversation=%s | session=%s | error=%s",
                project_id,
                conversation_id,
                session_id,
                exc,
                exc_info=True,
            )
            # No re-raise para mantener el patrón fire-and-forget

    def _generate_backlog_point_id(
        self, conversation_id: str, session_id: str, chunk: str, index: int
    ) -> str:
        """
        Genera un ID único para un punto de backlog en Qdrant.

        Args:
            conversation_id: ID de la conversación
            session_id: ID de la sesión
            chunk: Texto del chunk
            index: Índice del chunk

        Returns:
            ID único como UUID string
        """
        content = f"backlog:{conversation_id}:{session_id}:{index}:{chunk[:100]}"
        hash_bytes = hashlib.sha256(content.encode()).digest()
        import uuid

        return str(uuid.UUID(bytes=hash_bytes[:16]))

    async def _upload_backlog_vectors_to_qdrant(
        self,
        collection_name: str,
        chunks: List[str],
        embeddings: List[List[float]],
        backlog: Dict[str, Any],
        metadata: Dict[str, Any],
    ) -> None:
        """
        Sube vectores del backlog a Qdrant con metadata rica.

        Args:
            collection_name: Nombre de la colección
            chunks: Lista de chunks de texto estructurado
            embeddings: Lista de vectores de embeddings
            backlog: Diccionario completo del backlog
            metadata: Metadata común para todos los vectores
        """
        try:
            if len(chunks) != len(embeddings):
                raise ValueError(
                    f"Chunks and embeddings count mismatch: {len(chunks)} != {len(embeddings)}"
                )

            # Crear puntos para Qdrant
            points = []
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                # Generar ID único basado en el contenido y metadata
                point_id = self._generate_backlog_point_id(
                    metadata["conversation_id"],
                    metadata["session_id"],
                    chunk,
                    i,
                )

                # Determinar el tipo de chunk basado en el contenido
                chunk_type = "business_context"
                if "Riesgos identificados" in chunk:
                    chunk_type = "risks"
                elif "Preguntas abiertas" in chunk:
                    chunk_type = "open_questions"
                elif chunk.startswith("Épica"):
                    chunk_type = "epic"

                # Extraer información específica del chunk si es una épica
                epic_info = {}
                if chunk_type == "epic":
                    # Intentar extraer número de épica del chunk
                    import re

                    epic_match = re.search(r"Épica (\d+):", chunk)
                    if epic_match:
                        epic_info["epic_index"] = int(epic_match.group(1))
                        # Buscar la épica correspondiente en el backlog
                        epics = backlog.get("epics", [])
                        epic_idx = epic_info["epic_index"] - 1
                        if 0 <= epic_idx < len(epics):
                            epic = epics[epic_idx]
                            if isinstance(epic, dict):
                                epic_info["epic_name"] = epic.get("name", "")
                                epic_info["epic_business_value"] = epic.get(
                                    "business_value", ""
                                )

                point_payload = {
                    **metadata,
                    "chunk_index": i,
                    "chunk_text": chunk,
                    "chunk_type": chunk_type,
                    "total_chunks": len(chunks),
                    **epic_info,  # Agregar info de épica si aplica
                }

                points.append(
                    {
                        "id": point_id,
                        "vector": {"default": embedding},
                        "payload": point_payload,
                    }
                )

            # Subir en batches de 100 puntos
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
                    "Uploaded backlog batch to Qdrant | collection=%s | batch=%d/%d | points=%d",
                    collection_name,
                    (i // batch_size) + 1,
                    (len(points) + batch_size - 1) // batch_size,
                    len(batch),
                )

        except Exception as exc:
            logger.error(
                "Error uploading backlog vectors to Qdrant | collection=%s | error=%s",
                collection_name,
                exc,
                exc_info=True,
            )
            raise

    async def close(self):
        """Cierra el cliente HTTP."""
        await self.client.aclose()


# Singleton global para reutilizar
_document_vectorization_service: Optional[DocumentVectorizationService] = None


def get_document_vectorization_service() -> DocumentVectorizationService:
    """Obtiene la instancia singleton del servicio."""
    global _document_vectorization_service
    if _document_vectorization_service is None:
        _document_vectorization_service = DocumentVectorizationService()
    return _document_vectorization_service
