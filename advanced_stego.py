from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
import base64

def encrypt_bytes(data: bytes, password: str) -> bytes:
    key = password.encode('utf-8').ljust(32, b'\0')[:32]
    nonce = get_random_bytes(12)
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    ciphertext, tag = cipher.encrypt_and_digest(data)
    return nonce + tag + ciphertext

def decrypt_bytes(data: bytes, password: str) -> bytes:
    key = password.encode('utf-8').ljust(32, b'\0')[:32]
    nonce, tag, ciphertext = data[:12], data[12:28], data[28:]
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    return cipher.decrypt_and_verify(ciphertext, tag)

from stego.image_stego import embed_lsb, extract_lsb, calculate_capacity, analyze_security
from stego.audio_stego import embed_lsb_audio, extract_lsb_audio, calculate_audio_capacity, analyze_audio_security
import zlib

def encode_data_into_media(media_path: str, payload: bytes, password: str,
                           output_path: str, lsb_bits: int = 1, use_compression: bool = True) -> dict:
    """
    Encode data into either image or audio file.
    """
    if media_path.lower().endswith(('.png', '.bmp', '.jpg', '.jpeg')):
        return encode_data_into_image(media_path, payload, password, output_path, lsb_bits, use_compression)
    elif media_path.lower().endswith(('.wav', '.wave')):
        return encode_data_into_audio(media_path, payload, password, output_path, lsb_bits, use_compression)
    else:
        return {'success': False, 'error': 'Unsupported file format'}

def decode_data_from_media(media_path: str, password: str, expected_lsb_bits: int = 1) -> dict:
    """
    Decode data from either image or audio file.
    """
    if media_path.lower().endswith(('.png', '.bmp', '.jpg', '.jpeg')):
        return decode_data_from_image(media_path, password, expected_lsb_bits)
    elif media_path.lower().endswith(('.wav', '.wave')):
        return decode_data_from_audio(media_path, password, expected_lsb_bits)
    else:
        return {'success': False, 'error': 'Unsupported file format'}

# ================= IMAGE ENCODING ==================
def encode_data_into_image(carrier_image_path: str, payload: bytes, password: str,
                           output_image_path: str, lsb_bits: int = 1, use_compression: bool = True) -> dict:
    """Encode data into an image file using LSB steganography."""
    try:
        # Compress payload if enabled
        if use_compression:
            compressed_payload = zlib.compress(payload)
            compression_ratio = len(payload) / len(compressed_payload)
        else:
            compressed_payload = payload
            compression_ratio = 1.0

        # Encrypt payload using AES-GCM
        encrypted_payload = encrypt_bytes(compressed_payload, password)

        # Embed encrypted payload into image
        result = embed_lsb(carrier_image_path, encrypted_payload, output_image_path, lsb_bits)

        if result['success']:
            # Analyze security after embedding
            security = analyze_security(output_image_path)

            return {
                'success': True,
                'original_size': len(payload),
                'compressed_size': len(compressed_payload),
                'encrypted_size': len(encrypted_payload),
                'compression_ratio': compression_ratio,
                'security_score': security.get('security_score', 0),
                'security_level': security.get('security_level', 'Unknown'),
                'message': f"✅ Successfully encoded {len(payload)} bytes into image"
            }
        else:
            return result

    except Exception as e:
        return {'success': False, 'error': str(e)}

# ================= IMAGE DECODING ==================
def decode_data_from_image(stego_image_path: str, password: str,
                           expected_lsb_bits: int = 1) -> dict:
    """Decode data from an image file."""
    try:
        # Extract encrypted payload
        encrypted_payload = extract_lsb(stego_image_path, expected_lsb_bits)

        if encrypted_payload is None:
            return {'success': False, 'error': 'No data found or extraction failed'}

        # Decrypt payload using AES-GCM
        try:
            compressed_payload = decrypt_bytes(encrypted_payload, password)
        except ValueError as e:
            return {'success': False, 'error': f'Decryption failed: {e}'}

        # Decompress if compressed earlier
        try:
            original_payload = zlib.decompress(compressed_payload)
            was_compressed = True
        except zlib.error:
            original_payload = compressed_payload
            was_compressed = False

        # Analyze security
        security = analyze_security(stego_image_path)

        return {
            'success': True,
            'data': original_payload,
            'data_size': len(original_payload),
            'was_compressed': was_compressed,
            'security_score': security.get('security_score', 0),
            'security_level': security.get('security_level', 'Unknown'),
            'message': f"✅ Successfully decoded {len(original_payload)} bytes from image"
        }

    except Exception as e:
        return {'success': False, 'error': str(e)}

# ================= AUDIO ENCODING ==================
def encode_data_into_audio(audio_path: str, payload: bytes, password: str,
                           output_path: str, lsb_bits: int = 1, use_compression: bool = True) -> dict:
    """Encode data into audio file."""
    try:
        # Compress payload if enabled
        if use_compression:
            compressed_payload = zlib.compress(payload)
            compression_ratio = len(payload) / len(compressed_payload)
        else:
            compressed_payload = payload
            compression_ratio = 1.0

        # Encrypt payload using AES-GCM
        encrypted_payload = encrypt_bytes(compressed_payload, password)

        # Embed encrypted payload into audio
        result = embed_lsb_audio(audio_path, encrypted_payload, output_path, lsb_bits)

        if result['success']:
            # Analyze security after embedding
            security = analyze_audio_security(output_path)

            return {
                'success': True,
                'original_size': len(payload),
                'compressed_size': len(compressed_payload),
                'encrypted_size': len(encrypted_payload),
                'compression_ratio': compression_ratio,
                'security_score': security.get('security_score', 0),
                'security_level': security.get('security_level', 'Unknown'),
                'message': f"✅ Successfully encoded {len(payload)} bytes into audio"
            }
        else:
            return result

    except Exception as e:
        return {'success': False, 'error': str(e)}

# ================= AUDIO DECODING ==================
def decode_data_from_audio(audio_path: str, password: str,
                           expected_lsb_bits: int = 1) -> dict:
    """Decode data from audio file."""
    try:
        # Extract encrypted payload
        encrypted_payload = extract_lsb_audio(audio_path, expected_lsb_bits)

        if encrypted_payload is None:
            return {'success': False, 'error': 'No data found or extraction failed'}

        # Decrypt payload using AES-GCM
        try:
            compressed_payload = decrypt_bytes(encrypted_payload, password)
        except ValueError as e:
            return {'success': False, 'error': f'Decryption failed: {e}'}

        # Decompress if compressed earlier
        try:
            original_payload = zlib.decompress(compressed_payload)
            was_compressed = True
        except zlib.error:
            original_payload = compressed_payload
            was_compressed = False

        # Analyze security
        security = analyze_audio_security(audio_path)

        return {
            'success': True,
            'data': original_payload,
            'data_size': len(original_payload),
            'was_compressed': was_compressed,
            'security_score': security.get('security_score', 0),
            'security_level': security.get('security_level', 'Unknown'),
            'message': f"✅ Successfully decoded {len(original_payload)} bytes from audio"
        }

    except Exception as e:
        return {'success': False, 'error': str(e)}
