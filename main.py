import argparse
from stego.advanced_stego import encode_data_into_image, decode_data_from_image

def main():
    parser = argparse.ArgumentParser(description="Advanced Steganography Suite")
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    # Encode command
    encode_parser = subparsers.add_parser('encode', help='Encode data into image')
    encode_parser.add_argument('--image', required=True, help='Carrier image path')
    encode_parser.add_argument('--payload', required=True, help='Payload file path')
    encode_parser.add_argument('--output', required=True, help='Output image path')
    encode_parser.add_argument('--password', required=True, help='Encryption password')
    encode_parser.add_argument('--bits', type=int, default=1, help='LSB bits to use (1-4)')
    
    # Decode command
    decode_parser = subparsers.add_parser('decode', help='Decode data from image')
    decode_parser.add_argument('--image', required=True, help='Stego image path')
    decode_parser.add_argument('--password', required=True, help='Decryption password')
    decode_parser.add_argument('--output', help='Output file path')
    decode_parser.add_argument('--bits', type=int, default=1, help='LSB bits used (1-4)')
    
    args = parser.parse_args()
    
    if args.command == 'encode':
        with open(args.payload, 'rb') as f:
            payload_data = f.read()
        
        result = encode_data_into_image(
            args.image, payload_data, args.password,
            args.output, args.bits
        )
        
        if result['success']:
            print(f"Success: {result['message']}")
            print(f"Original size: {result['original_size']} bytes")
            print(f"Encoded size: {result['encoded_size']} bytes")
            print(f"Pixels used: {result['pixels_used']}")
        else:
            print(f"Error: {result['error']}")
    
    elif args.command == 'decode':
        result = decode_data_from_image(args.image, args.password, args.bits)
        
        if result['success']:
            if args.output:
                with open(args.output, 'wb') as f:
                    f.write(result['data'])
                print(f"Data decoded and saved to {args.output}")
            else:
                try:
                    print(f"Decoded data: {result['data'].decode('utf-8')}")
                except:
                    print(f"Binary data decoded ({len(result['data'])} bytes)")
        else:
            print(f"Error: {result['error']}")
    
    else:
        parser.print_help()

if __name__ == '__main__':
    main()
