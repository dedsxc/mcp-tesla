#!/usr/bin/env python3
"""Génération des clés virtuelles Tesla Fleet API."""

from pathlib import Path
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend

print("=" * 60)
print("🔐 GÉNÉRATION CLÉS VIRTUELLES TESLA")
print("=" * 60 + "\n")

# Create directories
keys_dir = Path.home() / ".tesla" / "keys"
keys_dir.mkdir(parents=True, exist_ok=True)

wellknown_dir = Path("public") / ".well-known" / "appspecific"
wellknown_dir.mkdir(parents=True, exist_ok=True)

print("📁 Création des répertoires...")
print(f"   - Keys: {keys_dir}")
print(f"   - Public: {wellknown_dir}\n")

# Generate EC private key (NIST P-256 / secp256r1)
print("🔑 Génération de la paire de clés EC (NIST P-256)...\n")

private_key = ec.generate_private_key(ec.SECP256R1(), default_backend())

# Save private key
private_key_path = keys_dir / "private-key.pem"
private_key_pem = private_key.private_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PrivateFormat.TraditionalOpenSSL,
    encryption_algorithm=serialization.NoEncryption()
)
private_key_path.write_bytes(private_key_pem)
print(f"✅ Clé privée sauvegardée: {private_key_path}")

# Extract and save public key
public_key = private_key.public_key()
public_key_pem = public_key.public_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PublicFormat.SubjectPublicKeyInfo
)

# Save to keys directory
public_key_path = keys_dir / "public-key.pem"
public_key_path.write_bytes(public_key_pem)
print(f"✅ Clé publique sauvegardée: {public_key_path}")

# Save to public directory for hosting
public_hosted_path = wellknown_dir / "com.tesla.3p.public-key.pem"
public_hosted_path.write_bytes(public_key_pem)
print(f"✅ Clé publique pour hosting: {public_hosted_path}\n")

print("🌐 Configuration requise:")
print(f"   Le fichier doit être accessible à:")
print(f"   https://tesla.kien.cc/.well-known/appspecific/com.tesla.3p.public-key.pem\n")

print("📋 Prochaines étapes:")
print("   1. Configure ton serveur web/reverse proxy pour servir le répertoire 'public/'")
print("   2. Vérifie l'accès: curl https://tesla.kien.cc/.well-known/appspecific/com.tesla.3p.public-key.pem")
print("   3. Relance: python3 register_with_partner_token.py")

print("\n" + "=" * 60)
