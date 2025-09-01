from flask import Flask, jsonify, request, send_file
import os
import tempfile
from io import BytesIO
import wave
import numpy as np

app = Flask(__name__)

@app.route('/api/audio/test', methods=['GET'])
def audio_test():
    return jsonify({
        "status": "success", 
        "message": "Audio test server is running",
        "endpoints": {
            "test": "GET /api/audio/test",
            "process": "POST /api/audio/process",
            "health": "GET /api/health",
            "generate_test_audio": "GET /api/audio/generate_test"
        }
    })

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({"status": "healthy", "service": "audio_steganography"})

@app.route('/api/audio/generate_test', methods=['GET'])
def generate_test_audio():
    try:
        sample_rate = 44100
        duration = 3.0
        t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
        audio_data = np.sin(2 * np.pi * 440 * t) * 0.5
        
        audio_data = (audio_data * 32767).astype(np.int16)
        
        audio_buffer = BytesIO()
        with wave.open(audio_buffer, 'wb') as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(audio_data.tobytes())
        
        audio_buffer.seek(0)
        
        return send_file(
            audio_buffer,
            mimetype='audio/wav',
            as_attachment=True,
            download_name='test_audio.wav'
        )
    
    except Exception as e:
        return jsonify({"error": f"Error generating audio: {str(e)}"}), 500

@app.route('/api/audio/process', methods=['POST'])
def process_audio():
    try:
        if 'audio' not in request.files:
            return jsonify({"error": "No audio file provided"}), 400
        
        audio_file = request.files['audio']
        
        if audio_file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        if not audio_file.filename.lower().endswith('.wav'):
            return jsonify({"error": "Only WAV files are supported"}), 400
        
        audio_data = audio_file.read()
        
        try:
            with wave.open(BytesIO(audio_data), 'rb') as wav:
                channels = wav.getnchannels()
                sample_width = wav.getsampwidth()
                frame_rate = wav.getframerate()
                frames = wav.getnframes()
                duration = frames / frame_rate
        except wave.Error:
            return jsonify({"error": "Invalid WAV file"}), 400
        
        return jsonify({
            "status": "success",
            "filename": audio_file.filename,
            "file_size_bytes": len(audio_data),
            "audio_properties": {
                "channels": channels,
                "sample_width_bytes": sample_width,
                "sample_rate_hz": frame_rate,
                "total_frames": frames,
                "duration_seconds": round(duration, 2)
            },
            "message": "Audio file received and validated successfully"
        })
    
    except Exception as e:
        return jsonify({"error": f"Processing error: {str(e)}"}), 500

@app.route('/api/audio/encode', methods=['POST'])
def encode_message():
    try:
        if 'audio' not in request.files or 'message' not in request.form:
            return jsonify({"error": "Audio file and message required"}), 400
        
        audio_file = request.files['audio']
        message = request.form['message']
        
        return jsonify({
            "status": "success", 
            "message": "Encoding not implemented yet",
            "original_message": message,
            "note": "Integrate your audio steganography encoding logic here"
        })
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/audio/decode', methods=['POST'])
def decode_message():
    try:
        if 'audio' not in request.files:
            return jsonify({"error": "Audio file required"}), 400
        
        audio_file = request.files['audio']
        
        return jsonify({
            "status": "success", 
            "message": "Decoding not implemented yet",
            "decoded_message": "Sample decoded message (placeholder)",
            "note": "Integrate your audio steganography decoding logic here"
        })
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/audio/info', methods=['GET'])
def audio_info():
    return jsonify({
        "server": "Audio Steganography Test Server",
        "version": "1.0.0",
        "supported_formats": ["WAV"],
        "max_file_size": "10MB",
        "endpoints": {
            "GET /api/audio/test": "Test server connection",
            "GET /api/health": "Server health check",
            "GET /api/audio/generate_test": "Download test audio file",
            "POST /api/audio/process": "Process audio file",
            "POST /api/audio/encode": "Encode message in audio",
            "POST /api/audio/decode": "Decode message from audio",
            "GET /api/audio/info": "This information"
        }
    })

if __name__ == '__main__':
    print("=" * 50)
    print("Starting Audio Test Server")
    print("Server: http://localhost:5001")
    print("=" * 50)
    print("Available Endpoints:")
    print("  GET  /api/audio/test          - Test connection")
    print("  GET  /api/health              - Health check")
    print("  GET  /api/audio/generate_test - Download test audio")
    print("  POST /api/audio/process       - Process audio file")
    print("  POST /api/audio/encode        - Encode message")
    print("  POST /api/audio/decode        - Decode message")
    print("  GET  /api/audio/info          - Server information")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5001, debug=True)
