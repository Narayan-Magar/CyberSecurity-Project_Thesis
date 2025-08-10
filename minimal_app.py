#!/usr/bin/env python3
"""
Minimal Flask app to test basic functionality
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import sys
import os

# Add current directory to path
sys.path.insert(0, '.')

app = Flask(__name__)
CORS(app)

@app.route('/')
def home():
    return jsonify({'message': 'Blockchain Evidence Storage System is running!'})

@app.route('/api/health')
def health():
    return jsonify({
        'status': 'healthy',
        'message': 'System is operational'
    })

@app.route('/api/test')
def test():
    return jsonify({'test': 'success'})

if __name__ == '__main__':
    print("🚀 Starting minimal Flask app...")
    print("📍 Server will be available at: http://localhost:5000")
    print("🔧 Test endpoints:")
    print("   - GET /")
    print("   - GET /api/health")
    print("   - GET /api/test")
    print("="*50)
    
    app.run(debug=True, host='0.0.0.0', port=5000) 