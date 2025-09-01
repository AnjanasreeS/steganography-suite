import numpy as np
from PIL import Image
import zlib
import base64
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import os

def derive_key(password: str, salt: bytes = None) -> tuple:
    """Derive encryption key from password"""
    if salt is None:
        salt = os.urandom(16)
    
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
    return key, salt

def encrypt_data(data: bytes, password: str) -> tuple:
    """Encrypt data using password"""
    key, salt = derive_key(password)
    fernet = Fernet(key)
    encrypted_data = fernet.encrypt(data)
    return encrypted_data, salt

def decrypt_data(encrypted_data: bytes, password: str, salt: bytes) -> bytes:
    """Decrypt data using password and salt"""
    key, _ = derive_key(password, salt)
    fernet = Fernet(key)
    return fernet.decrypt(encrypted_data)

def encode_data_into_image(carrier_image_path: str, payload: bytes, password: str, 
                          output_image_path: str, lsb_bits: int = 1, use_compression: bool = True) -> dict:
    """Encode data into image using LSB steganography"""
    try:
        if use_compression:
            payload = zlib.compress(payload)
        
        encrypted_payload, salt = encrypt_data(payload, password)
        
        payload_size = len(encrypted_payload).to_bytes(4, 'big')
        full_payload = salt + payload_size + encrypted_payload
        
        required_pixels = len(full_payload) * 8 // lsb_bits
        if required_pixels % 3 != 0:
            required_pixels += 3 - (required_pixels % 3)
        
        img = Image.open(carrier_image_path)
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        pixels = np.array(img)
        total_pixels = pixels.shape[0] * pixels.shape[1]
        
        if required_pixels > total_pixels:
            return {'success': False, 'error': f'Image too small. Need {required_pixels} pixels, have {total_pixels}'}
        
        binary_payload = ''.join([format(byte, '08b') for byte in full_payload])
        
        flat_pixels = pixels.reshape(-1, 3)
        bit_pos = 0
        
        for i in range(len(flat_pixels)):
            if bit_pos >= len(binary_payload):
                break
            
            for channel in range(3):
                if bit_pos >= len(binary_payload):
                    break
                
                current_val = flat_pixels[i, channel]
                mask = (255 << lsb_bits) & 0xFF
                cleared_val = current_val & mask
                
                bits_to_embed = binary_payload[bit_pos:bit_pos+lsb_bits]
                if len(bits_to_embed) < lsb_bits:
                    bits_to_embed = bits_to_embed.ljust(lsb_bits, '0')
                
                embed_val = int(bits_to_embed, 2)
                new_val = cleared_val | embed_val
                flat_pixels[i, channel] = new_val
                
                bit_pos += lsb_bits
        
        stego_pixels = flat_pixels.reshape(pixels.shape)
        stego_img = Image.fromarray(stego_pixels.astype('uint8'))
        stego_img.save(output_image_path)
        
        return {
            'success': True,
            'message': f'Data encoded successfully into {output_image_path}',
            'original_size': len(payload),
            'encoded_size': len(full_payload),
            'pixels_used': required_pixels
        }
    
    except Exception as e:
        return {'success': False, 'error': str(e)}

def decode_data_from_image(stego_image_path: str, password: str, expected_lsb_bits: int = 1) -> dict:
    """Decode data from image using LSB steganography"""
    try:
        img = Image.open(stego_image_path)
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        pixels = np.array(img)
        flat_pixels = pixels.reshape(-1, 3)
        
        extracted_bits = []
        total_bits_needed = (16 + 4) * 8
        
        for i in range(len(flat_pixels)):
            for channel in range(3):
                if len(extracted_bits) >= total_bits_needed:
                    break
                
                pixel_val = flat_pixels[i, channel]
                bits = format(pixel_val & ((1 << expected_lsb_bits) - 1), f'0{expected_lsb_bits}b')
                extracted_bits.append(bits)
            
            if len(extracted_bits) >= total_bits_needed:
                break
        
        binary_string = ''.join(extracted_bits)
        header_bytes = []
        
        for i in range(0, total_bits_needed, 8):
            byte_bits = binary_string[i:i+8]
            if len(byte_bits) < 8:
                break
            header_bytes.append(int(byte_bits, 2))
        
        header_bytes = bytes(header_bytes)
        salt = header_bytes[:16]
        payload_size = int.from_bytes(header_bytes[16:20], 'big')
        
        total_bits_needed = payload_size * 8
        extracted_bits = []
        start_pixel = (total_bits_needed // (3 * expected_lsb_bits)) + 1
        
        for i in range(start_pixel, len(flat_pixels)):
            for channel in range(3):
                if len(extracted_bits) >= total_bits_needed:
                    break
                
                pixel_val = flat_pixels[i, channel]
                bits = format(pixel_val & ((1 << expected_lsb_bits) - 1), f'0{expected_lsb_bits}b')
                extracted_bits.append(bits)
            
            if len(extracted_bits) >= total_bits_needed:
                break
        
        binary_string = ''.join(extracted_bits)
        encrypted_payload = bytearray()
        
        for i in range(0, total_bits_needed, 8):
            if i + 8 > len(binary_string):
                break
            byte_bits = binary_string[i:i+8]
            encrypted_payload.append(int(byte_bits, 2))
        
        try:
            decrypted_data = decrypt_data(bytes(encrypted_payload), password, salt)
            try:
                decompressed_data = zlib.decompress(decrypted_data)
                return {
                    'success': True,
                    'data': decompressed_data,
                    'size': len(decompressed_data)
                }
            except:
                return {
                    'success': True,
                    'data': decrypted_data,
                    'size': len(decrypted_data),
                    'note': 'Data was not compressed'
                }
        
        except Exception as e:
            return {'success': False, 'error': f'Decryption failed: {str(e)}'}
    
    except Exception as e:
        return {'success': False, 'error': str(e)}
