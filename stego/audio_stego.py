import wave
import numpy as np
import struct
from scipy import signal
import tempfile
import os

def embed_lsb_audio(audio_path: str, data: bytes, output_path: str, lsb_bits: int = 1) -> dict:
    """
    Embed data into audio file using LSB steganography.
    Supports 16-bit PCM WAV files.
    """
    try:
        with wave.open(audio_path, 'rb') as audio:
            params = audio.getparams()
            n_channels, sampwidth, framerate, n_frames, comptype, compname = params
            
            if sampwidth != 2:  # 16-bit PCM
                raise ValueError("Only 16-bit PCM WAV files are supported")
            
            # Read audio data
            frames = audio.readframes(n_frames)
            audio_data = np.frombuffer(frames, dtype=np.int16)
            
            # Calculate capacity
            total_samples = len(audio_data)
            capacity = (total_samples * lsb_bits) // 8
            
            # Check if data fits
            data_with_header = struct.pack('>I', len(data)) + data
            if len(data_with_header) > capacity:
                raise ValueError(f"Data too large for audio. Capacity: {capacity} bytes, Required: {len(data_with_header)} bytes")
            
            # Convert data to bits
            data_bits = ''.join(format(byte, '08b') for byte in data_with_header)
            data_index = 0
            
            # Embed data using LSB
            for i in range(total_samples):
                if data_index >= len(data_bits):
                    break
                
                # Get current sample
                sample = audio_data[i]
                
                # Extract the bits we want to replace
                current_bits = format(sample & ((1 << lsb_bits) - 1), f'0{lsb_bits}b')
                
                # Replace LSB bits with data bits
                if data_index + lsb_bits <= len(data_bits):
                    new_bits = data_bits[data_index:data_index + lsb_bits]
                    data_index += lsb_bits
                else:
                    # Pad with zeros if needed
                    new_bits = data_bits[data_index:].ljust(lsb_bits, '0')
                    data_index = len(data_bits)
                
                # Clear LSB bits and set new bits
                sample_cleared = sample & ~((1 << lsb_bits) - 1)
                new_sample = sample_cleared | int(new_bits, 2)
                audio_data[i] = new_sample
            
            # Write modified audio
            with wave.open(output_path, 'wb') as output:
                output.setparams(params)
                output.writeframes(audio_data.tobytes())
            
            return {
                'success': True,
                'original_size': n_frames,
                'modified_samples': data_index // lsb_bits,
                'capacity_used': len(data_with_header),
                'total_capacity': capacity
            }
            
    except Exception as e:
        return {'success': False, 'error': str(e)}

def extract_lsb_audio(audio_path: str, lsb_bits: int = 1) -> bytes:
    """
    Extract data from audio file using LSB steganography.
    """
    try:
        with wave.open(audio_path, 'rb') as audio:
            params = audio.getparams()
            n_frames = params[3]
            
            # Read audio data
            frames = audio.readframes(n_frames)
            audio_data = np.frombuffer(frames, dtype=np.int16)
            
            extracted_bits = []
            data_length = None
            extracted_data = b''
            
            for sample in audio_data:
                # Extract LSB bits
                lsb_value = sample & ((1 << lsb_bits) - 1)
                bits = format(lsb_value, f'0{lsb_bits}b')
                extracted_bits.extend(list(bits))
                
                # Process when we have enough bits for bytes
                while len(extracted_bits) >= 8:
                    byte_bits = ''.join(extracted_bits[:8])
                    extracted_bits = extracted_bits[8:]
                    
                    byte_value = int(byte_bits, 2)
                    extracted_data += bytes([byte_value])
                    
                    # Check for length header
                    if len(extracted_data) == 4 and data_length is None:
                        data_length = struct.unpack('>I', extracted_data)[0]
                        extracted_data = b''  # Reset for payload
                    
                    # Check if we have the full payload
                    if data_length is not None and len(extracted_data) == data_length:
                        return extracted_data
            
            return extracted_data if data_length is not None else None
            
    except Exception as e:
        raise ValueError(f"Extraction failed: {str(e)}")

def calculate_audio_capacity(audio_path: str, lsb_bits: int = 1) -> dict:
    """
    Calculate hiding capacity of an audio file.
    """
    try:
        with wave.open(audio_path, 'rb') as audio:
            params = audio.getparams()
            n_channels, sampwidth, framerate, n_frames, comptype, compname = params
            
            if sampwidth != 2:
                raise ValueError("Only 16-bit PCM WAV files are supported")
            
            total_samples = n_frames * n_channels
            total_bits = total_samples * lsb_bits
            usable_bits = total_bits - 32  # Reserve 32 bits for length header
            
            return {
                'success': True,
                'channels': n_channels,
                'sample_width': sampwidth,
                'sample_rate': framerate,
                'total_frames': n_frames,
                'total_samples': total_samples,
                'lsb_bits': lsb_bits,
                'total_bits': total_bits,
                'usable_bits': usable_bits,
                'capacity_bytes': usable_bits // 8,
                'duration_seconds': n_frames / framerate,
                'bitrate_kbps': (framerate * sampwidth * n_channels * 8) / 1000
            }
            
    except Exception as e:
        return {'success': False, 'error': str(e)}

def analyze_audio_security(audio_path: str) -> dict:
    """
    Analyze audio file for steganography detection.
    """
    try:
        with wave.open(audio_path, 'rb') as audio:
            params = audio.getparams()
            frames = audio.readframes(params[3])
            audio_data = np.frombuffer(frames, dtype=np.int16)
            
            # Analyze LSB distribution
            lsb = audio_data & 1
            lsb_entropy = calculate_entropy(lsb)
            
            # Analyze statistical properties
            mean = np.mean(audio_data)
            std_dev = np.std(audio_data)
            
            security_score = max(0, min(1 - lsb_entropy, 1.0))
            
            return {
                'success': True,
                'security_score': security_score,
                'lsb_entropy': lsb_entropy,
                'mean_amplitude': mean,
                'std_dev_amplitude': std_dev,
                'security_level': 'High' if security_score > 0.7 else 'Medium' if security_score > 0.4 else 'Low'
            }
            
    except Exception as e:
        return {'success': False, 'error': str(e)}

def calculate_entropy(data):
    """Calculate entropy of data."""
    value, counts = np.unique(data, return_counts=True)
    probs = counts / len(data)
    return -np.sum(probs * np.log2(probs))

def record_audio(duration: int = 5, sample_rate: int = 44100, channels: int = 1) -> str:
    """
    Record audio from microphone.
    Returns path to temporary WAV file.
    """
    try:
        import pyaudio
        import wave
        
        chunk = 1024
        format = pyaudio.paInt16
        
        p = pyaudio.PyAudio()
        
        stream = p.open(format=format,
                        channels=channels,
                        rate=sample_rate,
                        input=True,
                        frames_per_buffer=chunk)
        
        print("Recording...")
        frames = []
        
        for i in range(0, int(sample_rate / chunk * duration)):
            data = stream.read(chunk)
            frames.append(data)
        
        print("Finished recording.")
        
        stream.stop_stream()
        stream.close()
        p.terminate()
        
        # Save to temporary file
        temp_file = tempfile.mktemp(suffix='.wav')
        
        with wave.open(temp_file, 'wb') as wf:
            wf.setnchannels(channels)
            wf.setsampwidth(p.get_sample_size(format))
            wf.setframerate(sample_rate)
            wf.writeframes(b''.join(frames))
        
        return temp_file
        
    except ImportError:
        raise ImportError("PyAudio is required for audio recording. Install it with: pip install pyaudio")
    except Exception as e:
        raise ValueError(f"Recording failed: {str(e)}")
