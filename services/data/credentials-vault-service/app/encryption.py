"""
Encryption module for Credentials Vault Service.

Implements AES-256-GCM encryption/decryption for secure credential storage.
"""

import base64
import os
from typing import Optional

from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes


def get_encryption_key() -> bytes:
    """
    Obtener clave de encriptación desde variable de entorno.
    
    Si la clave no está en formato base64 válido, se genera una nueva automáticamente
    usando el valor como semilla (hash).
    
    Returns:
        bytes: Clave de 32 bytes (256 bits)
    
    Raises:
        RuntimeError: Si la variable de entorno no está configurada
    """
    key_b64 = os.getenv("VAULT_ENCRYPTION_KEY")
    if not key_b64:
        raise RuntimeError("VAULT_ENCRYPTION_KEY environment variable is required")
    
    # Intentar decodificar como base64
    try:
        key = base64.b64decode(key_b64, validate=True)
        if len(key) == 32:
            return key
        # Si la longitud no es 32, generar desde el valor
    except Exception:
        # Si no es base64 válido, generar clave desde el valor usando hash
        pass
    
    # Generar clave de 32 bytes desde el valor usando SHA256
    import hashlib
    key = hashlib.sha256(key_b64.encode('utf-8')).digest()
    
    return key


def encrypt_credential(value: str, encryption_key: Optional[bytes] = None) -> str:
    """
    Encripta un valor usando AES-256-GCM.
    
    Estructura del ciphertext:
    [IV (12 bytes)] + [Tag (16 bytes)] + [Ciphertext (variable)]
    
    Args:
        value: Valor a encriptar (string)
        encryption_key: Clave de 32 bytes (256 bits). Si no se proporciona, se obtiene de env.
    
    Returns:
        String base64 con: IV (12 bytes) + Tag (16 bytes) + Ciphertext
    
    Raises:
        ValueError: Si el valor está vacío o None
    """
    if not value:
        return ""
    
    if encryption_key is None:
        encryption_key = get_encryption_key()
    
    # Generar IV único (96 bits para GCM)
    iv = get_random_bytes(12)
    
    # Crear cipher
    cipher = AES.new(encryption_key, AES.MODE_GCM, nonce=iv)
    
    # Encriptar y obtener tag de autenticación
    ciphertext, tag = cipher.encrypt_and_digest(value.encode('utf-8'))
    
    # Combinar: IV + Tag + Ciphertext
    encrypted = iv + tag + ciphertext
    
    # Codificar en base64 para almacenamiento
    return base64.b64encode(encrypted).decode('utf-8')


def decrypt_credential(encrypted_value: str, encryption_key: Optional[bytes] = None) -> str:
    """
    Desencripta un valor usando AES-256-GCM.
    
    Args:
        encrypted_value: String base64 con datos encriptados
        encryption_key: Clave de 32 bytes (256 bits). Si no se proporciona, se obtiene de env.
    
    Returns:
        String desencriptado
    
    Raises:
        ValueError: Si la desencriptación falla (tag inválido o formato incorrecto)
    """
    if not encrypted_value:
        return ""
    
    if encryption_key is None:
        encryption_key = get_encryption_key()
    
    try:
        # Decodificar base64
        encrypted = base64.b64decode(encrypted_value.encode('utf-8'))
        
        # Validar tamaño mínimo (12 + 16 = 28 bytes mínimo)
        if len(encrypted) < 28:
            raise ValueError("Encrypted value too short")
        
        # Extraer componentes
        iv = encrypted[:12]           # Primeros 12 bytes
        tag = encrypted[12:28]        # Siguientes 16 bytes
        ciphertext = encrypted[28:]   # Resto
        
        # Crear cipher
        cipher = AES.new(encryption_key, AES.MODE_GCM, nonce=iv)
        
        # Desencriptar y verificar tag
        plaintext = cipher.decrypt_and_verify(ciphertext, tag)
        
        # Decodificar a string
        return plaintext.decode('utf-8')
    
    except Exception as e:
        raise ValueError(f"Failed to decrypt credential: {str(e)}")

