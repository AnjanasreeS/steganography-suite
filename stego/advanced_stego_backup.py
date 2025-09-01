from crypto.aes_gcm import encrypt_bytes, decrypt_bytes
from stego.image_stego import embed_lsb, extract_lsb, calculate_capacity, analyze_security
from stego.audio_stego import embed_lsb_audio, extract_lsb_audio, calculate_audio_capacity, analyze_audio_security, record_audio
import zlib

def encode_data_into_media(media_path: str, payload: bytes, password: str, 
                          output_path: str, lsb_bits: int = 1, use_compression: bool = True) -> dict:
    """
    Encode data into either image or audio file.
    """
    # Determine media type
    if media_path.lower().endswith(('.png', '.bmp', '.jpg', '.jpeg')):
        return encode_data_into_image(media_path, payload, password, output_path, lsb_bits, use_compression)
    elif media_path.lower().endswith(('.wav', '.wave')):
        return encode_data_into_audio(media_path, payload, password, output_path, lsb_bits, use_compression)
    else:
        return {'success': False, 'error': 'Unsupported file format'}

def decode_data_from_media(media_path: str, password: str, 
                          expected_lsb_bits: int = 1) -> dict:
    """
    Decode data from either image or audio file.
    """
    if media_path.lower().endswith(('.png', '.bmp', '.jpg', '.jpeg')):
        return decode_data_from_image(media_path, password, expected_lsb_bits)
    elif media_path.lower().endswith(('.wav', '.wave')):
        return decode_data_from_audio(media_path, password, expected_lsb_bits)
    else:
        return {'success': False, 'error': 'Unsupported file format'}

def encode_data_into_audio(audio_path: str, payload: bytes, password: str, 
                          output_path: str, lsb_bits: int = 1, use_compression: bool = True) -> dict:
    """Encode data into audio file."""
    try:
        # Compress
        if use_compression:
            compressed_payload = zlib.compress(payload)
            compression_ratio = len(payload) / len(compressed_payload)
        else:
            compressed_payload = payload
            compression_ratio = 1.0
        
        # Encrypt
        encrypted_payload = encrypt_bytes(compressed_payload, password)
        
        # Embed
        result = embed_lsb_audio(audio_path, encrypted_payload, output_path, lsb_bits)
        
        if result['success']:
            # Analyze security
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

def decode_data_from_audio(audio_path: str, password: str, 
                          expected_lsb_bits: int = 1) -> dict:
    """Decode data from audio file."""
    try:
        # Extract
        encrypted_payload = extract_lsb_audio(audio_path, expected_lsb_bits)
        
        if encrypted_payload is None:
            return {'success': False, 'error': 'No data found or extraction failed'}
        
        # Decrypt
        try:
            compressed_payload = decrypt_bytes(encrypted_payload, password)
        except ValueError as e:
            return {'success': False, 'error': f'Decryption failed: {e}'}
        
        # Decompress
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

# Keep existing image functions...
def encode_data_into_image(carrier_image_path: str, payload: bytes, password: str, 
                          output_image_path: str, lsb_bits: int = 1, use_compression: bool = True) -> dict:
    # ... existing image code ...

def decode_data_from_image(stego_image_path: str, password: str, 
                          expected_lsb_bits: int = 1) -> dict;
