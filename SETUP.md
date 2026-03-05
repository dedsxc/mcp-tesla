# Guide de Configuration Complète - MCP Tesla Fleet

Ce guide complète le [README.md](README.md) avec les étapes spécifiques de configuration pour Tesla Fleet API.

## 📋 Prérequis

- Python 3.10+
- Un compte Tesla avec un véhicule
- Un domaine vérifié (ex: `your-domain.com`)
- Accès au dashboard Tesla Developer

## 🔧 Configuration Tesla Developer Dashboard

### 1. Créer une Application Third-Party

1. Va sur https://developer.tesla.com/dashboard
2. Clique sur **"Create Application"**
3. Remplis les informations :
   - **Name** : Nom de ton application (ex: "agent")
   - **Description** : Description courte
   - **Domain** : Ton domaine vérifié (ex: `your-domain.com`)

### 2. Configurer les Scopes

Active **TOUS** les scopes suivants :
- ✅ `vehicle_device_data` - Lecture données véhicule
- ✅ `vehicle_cmds` - Commandes véhicule
- ✅ `vehicle_charging_cmds` - Commandes de charge

### 3. Configurer la Redirection OAuth

Dans les paramètres de l'application :
- **Origine autorisée** : `your-domain.com` (sans https://)
- **URI de redirection** : `https://your-domain.com/callback`

### 4. Récupérer les Credentials

Note les valeurs suivantes :
- **Client ID** : UUID de ton application
- **Client Secret** : Secret généré


## 🔐 Installation et Configuration

### 1. Installation du Package

```bash
cd /path/to/mcp-tesla-fleet
pip install -e .
```

### 2. Configuration de l'Environnement

Crée un fichier `.env` :

```bash
TESLA_CLIENT_ID=<votre-client-id>
TESLA_CLIENT_SECRET=<votre-client-secret>
TESLA_REDIRECT_URI=https://your-domain.com/callback
```

### 3. Génération des Clés Virtuelles

```bash
python3 generate_virtual_keys.py
```

Cette commande génère :
- `~/.tesla/keys/private-key.pem` - Clé privée (à garder secrète)
- `~/.tesla/keys/public-key.pem` - Clé publique
- `public/.well-known/appspecific/com.tesla.3p.public-key.pem` - Clé publique à héberger

### 4. Hébergement de la Clé Publique

Démarre le serveur pour héberger la clé publique :

```bash
nohup python3 serve_public_key.py > server.log 2>&1 &
```

Vérifie l'accès :
```bash
curl https://your-domain.com/.well-known/appspecific/com.tesla.3p.public-key.pem
```

## 🚀 Enregistrement Partner Account

### 1. Obtenir un Partner Token

```bash
python3 generate_partner_token.py
```

### 2. Enregistrer le Compte

```bash
python3 register_with_partner_token.py
```

Sortie attendue :
```
✅ Compte enregistré avec succès dans la région EU!
```

## 🔑 Authentification OAuth

### 1. Première Authentification

```bash
python3 auth_and_test.py
```

Cette commande :
1. Ouvre ton navigateur
2. Te demande d'autoriser l'application
3. Sauvegarde le token dans `~/.tesla/credentials.json`
4. Tente de lister les véhicules

### 2. Vérification des Scopes

```bash
python3 decode_token.py
```

Vérifie que tu as bien :
- `openid`
- `offline_access`
- `vehicle_device_data`
- `vehicle_cmds`
- `vehicle_charging_cmds`

Si des scopes manquent :
1. Va sur https://www.tesla.com/
2. **Account** → **Security & Privacy** → **Third-Party Applications**
3. Révoque ton application
4. Relance `python3 auth_and_test.py`

## ✅ Tests de Fonctionnement

### Test de Récupération des Véhicules

```bash
python3 test_vehicles.py
```

Sortie attendue :
```
✅ 1 véhicule(s) trouvé(s)!
🚗 Tesla de Kien
   ID: xxxxx
   VIN: xxxxx
   État: online
```

### Test des Données Complètes

```bash
python3 test_full_data.py
```

Affiche :
- État de charge (batterie, autonomie)
- Climat (températures, clim)
- État véhicule (verrouillage, odomètre)

## 🎯 Lancement du Serveur MCP

### Mode HTTP

```bash
mcp-tesla-http
```

Serveur disponible sur : `http://localhost:8001/mcp/v1`

### Mode stdio (pour LibreChat)

```bash
mcp-tesla
```

### Configuration LibreChat

Ajoute dans `librechat.yaml` :

```yaml
mcpServers:
  tesla:
    url: "http://localhost:8001/mcp/v1"
    transport: streamable-http
```

## ⚠️ Limitations Actuelles

### Lecture Seule

Avec un compte **Third-Party Developer** (non commercial), tu as accès à :

✅ **Données Disponibles** :
- État de charge (batterie, autonomie, état de charge)
- État du climat (températures, clim, préchauffage)
- État du véhicule (verrouillage, odomètre, portes)
- Configuration véhicule (couleur, options, roues)
- Settings GUI (unités, format 24h, etc.)

❌ **Commandes Bloquées** :
- Klaxon, flash lights
- Verrouillage/déverrouillage
- Contrôle climat (démarrage/arrêt)
- Contrôle charge (démarrage/arrêt, limite)
- Ouverture coffre/frunk
- Contrôle fenêtres
- Sentry mode
- Toutes les commandes nécessitent un **statut Partner Commercial**

### Localisation

La localisation (`drive_state`) peut être indisponible si :
- Le véhicule est à l'arrêt
- Le véhicule est verrouillé
- Le véhicule est en mode économie d'énergie

Elle sera disponible quand le véhicule roule.

## 🔧 Dépannage

### Erreur 412 "Account must be registered"

➡️ Relance `python3 register_with_partner_token.py`

### Erreur 403 "Unauthorized missing scopes"

➡️ Révoque l'application depuis tesla.com et réauthentifie

### Erreur 408 "Vehicle unavailable"

➡️ Le véhicule est en veille profonde, attends quelques minutes

### Clé publique inaccessible (502)

➡️ Vérifie que :
1. `serve_public_key.py` tourne
2. Le reverse proxy fonctionne
3. `curl https://your-domain.com/.well-known/appspecific/com.tesla.3p.public-key.pem` retourne la clé

### Token expiré

Les tokens expirent après 8 heures. Le client rafraîchit automatiquement le token.

## 📚 Ressources

- [Tesla Fleet API Documentation](https://developer.tesla.com/docs/fleet-api)
- [Tesla Developer Dashboard](https://developer.tesla.com/dashboard)
- [FastMCP Documentation](https://github.com/jlowin/fastmcp)
- [Vehicle Command SDK](https://github.com/teslamotors/vehicle-command)

## 🎉 Utilisation avec un Agent IA

Une fois configuré, tu peux demander à ton agent IA (via LibreChat) :

- "Quel est le niveau de batterie de ma Tesla ?"
- "Est-ce que ma voiture est verrouillée ?"
- "Quelle est la température intérieure ?"
- "Combien de kilomètres j'ai parcouru ?"
- "À quelle température est-il dehors ?"

L'agent utilisera automatiquement les tools MCP pour interroger ton véhicule !
