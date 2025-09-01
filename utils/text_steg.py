def encode_text(cover_text, message):
    """
    Encode a message into text
    Replace this with your actual implementation
    """
    # Your text encoding implementation here
    encoded_text = cover_text + " [ENCODED: " + message + "]"
    return encoded_text

def decode_text(encoded_text):
    """
    Decode a message from text
    Replace this with your actual implementation
    """
    # Your text decoding implementation here
    if "[ENCODED:" in encoded_text:
        start = encoded_text.find("[ENCODED:") + 9
        end = encoded_text.find("]", start)
        message = encoded_text[start:end].strip()
        return message
    return "No hidden message found"
