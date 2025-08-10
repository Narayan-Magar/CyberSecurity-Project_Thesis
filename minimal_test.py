#!/usr/bin/env python3
"""
Minimal test version of the backend to debug issues
"""

from flask import Flask, jsonify
import sys
import os

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

app = Flask(__name__)

@app.route('/api/health', methods=['GET'])
def health_check():
    """Simple health check"""
    return jsonify({
        'status': 'healthy',
        'message': 'Minimal backend is running'
    })

@app.route('/', methods=['GET'])
def root():
    """Root endpoint"""
    return jsonify({
        'message': 'Blockchain Evidence Storage System - Minimal Backend',
        'status': 'running'
    })

if __name__ == '__main__':
    print("Starting minimal backend...")
    app.run(host='0.0.0.0', port=5000, debug=True) 