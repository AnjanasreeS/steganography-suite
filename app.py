#!/usr/bin/env python3
"""
Advanced Steganography Suite - Complete Web Application
Support for Image, Audio, Video, and Text steganography
"""
from flask import Flask, render_template, request, jsonify, send_file, send_from_directory
from flask_cors import CORS
import os
import sys
import wave
import cv2
import numpy as np
from PIL import Image
import base64
import re
from Crypto.Cipher import AES
from Crypto.Protocol.KDF import PBKDF2
from Crypto.Random import get_random_bytes
import subprocess
import tempfile

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'
CORS(app)

# Configuration
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['OUTPUT_FOLDER'] = OUTPUT_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# AES Encryption Functions
def derive_key(password, salt):
    return PBKDF2(password, salt, 32, count=100000)

def encrypt_data(data, password):
    salt = get_random_bytes(16)
    key = derive_key(password, salt)
    nonce = get_random_bytes(12)  # GCM recommends 12-byte nonce
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    ciphertext, tag = cipher.encrypt_and_digest(data)
    return salt + nonce + tag + ciphertext

def decrypt_data(encrypted_data, password):
    try:
        if len(encrypted_data) < 44:  # 16 (salt) + 12 (nonce) + 16 (tag) = 44
            raise Exception("Encrypted data too short")
            
        salt = encrypted_data[:16]
        nonce = encrypted_data[16:28]  # 12-byte nonce
        tag = encrypted_data[28:44]    # 16-byte tag
        ciphertext = encrypted_data[44:]
        
        key = derive_key(password, salt)
        cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
        return cipher.decrypt_and_verify(ciphertext, tag)
    except Exception as e:
        raise Exception("Decryption failed: " + str(e))

# Image Steganography Functions (working correctly)
def encode_image_steg(image_path, message, password, output_path, lsb_bits=2):
    try:
        img = Image.open(image_path)
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Encrypt the message
        encrypted_msg = encrypt_data(message.encode(), password)
        
        # Convert to binary
        binary_msg = ''.join(format(byte, '08b') for byte in encrypted_msg)
        binary_msg += '0' * 8  # Null terminator (8 zeros)
        
        pixels = np.array(img)
        height, width, _ = pixels.shape
        max_bits = height * width * 3 * int(lsb_bits)
        
        if len(binary_msg) > max_bits:
            return {'success': False, 'error': 'Message too large for this image'}
        
        # Encode message in LSB
        data_index = 0
        for row in range(height):
            for col in range(width):
                for color in range(3):
                    if data_index < len(binary_msg):
                        # Clear the specified number of LSB bits
                        mask = (255 << int(lsb_bits)) & 255
                        pixels[row, col, color] = pixels[row, col, color] & mask
                        
                        # Set the new LSB bits
                        bits_to_encode = binary_msg[data_index:data_index+int(lsb_bits)]
                        if len(bits_to_encode) < int(lsb_bits):
                            bits_to_encode = bits_to_encode.ljust(int(lsb_bits), '0')
                        pixels[row, col, color] |= int(bits_to_encode, 2)
                        data_index += int(lsb_bits)
        
        # Save the image
        encoded_img = Image.fromarray(pixels)
        encoded_img.save(output_path)
        return {'success': True, 'output_path': output_path}
    
    except Exception as e:
        return {'success': False, 'error': str(e)}

def decode_image_steg(image_path, password, lsb_bits=2):
    try:
        img = Image.open(image_path)
        pixels = np.array(img)
        height, width, _ = pixels.shape
        
        # Extract LSB from each pixel
        binary_data = ''
        for row in range(height):
            for col in range(width):
                for color in range(3):
                    # Extract the specified number of LSB bits
                    pixel_value = pixels[row, col, color]
                    bits = bin(pixel_value & ((1 << int(lsb_bits)) - 1))[2:].zfill(int(lsb_bits))
                    binary_data += bits
        
        # Find the end of the message (null terminator)
        null_index = binary_data.find('0' * 8)
        if null_index == -1:
            return {'success': False, 'error': 'No hidden message found'}
        
        binary_data = binary_data[:null_index]
        
        # Convert binary to bytes
        encrypted_data = bytearray()
        for i in range(0, len(binary_data), 8):
            byte = binary_data[i:i+8]
            if len(byte) == 8:
                encrypted_data.append(int(byte, 2))
        
        # Decrypt the message
        decrypted_data = decrypt_data(bytes(encrypted_data), password)
        return {'success': True, 'message': decrypted_data.decode()}
    
    except Exception as e:
        return {'success': False, 'error': str(e)}

# Audio Steganography Functions
def encode_audio_steg(audio_path, message, password, output_path, lsb_bits=2):
    try:
        # Read audio file
        with wave.open(audio_path, 'rb') as audio:
            params = audio.getparams()
            frames = audio.readframes(audio.getnframes())

        # Convert frames to bytearray for modification
        frame_bytes = bytearray(frames)

        # Encrypt the message
        encrypted_msg = encrypt_data(message.encode(), password)

        payload = len(encrypted_msg).to_bytes(4, 'big') + encrypted_msg
        binary_msg = ''.join(format(byte, '08b') for byte in payload)

        max_bits = len(frame_bytes) * int(lsb_bits)
        if len(binary_msg) > max_bits:
            return {'success': False, 'error': 'Message too large for this audio file'}

        # Encode message in LSB of audio frames
        data_index = 0
        for i in range(len(frame_bytes)):
            if data_index >= len(binary_msg):
                break

            # Clear the specified number of LSB bits
            mask = (255 << int(lsb_bits)) & 255
            frame_bytes[i] = frame_bytes[i] & mask

            # Set the new LSB bits
            bits_to_encode = binary_msg[data_index:data_index+int(lsb_bits)]
            if len(bits_to_encode) < int(lsb_bits):
                bits_to_encode = bits_to_encode.ljust(int(lsb_bits), '0')
            frame_bytes[i] |= int(bits_to_encode, 2)
            data_index += int(lsb_bits)

        # Save the encoded audio
        with wave.open(output_path, 'wb') as encoded_audio:
            encoded_audio.setparams(params)
            encoded_audio.writeframes(bytes(frame_bytes))

        return {'success': True, 'output_path': output_path}

    except Exception as e:
        return {'success': False, 'error': str(e)}

def decode_audio_steg(audio_path, password, lsb_bits=2):
    try:
        # Read audio file
        with wave.open(audio_path, 'rb') as audio:
            frames = audio.readframes(audio.getnframes())

        bits = []
        need_header_bits = 32  # 4 bytes
        header_bits_accumulated = 0
        # First, collect header (32 bits)
        for i in range(len(frames)):
            if header_bits_accumulated >= need_header_bits:
                break
            frame_byte = frames[i]
            lsb = frame_byte & ((1 << int(lsb_bits)) - 1)
            b = format(lsb, f'0{int(lsb_bits)}b')
            for ch in b:
                if header_bits_accumulated < need_header_bits:
                    bits.append(ch)
                    header_bits_accumulated += 1
                else:
                    break

        if len(bits) < 32:
            return {'success': False, 'error': 'No hidden message found (header missing)'}

        # Parse length
        header_bin = ''.join(bits[:32])
        payload_len = int(header_bin, 2)
        # Now collect payload_len bytes worth of bits
        payload_bits_needed = payload_len * 8
        payload_bits = []
        bits_collected = 0

        # Continue where we left off
        bit_cursor = 32  # bits used in bits list
        # Continue scanning bytes to collect payload bits
        # Start from the same frames index where header reading stopped
        # Calculate how many audio bytes we read to get header_bits_accumulated bits:
        bytes_used_for_header = (32 + int(lsb_bits) - 1) // int(lsb_bits)
        byte_index = bytes_used_for_header

        while byte_index < len(frames) and bits_collected < payload_bits_needed:
            frame_byte = frames[byte_index]
            lsb = frame_byte & ((1 << int(lsb_bits)) - 1)
            b = format(lsb, f'0{int(lsb_bits)}b')
            for ch in b:
                if bits_collected < payload_bits_needed:
                    payload_bits.append(ch)
                    bits_collected += 1
                else:
                    break
            byte_index += 1

        if bits_collected < payload_bits_needed:
            return {'success': False, 'error': 'Hidden message truncated (audio capacity too small)'}

        # Build encrypted bytes
        encrypted_data = bytearray()
        for i in range(0, len(payload_bits), 8):
            byte_bits = ''.join(payload_bits[i:i+8])
            if len(byte_bits) == 8:
                encrypted_data.append(int(byte_bits, 2))

        # Decrypt the message
        decrypted_data = decrypt_data(bytes(encrypted_data), password)
        return {'success': True, 'message': decrypted_data.decode()}

    except Exception as e:
        return {'success': False, 'error': str(e)}

# Video Steganography Functions
def encode_video_steg(video_path, message, password, output_path, lsb_bits=2):
    try:
        # Encrypt the message
        encrypted_msg = encrypt_data(message.encode(), password)

        payload = len(encrypted_msg).to_bytes(4, 'big') + encrypted_msg
        binary_msg = ''.join(format(byte, '08b') for byte in payload)

        # Open video
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {'success': False, 'error': 'Could not open video file'}

        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0

        # Capacity check (rough upper bound)
        max_bits = frame_count * width * height * 3 * int(lsb_bits)
        if frame_count > 0 and len(binary_msg) > max_bits:
            cap.release()
            return {'success': False, 'error': 'Message too large for this video'}

        base, _ext = os.path.splitext(output_path)
        # Prefer AVI with FFV1/HFYU/LAGS, fallback to MJPG
        candidates = [('FFV1', 'avi'), ('HFYU', 'avi'), ('LAGS', 'avi'), ('MJPG', 'avi')]
        out = None
        chosen_path = None
        for fourcc_name, ext in candidates:
            try_path = f"{base}.{ext}"
            fourcc = cv2.VideoWriter_fourcc(*fourcc_name)
            test_out = cv2.VideoWriter(try_path, fourcc, fps, (width, height))
            if test_out.isOpened():
                out = test_out
                chosen_path = try_path
                break

        if out is None:
            cap.release()
            return {'success': False, 'error': 'Failed to initialize video writer with available codecs'}

        message_index = 0
        total_bits = len(binary_msg)

        while cap.isOpened() and message_index < total_bits:
            ret, frame = cap.read()
            if not ret:
                break

            # Encode message in LSB of all 3 channels
            for row in range(height):
                for col in range(width):
                    for channel in range(3):
                        if message_index < total_bits:
                            mask = (255 << int(lsb_bits)) & 255
                            frame[row, col, channel] = frame[row, col, channel] & mask
                            bits_to_encode = binary_msg[message_index:message_index+int(lsb_bits)]
                            if len(bits_to_encode) < int(lsb_bits):
                                bits_to_encode = bits_to_encode.ljust(int(lsb_bits), '0')
                            frame[row, col, channel] |= int(bits_to_encode, 2)
                            message_index += int(lsb_bits)
                        else:
                            break
                    if message_index >= total_bits:
                        break
                if message_index >= total_bits:
                    break

            out.write(frame)

        cap.release()
        out.release()

        if message_index < total_bits:
            return {'success': False, 'error': 'Video ended before embedding was complete (message too large)'}

        # Return the actual chosen output path (may differ from provided extension)
        return {'success': True, 'output_path': chosen_path}

    except Exception as e:
        return {'success': False, 'error': str(e)}

def decode_video_steg(video_path, password, lsb_bits=2):
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {'success': False, 'error': 'Could not open video file'}

        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))

        # Helper to stream bits from frames
        def bit_stream():
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                for row in range(height):
                    for col in range(width):
                        for channel in range(3):
                            pixel_value = frame[row, col, channel]
                            bits = format(pixel_value & ((1 << int(lsb_bits)) - 1), f'0{int(lsb_bits)}b')
                            for b in bits:
                                yield b

        gen = bit_stream()

        # Read 32-bit header
        header_bits = []
        try:
            for _ in range(32):
                header_bits.append(next(gen))
        except StopIteration:
            cap.release()
            return {'success': False, 'error': 'No hidden message found (video too short for header)'}

        payload_len = int(''.join(header_bits), 2)
        payload_bits_needed = payload_len * 8

        payload_bits = []
        try:
            for _ in range(payload_bits_needed):
                payload_bits.append(next(gen))
        except StopIteration:
            cap.release()
            return {'success': False, 'error': 'Hidden message truncated (video capacity too small)'}

        cap.release()

        # Convert to bytes
        encrypted_data = bytearray()
        for i in range(0, len(payload_bits), 8):
            byte_bits = ''.join(payload_bits[i:i+8])
            if len(byte_bits) == 8:
                encrypted_data.append(int(byte_bits, 2))

        # Decrypt
        decrypted_data = decrypt_data(bytes(encrypted_data), password)
        return {'success': True, 'message': decrypted_data.decode()}

    except Exception as e:
        return {'success': False, 'error': str(e)}

# Text Steganography Functions (keep as is)
def encode_text_steg(cover_text, message, password, method='zero-width'):
    # ... (keep your existing text functions) ...
    pass

def decode_text_steg(encoded_text, password, method='auto'):
    # ... (keep your existing text functions) ...
    pass

# CLI Command Processing (keep as is)
def process_cli_command(command):
    # ... (keep your existing CLI processing) ...
    pass

# Flask Routes
@app.route('/')
def index():
    return render_template('index.html')

# Download endpoint
@app.route('/download/<path:filename>')
def download_file(filename):
    try:
        # Security check to prevent directory traversal
        if '..' in filename or filename.startswith('/'):
            return "Invalid filename", 400
            
        file_path = os.path.join(app.config['OUTPUT_FOLDER'], filename)
        if os.path.exists(file_path):
            return send_file(file_path, as_attachment=True, download_name=filename)
        else:
            return "File not found", 404
    except Exception as e:
        return str(e), 500

# Audio encode route
@app.route('/encode_audio', methods=['POST'])
def encode_audio():
    try:
        if 'audio' not in request.files:
            return jsonify({'success': False, 'error': 'No audio file provided'})
        
        audio_file = request.files['audio']
        message = request.form.get('message', '')
        password = request.form.get('password', '')
        lsb_bits = request.form.get('lsb_bits', '2')
        
        if not message:
            return jsonify({'success': False, 'error': 'No message provided'})
        
        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})
        
        # Save uploaded file
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], audio_file.filename)
        audio_file.save(input_path)
        
        # Set output path with proper extension
        output_filename = f"encoded_{audio_file.filename}"
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)
        
        # Encode the message
        result = encode_audio_steg(input_path, message, password, output_path, int(lsb_bits))
        
        # Clean up
        os.remove(input_path)
        
        if result['success']:
            return jsonify({
                'success': True,
                'output_path': output_path,
                'filename': output_filename
            })
        else:
            return jsonify({'success': False, 'error': result['error']})
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# Audio decode route
@app.route('/decode_audio', methods=['POST'])
def decode_audio():
    try:
        if 'audio' not in request.files:
            return jsonify({'success': False, 'error': 'No audio file provided'})
        
        audio_file = request.files['audio']
        password = request.form.get('password', '')
        lsb_bits = request.form.get('lsb_bits', '2')
        
        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})
        
        # Save uploaded file
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], audio_file.filename)
        audio_file.save(input_path)
        
        # Decode the message
        result = decode_audio_steg(input_path, password, int(lsb_bits))
        
        # Clean up
        os.remove(input_path)
        
        if result['success']:
            return jsonify({
                'success': True,
                'message': result['message']
            })
        else:
            return jsonify({'success': False, 'error': result['error']})
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# Video encode route
@app.route('/encode_video', methods=['POST'])
def encode_video():
    try:
        if 'video' not in request.files:
            return jsonify({'success': False, 'error': 'No video file provided'})

        video_file = request.files['video']
        message = request.form.get('message', '')
        password = request.form.get('password', '')
        lsb_bits = request.form.get('lsb_bits', '2')

        if not message:
            return jsonify({'success': False, 'error': 'No message provided'})

        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})

        # Save uploaded file
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], video_file.filename)
        video_file.save(input_path)

        output_filename = f"encoded_{os.path.splitext(video_file.filename)[0]}.avi"
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)

        # Encode the message
        result = encode_video_steg(input_path, message, password, output_path, int(lsb_bits))

        # Clean up
        os.remove(input_path)

        if result['success']:
            # If encoder chose a different path (e.g., codec fallback), reflect that
            actual_output_path = result.get('output_path', output_path)
            actual_filename = os.path.basename(actual_output_path)
            return jsonify({
                'success': True,
                'output_path': actual_output_path,
                'filename': actual_filename
            })
        else:
            return jsonify({'success': False, 'error': result['error']})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# Video decode route
@app.route('/decode_video', methods=['POST'])
def decode_video():
    try:
        if 'video' not in request.files:
            return jsonify({'success': False, 'error': 'No video file provided'})
        
        video_file = request.files['video']
        password = request.form.get('password', '')
        lsb_bits = request.form.get('lsb_bits', '2')
        
        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})
        
        # Save uploaded file
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], video_file.filename)
        video_file.save(input_path)
        
        # Decode the message
        result = decode_video_steg(input_path, password, int(lsb_bits))
        
        # Clean up
        os.remove(input_path)
        
        if result['success']:
            return jsonify({
                'success': True,
                'message': result['message']
            })
        else:
            return jsonify({'success': False, 'error': result['error']})
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# Keep your other routes (image, text, cli) as they are
# ... (your existing image, text, and cli routes) ...

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
