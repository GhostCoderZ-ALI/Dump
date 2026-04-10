# extract_api.py
import re
import json
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS
from urllib.parse import urlparse, parse_qs

app = Flask(__name__)
CORS(app)

def extract_stripe_data(checkout_url):
    result = {"success": False, "pk": None, "cs": None, "amount_cents": None}
    try:
        # 1. Get CS from URL
        cs_match = re.search(r'(cs_(live|test)_[a-zA-Z0-9_]+)', checkout_url)
        if cs_match:
            result["cs"] = cs_match.group(1)
        else:
            parsed = urlparse(checkout_url)
            qs = parse_qs(parsed.query)
            if 'checkout_session_id' in qs:
                result["cs"] = qs['checkout_session_id'][0]
        if not result["cs"]:
            return result

        # 2. Fetch page
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        resp = requests.get(checkout_url, headers=headers, timeout=15)
        if resp.status_code != 200:
            return result
        html = resp.text

        # 3. Extract PK
        pk_patterns = [
            r'pk_(live|test)_[a-zA-Z0-9_]{80,150}',
            r'publishableKey["\']?\s*:\s*["\'](pk_(live|test)_[a-zA-Z0-9_]+)',
            r'key=["\'](pk_(live|test)_[a-zA-Z0-9_]+)',
            r'stripe\.publishableKey\s*=\s*["\']([^"\']+)'
        ]
        for pat in pk_patterns:
            match = re.search(pat, html)
            if match:
                result["pk"] = match.group(0) if len(match.groups()) == 0 else match.group(1)
                break

        # 4. Extract amount (cents)
        amount_patterns = [
            r'"amount":\s*(\d+)',
            r'"total":\s*(\d+)',
            r'data-amount="(\d+)"',
            r'Amount.*?(\d+(?:\.\d{2})?)'
        ]
        for pat in amount_patterns:
            match = re.search(pat, html)
            if match:
                val = match.group(1)
                if '.' in val:
                    val = str(int(float(val) * 100))
                if val.isdigit():
                    result["amount_cents"] = int(val)
                    break

        if result["pk"] and result["cs"]:
            result["success"] = True
    except Exception as e:
        result["error"] = str(e)
    return result

@app.route('/extract', methods=['GET'])
def extract():
    url = request.args.get('url')
    if not url:
        return jsonify({"success": False, "error": "Missing url parameter"}), 400
    data = extract_stripe_data(url)
    return jsonify(data)

@app.route('/health', methods=['GET'])
def health():
    return "OK", 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)