import os
import json
import requests
from flask import Flask, request, jsonify
import sys


# --- CONFIGURATION (À adapter) ---
# Ceci est l'URL de votre API PHP d'enregistrement.
REGISTER_URL = 'http://localhost/a12/registerSerial.php' 
# L'ID de votre bot pour la notification (si vous l'utilisez ici)
BOT_TOKEN = '8219642067:AAG2XTSgh1X7Gi-NCGNLY30Jd-5DOroj6h0' # Remplacez par votre vrai token
# ID de l'administrateur pour la notification
ADMIN_ID = 5648089148 # Remplacez par l'ID de votre administrateur

# --- INITIALISATION DE FLASK ---
app = Flask(__name__)

# --- Fonction d'enregistrement (Dupliquée de votre bot, ou importée) ---
def register_serial_on_api(serial_number, user_id, model="iPhone"):
    """ Tente d'enregistrer le numéro de série via votre API PHP. """
    payload = {
        'serial': serial_number,
        'model': model, 
        'user_id': user_id
    }
    
    try:
        # On suppose que l'enregistrement final fonctionne après le paiement
        response = requests.get(REGISTER_URL, params=payload)
        response.raise_for_status() 
        return response.json()
    except requests.exceptions.RequestException as e:
        return {'status': 'error', 'message': f"Erreur d'API PHP: {e}"}
    except requests.exceptions.JSONDecodeError:
         return {'status': 'error', 'message': f"Réponse API invalide: {response.text}"}

# --- Fonction de Notification Telegram (Simplifiée) ---
def notify_telegram(chat_id, message, parse_mode="HTML"):
    """ Envoie un message via l'API Telegram directement """
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        'chat_id': chat_id,
        'text': message,
        'parse_mode': parse_mode
    }
    try:
        requests.post(url, data=payload)
    except Exception as e:
        print(f"Erreur d'envoi Telegram: {e}", file=sys.stderr)

# --- POINT DE TERMINAISON DU WEBHOOK ---
# C'est l'URL que vous configurerez dans l'interface Binance Pay Merchant
@app.route('/binance/payment_notification', methods=['POST'])
def handle_binance_webhook():
    
    # 1. Vérification de la méthode
    if request.method != 'POST':
        return jsonify({'status': 'error', 'message': 'Méthode non autorisée'}), 405
    
    # 2. Récupération des données du Webhook
    try:
        # Les webhooks Binance sont généralement au format JSON
        data = request.json 
        
        # NOTE : Vous devez implémenter ici la vérification de signature pour la sécurité
        # (Pour un exemple simple, on l'omet, mais c'est CRITIQUE pour la production !)
        
    except Exception as e:
        # Si la requête n'est pas un JSON valide
        notify_telegram(ADMIN_ID, f"❌ ERREUR WEBHOOK : Données JSON invalides reçues. Erreur: {e}")
        return jsonify({'status': 'error', 'message': 'JSON invalide'}), 400

    # 3. Extraction des données de la notification de paiement
    # REMARQUE IMPORTANTE : Les noms des clés (ex: 'order_id', 'status', 'buyer_id') 
    # dépendent EXCLUSIVEMENT de la structure des données envoyées par l'API Binance Pay.
    # L'exemple ci-dessous est BASÉ sur une hypothèse.
    
    order_status = data.get('status')
    order_id = data.get('order_id')
    # Vous auriez stocké le serial et l'user_id dans la base de données locale en amont, 
    # et utilisé l'order_id pour les récupérer.
    
    # --- SIMULATION : Récupération des données à partir de l'order_id ---
    # Pour cet exemple simple, nous supposons que l'order_id contient le user_id et le serial 
    # séparés par un tiret, ce qui est une mauvaise pratique mais simple pour l'illustration.
    
    try:
        # Exemple: '12345678-ABCD12EFGH' -> user_id=12345678, serial=ABCD12EFGH
        user_id_str, serial_number = order_id.split('-')
        user_id = int(user_id_str)
    except Exception:
        # Si l'order_id n'est pas au format attendu (erreur de configuration)
        notify_telegram(ADMIN_ID, f"❌ ERREUR WEBHOOK : Order ID ({order_id}) illisible.")
        return jsonify({'status': 'error', 'message': 'Order ID non valide'}), 400


    # 4. Traitement de l'événement (Paiement réussi)
    if order_status == 'PAID': # Le statut de succès dépend de Binance (ex: 'PAID', 'SUCCESS', 'SETTLED')
        
        # Appel de la fonction d'enregistrement
        register_result = register_serial_on_api(serial_number, user_id)
        
        if register_result.get('status') == 'success':
            response_message = f"✅ <b>ENREGISTREMENT AUTOMATIQUE RÉUSSI !</b> Serial <code>{serial_number}</code> activé."
            notify_telegram(user_id, response_message) # Notification à l'utilisateur
            notify_telegram(ADMIN_ID, f"🔔 Webhook SUCCÈS : Serial <code>{serial_number}</code> enregistré via notification Binance.")
            return jsonify({'status': 'success'}), 200
        
        else:
            # L'enregistrement a échoué (problème d'API PHP, de BDD, etc.)
            error_msg = register_result.get('message', 'Erreur inconnue dans l\'enregistrement.')
            admin_msg = f"⚠️ Webhook ÉCHEC : Paiement reçu, mais enregistrement de <code>{serial_number}</code> échoué. Erreur: {error_msg}"
            notify_telegram(ADMIN_ID, admin_msg)
            return jsonify({'status': 'failure', 'message': 'Échec de l\'enregistrement interne'}), 500
            
    elif order_status in ['FAILED', 'CANCELED']:
        # Notification d'un échec de paiement (pour information)
        admin_msg = f"ℹ️ Webhook : Paiement pour <code>{serial_number}</code> a échoué/a été annulé. Statut : {order_status}"
        notify_telegram(ADMIN_ID, admin_msg)
        return jsonify({'status': 'ignored'}), 200

    else:
        # Ignorer les autres statuts (en attente, etc.)
        return jsonify({'status': 'ignored'}), 200

if __name__ == '__main__':
    # Lance le serveur Flask.
    # En production, utilisez un serveur WSGI comme Gunicorn ou uWSGI
    print("Démarrage du Webhook Flask sur le port 5000...")
    app.run(host='0.0.0.0', port=5000)
