#!/usr/bin/env python3
"""
Advanced Steganography Suite - Complete Web Application
Supporting Image, Audio, Video, and Text Steganography
"""
import os
import sys
import tempfile
import base64
import io
from flask import Flask, render_template, request, jsonify, send_file, session
from flask_cors import CORS
import numpy as np
from PIL import Image
import wave
import cv2
from stegano import lsb
import zlib
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# Initialize Flask app
app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Change this in production
CORS(app)

# Configuration
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Encryption functions
def derive_key(password, salt=None):
    """Derive a key from a password using PBKDF2"""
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

def encrypt_message(message, password):
    """Encrypt a message using Fernet symmetric encryption"""
    key, salt = derive_key(password)
    f = Fernet(key)
    encrypted = f.encrypt(message.encode())
    return base64.b64encode(salt + encrypted).decode()

def decrypt_message(encrypted_message, password):
    """Decrypt a message using Fernet symmetric encryption"""
    try:
        data = base64.b64decode(encrypted_message.encode())
        salt, encrypted = data[:16], data[16:]
        key, _ = derive_key(password, salt)
        f = Fernet(key)
        decrypted = f.decrypt(encrypted)
        return decrypted.decode()
    except:
        return None

# Image Steganography Functions
def image_encode(input_path, message, password, output_path):
    """Encode a message into an image"""
    try:
        # Encrypt the message
        encrypted_msg = encrypt_message(message, password)
        
        # Use stegano library for LSB steganography
        secret = lsb.hide(input_path, encrypted_msg)
        secret.save(output_path)
        
        return True, "Message encoded successfully"
    except Exception as e:
        return False, f"Error encoding image: {str(e)}"

def image_decode(input_path, password):
    """Decode a message from an image"""
    try:
        # Extract the encrypted message
        encrypted_msg = lsb.reveal(input_path)
        
        if not encrypted_msg:
            return False, "No hidden message found"
        
        # Decrypt the message
        decrypted_msg = decrypt_message(encrypted_msg, password)
        
        if decrypted_msg is None:
            return False, "Incorrect password or corrupted message"
            
        return True, decrypted_msg
    except Exception as e:
        return False, f"Error decoding image: {str(e)}"

# Audio Steganography Functions
def audio_encode(input_path, message, password, output_path):
    """Encode a message into an audio file using LSB steganography"""
    try:
        # Encrypt the message
        encrypted_msg = encrypt_message(message, password)
        binary_msg = ''.join(format(ord(i), '08b') for i in encrypted_msg)
        binary_msg += '00000000'  # Null terminator
        
        # Read the audio file
        audio = wave.open(input_path, 'rb')
        params = audio.getparams()
        frames = audio.readframes(audio.getnframes())
        audio.close()
        
        # Check if message fits
        if len(binary_msg) > len(frames) * 8:
            return False, "Message is too long for this audio file"
        
        # Convert frames to bytearray for modification
        frame_bytes = bytearray(frames)
        
        # Encode message in LSB of audio frames
        for i in range(len(binary_msg)):
            bit = binary_msg[i]
            frame_bytes[i] = (frame_bytes[i] & 254) | int(bit)
        
        # Save the encoded audio
        with wave.open(output_path, 'wb') as encoded_audio:
            encoded_audio.setparams(params)
            encoded_audio.writeframes(bytes(frame_bytes))
        
        return True, "Message encoded successfully"
    except Exception as e:
        return False, f"Error encoding audio: {str(e)}"

def audio_decode(input_path, password):
    """Decode a message from an audio file"""
    try:
        # Read the audio file
        audio = wave.open(input_path, 'rb')
        frames = audio.readframes(audio.getnframes())
        audio.close()
        
        # Extract LSB from each frame
        binary_data = ''
        for i in range(len(frames)):
            binary_data += str(frames[i] & 1)
            
            # Check for null terminator (8 consecutive zeros)
            if len(binary_data) % 8 == 0:
                if binary_data[-8:] == '00000000':
                    break
        
        # Convert binary to text
        encrypted_msg = ''
        for i in range(0, len(binary_data)-8, 8):
            byte = binary_data[i:i+8]
            encrypted_msg += chr(int(byte, 2))
        
        # Decrypt the message
        decrypted_msg = decrypt_message(encrypted_msg, password)
        
        if decrypted_msg is None:
            return False, "Incorrect password or corrupted message"
            
        return True, decrypted_msg
    except Exception as e:
        return False, f"Error decoding audio: {str(e)}"

# Video Steganography Functions
def video_encode(input_path, message, password, output_path):
    """Encode a message into a video file using LSB steganography"""
    try:
        # Encrypt the message
        encrypted_msg = encrypt_message(message, password)
        binary_msg = ''.join(format(ord(i), '08b') for i in encrypted_msg)
        binary_msg += '00000000'  # Null terminator
        
        # Open the video file
        cap = cv2.VideoCapture(input_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fourcc = cv2.VideoWriter_fourcc(*'XVID')
        
        # Create output video writer
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        message_index = 0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # Check if message fits
        max_message_size = total_frames * width * height * 3  # 3 channels
        if len(binary_msg) > max_message_size:
            cap.release()
            out.release()
            return False, "Message is too long for this video file"
        
        # Encode message in video frames
        while cap.isOpened() and message_index < len(binary_msg):
            ret, frame = cap.read()
            if not ret:
                break
            
            # Encode message in LSB of blue channel
            for row in range(height):
                for col in range(width):
                    if message_index < len(binary_msg):
                        bit = binary_msg[message_index]
                        frame[row, col, 0] = (frame[row, col, 0] & 254) | int(bit)
                        message_index += 1
                    else:
                        break
                if message_index >= len(binary_msg):
                    break
            
            out.write(frame)
        
        cap.release()
        out.release()
        
        return True, "Message encoded successfully"
    except Exception as e:
        return False, f"Error encoding video: {str(e)}"

def video_decode(input_path, password):
    """Decode a message from a video file"""
    try:
        # Open the video file
        cap = cv2.VideoCapture(input_path)
        binary_data = ''
        message_found = False
        
        # Extract LSB from video frames
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            # Extract LSB from blue channel
            height, width = frame.shape[:2]
            for row in range(height):
                for col in range(width):
                    binary_data += str(frame[row, col, 0] & 1)
                    
                    # Check for null terminator (8 consecutive zeros)
                    if len(binary_data) % 8 == 0:
                        if binary_data[-8:] == '00000000':
                            message_found = True
                            break
                if message_found:
                    break
            if message_found:
                break
        
        cap.release()
        
        # Convert binary to text
        encrypted_msg = ''
        for i in range(0, len(binary_data)-8, 8):
            byte = binary_data[i:i+8]
            encrypted_msg += chr(int(byte, 2))
        
        # Decrypt the message
        decrypted_msg = decrypt_message(encrypted_msg, password)
        
        if decrypted_msg is None:
            return False, "Incorrect password or corrupted message"
            
        return True, decrypted_msg
    except Exception as e:
        return False, f"Error decoding video: {str(e)}"

# Text Steganography Functions
def text_encode(cover_text, message, password):
    """Encode a message into text using zero-width characters"""
    try:
        # Encrypt the message
        encrypted_msg = encrypt_message(message, password)
        
        # Convert message to binary
        binary_msg = ''.join(format(ord(i), '08b') for i in encrypted_msg)
        
        # Encode binary message using zero-width characters
        zero_width_space = '\u200B'
        zero_width_joiner = '\u200D'
        zero_width_non_joiner = '\u200C'
        
        encoded_message = ''
        for bit in binary_msg:
            if bit == '0':
                encoded_message += zero_width_space
            else:
                encoded_message += zero_width_joiner
        
        # Insert encoded message into cover text
        result_text = cover_text + zero_width_non_joiner + encoded_message + zero_width_non_joiner
        
        return True, result_text
    except Exception as e:
        return False, f"Error encoding text: {str(e)}"

def text_decode(encoded_text, password):
    """Decode a message from text"""
    try:
        # Decode zero-width characters
        zero_width_space = '\u200B'
        zero_width_joiner = '\u200D'
        zero_width_non_joiner = '\u200C'
        
        # Find the encoded message between non-joiners
        parts = encoded_text.split(zero_width_non_joiner)
        if len(parts) < 3:
            return False, "No hidden message found in the text"
        
        encoded_message = parts[1]
        
        # Convert zero-width characters back to binary
        binary_data = ''
        for char in encoded_message:
            if char == zero_width_space:
                binary_data += '0'
            elif char == zero_width_joiner:
                binary_data += '1'
        
        # Convert binary to text
        encrypted_msg = ''
        for i in range(0, len(binary_data), 8):
            byte = binary_data[i:i+8]
            if len(byte) == 8:
                encrypted_msg += chr(int(byte, 2))
        
        # Decrypt the message
        decrypted_msg = decrypt_message(encrypted_msg, password)
        
        if decrypted_msg is None:
            return False, "Incorrect password or corrupted message"
            
        return True, decrypted_msg
    except Exception as e:
        return False, f"Error decoding text: {str(e)}"

# Flask Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/encode/image', methods=['POST'])
def encode_image():
    try:
        if 'image' not in request.files:
            return jsonify({'success': False, 'error': 'No image file provided'})
        
        image_file = request.files['image']
        message = request.form.get('message', '')
        password = request.form.get('password', '')
        
        if not message:
            return jsonify({'success': False, 'error': 'No message provided'})
        
        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})
        
        # Save uploaded file
        filename = f"image_{os.urandom(8).hex()}.png"
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        image_file.save(input_path)
        
        # Create output path
        output_filename = f"encoded_{filename}"
        output_path = os.path.join(OUTPUT_FOLDER, output_filename)
        
        # Encode the message
        success, result = image_encode(input_path, message, password, output_path)
        
        # Clean up uploaded file
        os.remove(input_path)
        
        if success:
            return jsonify({
                'success': True,
                'message': result,
                'download_url': f'/download/{output_filename}'
            })
        else:
            # Clean up output file if encoding failed
            if os.path.exists(output_path):
                os.remove(output_path)
            return jsonify({'success': False, 'error': result})
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/decode/image', methods=['POST'])
def decode_image():
    try:
        if 'image' not in request.files:
            return jsonify({'success': False, 'error': 'No image file provided'})
        
        image_file = request.files['image']
        password = request.form.get('password', '')
        
        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})
        
        # Save uploaded file
        filename = f"image_{os.urandom(8).hex()}.png"
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        image_file.save(input_path)
        
        # Decode the message
        success, result = image_decode(input_path, password)
        
        # Clean up uploaded file
        os.remove(input_path)
        
        if success:
            return jsonify({'success': True, 'message': result})
        else:
            return jsonify({'success': False, 'error': result})
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/encode/audio', methods=['POST'])
def encode_audio():
    try:
        if 'audio' not in request.files:
            return jsonify({'success': False, 'error': 'No audio file provided'})
        
        audio_file = request.files['audio']
        message = request.form.get('message', '')
        password = request.form.get('password', '')
        
        if not message:
            return jsonify({'success': False, 'error': 'No message provided'})
        
        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})
        
        # Save uploaded file
        filename = f"audio_{os.urandom(8).hex()}.wav"
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        audio_file.save(input_path)
        
        # Create output path
        output_filename = f"encoded_{filename}"
        output_path = os.path.join(OUTPUT_FOLDER, output_filename)
        
        # Encode the message
        success, result = audio_encode(input_path, message, password, output_path)
        
        # Clean up uploaded file
        os.remove(input_path)
        
        if success:
            return jsonify({
                'success': True,
                'message': result,
                'download_url': f'/download/{output_filename}'
            })
        else:
            # Clean up output file if encoding failed
            if os.path.exists(output_path):
                os.remove(output_path)
            return jsonify({'success': False, 'error': result})
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/decode/audio', methods=['POST'])
def decode_audio():
    try:
        if 'audio' not in request.files:
            return jsonify({'success': False, 'error': 'No audio file provided'})
        
        audio_file = request.files['audio']
        password = request.form.get('password', '')
        
        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})
        
        # Save uploaded file
        filename = f"audio_{os.urandom(8).hex()}.wav"
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        audio_file.save(input_path)
        
        # Decode the message
        success, result = audio_decode(input_path, password)
        
        # Clean up uploaded file
        os.remove(input_path)
        
        if success:
            return jsonify({'success': True, 'message': result})
        else:
            return jsonify({'success': False, 'error': result})
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/encode/video', methods=['POST'])
def encode_video():
    try:
        if 'video' not in request.files:
            return jsonify({'success': False, 'error': 'No video file provided'})
        
        video_file = request.files['video']
        message = request.form.get('message', '')
        password = request.form.get('password', '')
        
        if not message:
            return jsonify({'success': False, 'error': 'No message provided'})
        
        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})
        
        # Save uploaded file
        filename = f"video_{os.urandom(8).hex()}.mp4"
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        video_file.save(input_path)
        
        # Create output path
        output_filename = f"encoded_{filename}"
        output_path = os.path.join(OUTPUT_FOLDER, output_filename)
        
        # Encode the message
        success, result = video_encode(input_path, message, password, output_path)
        
        # Clean up uploaded file
        os.remove(input_path)
        
        if success:
            return jsonify({
                'success': True,
                'message': result,
                'download_url': f'/download/{output_filename}'
            })
        else:
            # Clean up output file if encoding failed
            if os.path.exists(output_path):
                os.remove(output_path)
            return jsonify({'success': False, 'error': result})
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/decode/video', methods=['POST'])
def decode_video():
    try:
        if 'video' not in request.files:
            return jsonify({'success': False, 'error': 'No video file provided'})
        
        video_file = request.files['video']
        password = request.form.get('password', '')
        
        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})
        
        # Save uploaded file
        filename = f"video_{os.urandom(8).hex()}.mp4"
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        video_file.save(input_path)
        
        # Decode the message
        success, result = video_decode(input_path, password)
        
        # Clean up uploaded file
        os.remove(input_path)
        
        if success:
            return jsonify({'success': True, 'message': result})
        else:
            return jsonify({'success': False, 'error': result})
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/encode/text', methods=['POST'])
def encode_text():
    try:
        cover_text = request.form.get('cover_text', '')
        message = request.form.get('message', '')
        password = request.form.get('password', '')
        
        if not cover_text:
            return jsonify({'success': False, 'error': 'No cover text provided'})
        
        if not message:
            return jsonify({'success': False, 'error': 'No message provided'})
        
        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})
        
        # Encode the message
        success, result = text_encode(cover_text, message, password)
        
        if success:
            return jsonify({'success': True, 'encoded_text': result})
        else:
            return jsonify({'success': False, 'error': result})
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/decode/text', methods=['POST'])
def decode_text():
    try:
        encoded_text = request.form.get('encoded_text', '')
        password = request.form.get('password', '')
        
        if not encoded_text:
            return jsonify({'success': False, 'error': 'No encoded text provided'})
        
        if not password:
            return jsonify({'success': False, 'error': 'No password provided'})
        
        # Decode the message
        success, result = text_decode(encoded_text, password)
        
        if success:
            return jsonify({'success': True, 'message': result})
        else:
            return jsonify({'success': False, 'error': result})
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/download/<filename>')
def download_file(filename):
    try:
        file_path = os.path.join(OUTPUT_FOLDER, filename)
        if os.path.exists(file_path):
            return send_file(file_path, as_attachment=True)
        else:
            return jsonify({'success': False, 'error': 'File not found'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
