#!/usr/bin/env python3
"""Génération d'un partner token Tesla Fleet API."""

import os
from pathlib import Path
import httpx

# Load .env
for line in Path('.env').read_text().splitlines():
    if line.strip() and not line.startswith('#') and '=' in line:
        key, value = line.split('=', 1)
        os.environ[key.strip()] = value.strip().strip('"').strip("'")

client_id = os.getenv("TESLA_CLIENT_ID")
client_secret = os.getenv("TESLA_CLIENT_SECRET")

print("=" * 60)
print("🔑 GÉNÉRATION PARTNER TOKEN")
print("=" * 60 + "\n")

# Try client_credentials grant
auth_url = "https://fleet-auth.prd.vn.cloud.tesla.com/oauth2/v3/token"

print(f"📋 Endpoint: {auth_url}\n")
print("🔐 Tentative avec grant_type=client_credentials...\n")

try:
    client = httpx.Client(timeout=30.0)
    
    response = client.post(
        auth_url,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "openid vehicle_device_data vehicle_cmds vehicle_charging_cmds"
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    
    print(f"📊 Status Code: {response.status_code}\n")
    print(f"📄 Response:\n{response.text}\n")
    
    if response.status_code == 200:
        token_data = response.json()
        print("✅ Partner token obtenu avec succès!")
        print(f"\nAccess Token: {token_data.get('access_token', 'N/A')[:50]}...")
        print(f"Expires in: {token_data.get('expires_in', 'N/A')} seconds")
    else:
        print("❌ Échec de la génération du partner token")
        
except Exception as e:
    print(f"❌ Erreur: {e}")

print("\n" + "=" * 60)
