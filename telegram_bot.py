import telebot
from telebot import types
import requests
import sys
import time
import os 
import threading 
from datetime import datetime, timedelta 

# --- CONFIGURATION DU BOT ET DE L'API ---
# REMPLACEZ 'VOTRE_TOKEN_ICI' par le jeton de votre bot Telegram
BOT_TOKEN = '8219642067:AAG2XTSgh1X7Gi-NCGNLY30Jd-5DOroj6h0'
# URL de l'API pour l'enregistrement des numéros de série
REGISTER_URL = 'http://localhost/a12/registerSerial.php' 

# --- CONFIGURATION CRITIQUE : ID ADMIN, CANAL DE NOTIFICATION ET ASSISTANT ---
# ⚠️ REMPLACEZ ces IDs par vos valeurs réelles !
ADMIN_USER_ID = 5648089148
NOTIFICATION_CHAT_ID = -1003250596453 # ID du canal/groupe de notification (doit être négatif)
ASSISTANT_USER_ID = 2094348984 # ID de l'utilisateur assistant
BINANCE_PAY_URL = 'https://s.binance.com/hOXN8lLy' 
# ----------------------------------------------------------------

# --- STOCKAGE TEMPORAIRE DES SERIALS EN ATTENTE DE PAIEMENT ---
# Structure : {user_id: {'serial': str, 'admin_msg_id': int, 'assistant_msg_id': int}}
SERIALS_A_PAYER = {}
# ------------------------------------------------------------

# --- FONCTION UTILITAIRE : Échapper les caractères réservés de MarkdownV2 ---
def escape_markdown_v2(text):
    """Échappe les caractères spéciaux dans un texte pour le mode MarkdownV2."""
    # Liste complète des caractères réservés en MarkdownV2
    escape_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    
    text = str(text)
    # Remplacer d'abord les backslashes, puis les autres caractères
    text = text.replace('\\', '\\\\') 
    for char in escape_chars:
        # On évite d'échapper à nouveau le backslash
        if char != '\\':
            text = text.replace(char, f'\\{char}')
    return text

def escape_html(text):
    """Échappe les caractères HTML spéciaux pour le mode HTML."""
    text = str(text).replace('&', '&amp;')
    text = text.replace('<', '&lt;')
    text = text.replace('>', '&gt;')
    return text

# --- TENTATIVE D'INITIALISATION SÉCURISÉE ---
try:
    bot = telebot.TeleBot(BOT_TOKEN) 
    print("Succès de l'initialisation du bot.")
except Exception as e:
    print(f"Erreur fatale lors de l'initialisation du bot : {e}", file=sys.stderr)
    sys.exit(1)
    
# ----------------------------------------------------------------------------------
## 2. Fonctions API et Notification
# ----------------------------------------------------------------------------------

def register_serial_on_api(serial_number=None, user_id=None, model="iPhone", action='check_only', filter_date=None, end_date=None, username=None):
    """ 
    Gère la communication avec l'API pour l'enregistrement ou la récupération de données. 
    'filter_date' est la date de début et 'end_date' est la date de fin (pour le filtre par jour unique).
    """
    
    payload = {'action': action}
    
    if action in ['check_only', 'force_register']:
        if not serial_number or not user_id:
            return {'status': 'error', 'message': "Numéro de série ou ID utilisateur manquant pour l'enregistrement/la vérification."}
        payload.update({
            'serial': serial_number,
            'model': model, 
            'user_id': user_id,
            'username': username # ENREGISTREMENT DU USERNAME
        })
    elif action == 'get_all':
        # Le paramètre 'filter_date' de Python devient 'start_date' pour l'API
        if filter_date:
            payload['start_date'] = filter_date 
        # Nouveau paramètre 'end_date' envoyé à l'API
        if end_date:
            payload['end_date'] = end_date
        pass
    
    try:
        response = requests.get(REGISTER_URL, params=payload, timeout=10) 
        
        # Gestion spécifique du code 409 (Conflict) pour l'enregistrement/vérification
        if response.status_code == 409 and action in ['check_only', 'force_register']:
            try:
                api_response = response.json()
                return {'status': 'conflict', 'message': api_response.get('message', 'Le numéro existe déjà (409).')}
            except requests.exceptions.JSONDecodeError:
                return {'status': 'conflict', 'message': 'Le numéro existe déjà (409) - Réponse API non-JSON.'}
        
        # Lève une exception pour les autres codes d'erreur HTTP (4xx, 5xx)
        response.raise_for_status()
        
        # Pour 'get_all', on attend la liste des séries
        if action == 'get_all':
            return response.json()
            
        # Pour 'check_only' ou 'force_register', on attend le statut
        return response.json()
        
    except requests.exceptions.RequestException as e:
        return {'status': 'error', 'message': f"Erreur de connexion API ou serveur: {e}"}
    except requests.exceptions.JSONDecodeError:
        # Si response.raise_for_status() a réussi (code 200), mais le JSON est invalide
        return {'status': 'error', 'message': f"Réponse API invalide (JSON attendu): {response.text}"}


def send_notifications(user_id, first_name, username, serial_input, is_admin_attempt, registration_status=None):
    """ 
    Envoie une notification à l'ADMIN_USER_ID et au ASSISTANT_USER_ID (et au canal si l'utilisateur est standard).
    """
    
    # Assurer que les entrées sont sans danger pour HTML Parse Mode
    safe_serial_input = serial_input.replace('<', '&lt;').replace('>', '&gt;')
    safe_first_name = first_name.replace('<', '&lt;').replace('>', '&gt;')
    safe_username = username.replace('<', '&lt;').replace('>', '&gt;') if username else "N/A"
    
    status_type = "ADMINISTRATEUR" if is_admin_attempt else "UTILISATEUR STANDARD"
    
    if registration_status == 'conflict':
        status_text = "🟢 Statut : ALREADY REGISTRED."
    elif registration_status == 'error':
        status_text = "🔴 Statut : ERREUR API (Vérification impossible)."
    elif registration_status == 'pay_required':
        status_text = "🟡 Statut : WAITING FOR PAYMENT."
    else:
        status_text = "⚪ Statut : En attente de vérification API." 
    
    # Message formaté en HTML pour une meilleure lisibilité
    notification_message = (
        f"<b>🔔 Tentative d'Enregistrement - {status_type}</b>\n\n"
        f"<b>Utilisateur :</b> <a href='tg://user?id={user_id}'>{safe_first_name}</a> (@{safe_username})\n"
        f"<b>ID Utilisateur :</b> <code>{user_id}</code>\n"
        f"<b>Numéro/Texte Reçu :</b> <code>{safe_serial_input}</code>\n" 
        f"---"
    )
    
    if not is_admin_attempt:
        notification_message += f"\n{status_text}"

    # --- ENVOI AUX DESTINATAIRES NON-ADMIN ---
    # Envoyer UNIQUEMENT si l'utilisateur n'est pas l'admin ET si le statut n'est pas un conflit.
    if not is_admin_attempt and registration_status != 'conflict':
        # 1. ENVOI AU CANAL DE NOTIFICATION (EXISTANT)
        try:
            bot.send_message(NOTIFICATION_CHAT_ID, notification_message, parse_mode="HTML")
        except Exception as e:
            print(f"ERREUR : Impossible d'envoyer la notification au chat {NOTIFICATION_CHAT_ID}. {e}")
            
        # 2. ENVOI : À L'ASSISTANT (ASSISTANT_USER_ID)
        try:
            bot.send_message(ASSISTANT_USER_ID, notification_message, parse_mode="HTML")
        except Exception as e:
            print(f"ERREUR : Impossible d'envoyer la notification à l'assistant {ASSISTANT_USER_ID}. {e}")

    # 3. L'Admin reçoit TOUJOURS la notification
    try:
        bot.send_message(ADMIN_USER_ID, notification_message, parse_mode="HTML")
    except Exception as e:
        print(f"ERREUR lors de l'envoi de la notification à l'admin privé {ADMIN_USER_ID}. {e}")

# ----------------------------------------------------------------------------------
## 3. Logique Principale du Traitement (Série)
# ----------------------------------------------------------------------------------

def process_serial_logic(message, serial_input):
    """ Contient la logique principale de vérification et d'enregistrement. """
    user_id = message.from_user.id
    chat_id = message.chat.id
    username = message.from_user.username if message.from_user.username else None 
    first_name = message.from_user.first_name if message.from_user.first_name else "Utilisateur Inconnu"
    
    is_admin = user_id == ADMIN_USER_ID 
    
    # Validation basique du numéro de série
    if 8 <= len(serial_input) <= 15 and serial_input.isalnum():
        
        if is_admin:
            # ✅ Scénario 1 : ADMIN (Enregistrement direct et automatique)
            
            send_notifications(user_id, first_name, username, serial_input, is_admin, registration_status=None)

            bot.send_message(chat_id, f"Tentative d'enregistrement de : <b>{serial_input}</b>...", parse_mode="HTML")
            
            # L'ADMIN force l'enregistrement
            result = register_serial_on_api(serial_input, user_id, action='force_register', username=username) 
            
            if result.get('status') == 'success':
                response_text = f"✅ <b>SUCCÈS ! (ADMIN)</b> Le numéro de série <code>{serial_input}</code> a été enregistré ou mis à jour."
            else:
                response_text = f"""❌ <b>ÉCHEC DE L'ENREGISTREMENT. (ADMIN)</b>
Erreur : {result.get('message', 'Erreur inconnue')}"""
                
            bot.send_message(chat_id, response_text, parse_mode="HTML") 
            
        else:
            # 🛑 Scénario 2 : STANDARD (Vérification d'unicité et Paiement Requis)
            
            safe_serial_input = escape_markdown_v2(serial_input) 
            
            # 1. Vérification de l'unicité via l'API (AUCUN enregistrement)
            result = register_serial_on_api(serial_input, user_id, action='check_only', username=username)
            
            if result.get('status') == 'conflict':
                send_notifications(user_id, first_name, username, serial_input, is_admin, registration_status='conflict')
                response_text = f"⚠️ <code>{serial_input}</code> ALREADY REGISTRED."
                bot.send_message(chat_id, response_text, parse_mode="HTML")
            
            elif result.get('status') == 'error':
                send_notifications(user_id, first_name, username, serial_input, is_admin, registration_status='error')
                response_text = f"❌ Erreur de vérification : Impossible de contacter l'API. Veuillez réessayer plus tard."
                bot.send_message(chat_id, response_text, parse_mode="HTML")
            
            else:
                # 2. Le serial est disponible, le bot met en attente et demande le paiement.
                send_notifications(user_id, first_name, username, serial_input, is_admin, registration_status='pay_required')
                
                # STOCKAGE DE LA RÉFÉRENCE
                SERIALS_A_PAYER[user_id] = {
                    'serial': serial_input,
                    'admin_msg_id': None,
                    'assistant_msg_id': None
                }
                
                markup = types.InlineKeyboardMarkup()
                binance_button = types.InlineKeyboardButton("PAY 💸", url=BINANCE_PAY_URL)
                markup.add(binance_button)
                
                payment_message = (
                    "🛑 *INFORMATION\\.*\n\n" 
                    f"YOUR SERIAL NUMBER *{safe_serial_input}* IS NOT REGISTERED\\.\n"
                    "PLEASE MAKE THE PAYMENT TO REGISTER IT\\.\n"
                    "**SEND THE PIC OF YOUR PAYMENT \\(HD PHOTO\\) HERE ONCE YOUR PAYMENT IS DONE\\.**"
                )
                
                try:
                    bot.send_message(
                        chat_id, 
                        payment_message, 
                        reply_markup=markup,
                        parse_mode="MarkdownV2" 
                    )
                except Exception as e:
                    print(f"Erreur lors de l'envoi du message de paiement à {user_id} : {e}")

    else:
        bot.reply_to(message, "Ceci ne semble pas être un numéro de série valide. Veuillez envoyer uniquement le numéro de série (entre 8 et 15 caractères alphanumériques).")

# ----------------------------------------------------------------------------------
## 4. Gestionnaire de la Preuve de Paiement
# ----------------------------------------------------------------------------------

@bot.message_handler(content_types=['photo'], func=lambda message: message.chat.id != NOTIFICATION_CHAT_ID)
def handle_payment_proof(message):
    user_id = message.from_user.id
    first_name = message.from_user.first_name if message.from_user.first_name else "Utilisateur Inconnu"
    username = message.from_user.username if message.from_user.username else "N/A"
    
    # Vérifie si la structure existe (et contient un serial)
    if user_id in SERIALS_A_PAYER and SERIALS_A_PAYER[user_id].get('serial'):
        serial_en_attente = SERIALS_A_PAYER[user_id]['serial']
        
        # Réponse à l'utilisateur
        bot.reply_to(message, 
                     f"✅ GOOD, I RECEIVED YOUR SCREENSHOT FOR **{serial_en_attente}**.\n\nTHE ADMIN WILL VERIFY YOUR PAYMENT AND I WILL SEND YOU THE RESULT.", 
                     parse_mode="Markdown")
        
        safe_first_name = first_name.replace('<', '&lt;').replace('>', '&gt;')
        safe_username = username.replace('<', '&lt;').replace('>', '&gt;')
        
        # Message d'alerte pour l'Admin/Assistant
        caption_admin_html = (
            f"<b>💰 SERIAL NUMBER PENDING REGISTRATION !</b>\n\n"
            f"<b>SERIAL NUMBER :</b> <code>{serial_en_attente}</code>\n"
            f"<b>USER :</b> <a href='tg://user?id={user_id}'>{safe_first_name}</a> (@{safe_username})\n"
            f"<b>ID :</b> <code>{user_id}</code>\n\n"
            f"⚠️ <b>ACTION REQUISE :</b> Vérifiez le paiement et décidez de l'enregistrement."
        )
        
        photo_file_id = message.photo[-1].file_id 
        
        # PRÉPARATION DES BOUTONS D'ACTION (Utilisés par l'Admin et l'Assistant)
        markup = types.InlineKeyboardMarkup()
        callback_validate = f"VALIDATE_{serial_en_attente}_{user_id}"
        callback_refuse = f"REFUSE_{serial_en_attente}_{user_id}"
        button_validate = types.InlineKeyboardButton("✅ Accepter et Enregistrer", callback_data=callback_validate)
        button_refuse = types.InlineKeyboardButton("❌ Refuser", callback_data=callback_refuse)
        markup.add(button_validate, button_refuse) 

        # 1. ENVOI AU CANAL D'INFORMATION (SANS BOUTONS)
        caption_canal_info = caption_admin_html + "\n\n*@mo7aUnlock and @ysnUnlock VERIFY THE PAYMENT.... *"
        try:
            bot.send_photo(NOTIFICATION_CHAT_ID, photo_file_id, caption=caption_canal_info, parse_mode="HTML", reply_markup=None) 
        except Exception as e:
            print(f"Erreur lors de l'envoi de la photo au canal {NOTIFICATION_CHAT_ID}: {e}")

        # 2. ENVOI À L'ASSISTANT (AVEC BOUTONS) ET STOCKAGE DE L'ID
        try:
            msg = bot.send_photo(ASSISTANT_USER_ID, photo_file_id, caption=caption_admin_html, parse_mode="HTML", reply_markup=markup) 
            SERIALS_A_PAYER[user_id]['assistant_msg_id'] = msg.message_id # ENREGISTREMENT DE L'ID
        except Exception as e:
            print(f"Erreur lors de l'envoi de la photo à l'assistant {ASSISTANT_USER_ID}: {e}")
        
        # 3. ENVOI À L'ADMINISTRATEUR (AVEC BOUTONS) ET STOCKAGE DE L'ID
        try:
            msg = bot.send_photo(ADMIN_USER_ID, photo_file_id, caption=caption_admin_html, parse_mode="HTML", reply_markup=markup) 
            SERIALS_A_PAYER[user_id]['admin_msg_id'] = msg.message_id # ENREGISTREMENT DE L'ID
        except Exception as e:
            print(f"ERREUR lors de l'envoi de la photo à l'admin privé {ADMIN_USER_ID}: {e}")
            
    else:
        bot.reply_to(message, "Je ne trouve pas de numéro de série en attente pour vous. Veuillez d'abord envoyer votre numéro de série.", parse_mode="Markdown")

# ----------------------------------------------------------------------------------
## 5. Gestionnaire de Validation par Bouton (MISE À JOUR CRITIQUE : Synchronisation)
# ----------------------------------------------------------------------------------

def remove_buttons_from_message(chat_id, message_id, new_caption, actor_id, actor_name):
    """ Tente de modifier un message pour retirer les boutons et ajouter un statut. """
    try:
        # Vérifie si la caption est trop longue (max 1024 pour les photos)
        if len(new_caption) > 1024:
             # Tronquer la caption mais garder l'essentiel
            base_caption = new_caption[:900] + "\n\n...(Caption tronquée)..."
        else:
            base_caption = new_caption

        bot.edit_message_caption(
            chat_id, 
            message_id, 
            caption=base_caption, 
            parse_mode="HTML", 
            reply_markup=None 
        )
        return True
    except Exception as e:
        # Code d'erreur 400 (Bad Request: message is not modified) est courant si l'autre partie
        # a déjà supprimé le message ou si le message a déjà été édité.
        print(f"ATTENTION : Échec de l'édition du message {message_id} dans le chat {chat_id} (Tentative par {actor_name}). Erreur: {e}")
        return False

@bot.callback_query_handler(func=lambda call: call.data.startswith('VALIDATE_') or call.data.startswith('REFUSE_'))
def handle_admin_validation(call):
    actor_id = call.from_user.id
    
    # 0. Vérifie si l'utilisateur qui clique est l'Admin ou l'Assistant
    if actor_id != ADMIN_USER_ID and actor_id != ASSISTANT_USER_ID:
        bot.answer_callback_query(call.id, "❌ Vous n'êtes pas autorisé à effectuer cette action.")
        return
    
    try:
        action, serial_to_validate, user_to_notify_str = call.data.split('_')
        user_to_notify = int(user_to_notify_str)
        actor_name = call.from_user.first_name
        actor_username = call.from_user.username
        
        # VÉRIFICATION : Si le serial n'est plus dans la file d'attente
        if user_to_notify not in SERIALS_A_PAYER or SERIALS_A_PAYER[user_to_notify].get('serial') != serial_to_validate:
            
            # Tente de modifier le message de l'acteur pour indiquer qu'il est obsolète
            action_status = "(Action déjà traitée ou expirée)"
            nouvelle_caption_html = call.message.caption + f"\n\n👉 <b>Action : {action_status}</b>"
            remove_buttons_from_message(call.message.chat.id, call.message.message_id, nouvelle_caption_html, actor_id, actor_name)

            bot.answer_callback_query(call.id, "⚠️ Ce paiement a déjà été traité ou les données sont obsolètes.")
            return

        # Récupération des IDs de message pour l'autre chat
        data = SERIALS_A_PAYER[user_to_notify]
        admin_msg_id = data.get('admin_msg_id')
        assistant_msg_id = data.get('assistant_msg_id')
        
    except ValueError:
        bot.answer_callback_query(call.id, "❌ Erreur de données (format callback invalide).")
        return
    
    action_text = "ACCEPTÉ (Validation Positive)" if action == 'VALIDATE' else "REFUSÉ (Paiement Invalide)"
    
    # Message de mise à jour pour les deux chats de l'équipe
    nouvelle_caption_html = call.message.caption + f"\n\n👉 <b>Action : {action_text} effectuée par {actor_name}</b>"

    # --- Étape 1: Mise à jour du message de l'acteur (suppression des boutons) ---
    remove_buttons_from_message(
        call.message.chat.id, 
        call.message.message_id, 
        nouvelle_caption_html, 
        actor_id, 
        actor_name
    )

    # --- Étape 2: Mise à jour du message de la personne non-actrice (synchronisation) ---
    # Déterminer l'ID de la personne non-actrice et l'ID du message à modifier
    if actor_id == ADMIN_USER_ID:
        other_chat_id = ASSISTANT_USER_ID
        other_msg_id = assistant_msg_id
    else:
        other_chat_id = ADMIN_USER_ID
        other_msg_id = admin_msg_id
    
    if other_msg_id:
        if remove_buttons_from_message(other_chat_id, other_msg_id, nouvelle_caption_html, actor_id, actor_name):
            # Si la modification a fonctionné, notifier l'autre personne
            notification_other = f"🔔 **Action Effectuée :** Le paiement pour `{serial_to_validate}` a été **{action_text.lower()}** par **{actor_name}**."
            try:
                bot.send_message(other_chat_id, notification_other, parse_mode="Markdown")
            except Exception:
                pass # Éviter de crasher si l'envoi de la notif échoue

    # Retirer le serial de la file d'attente (maintenant que l'action est faite)
    if user_to_notify in SERIALS_A_PAYER:
        del SERIALS_A_PAYER[user_to_notify]
    
    bot.answer_callback_query(call.id, f"Action : {action_text} pour {serial_to_validate} traitée.")

    # --- Logique d'activation/refus (Reste inchangée dans le fond) ---
    
    if action == 'VALIDATE':
        
        # Récupère le username du call pour l'envoyer à l'API (s'il est l'acteur)
        username_for_api = call.from_user.username if call.from_user.username else None
        
        result = register_serial_on_api(serial_to_validate, user_to_notify, action='force_register', username=username_for_api) 
        
        if result.get('status') == 'success':
            response_admin = f"✅ **VALIDÉ !** Enregistrement de `{serial_to_validate}` effectué avec succès pour l'utilisateur {user_to_notify} par {actor_name}."
            # Correction du message utilisateur pour une meilleure grammaire anglaise
            response_user = f"🎉 CONGRATULATIONS! YOUR SERIAL NUMBER **{serial_to_validate}** IS NOW REGISTERED."
            
            # --- MODIFICATION POUR UTILISER LE TAG DE L'ACTEUR ---
            if actor_username:
                # Utiliser @username
                actor_tag = f"<b>@{escape_html(actor_username)}</b>" 
            else:
                # Fallback au nom d'utilisateur et lien cliquable si pas de @username
                safe_actor_name = escape_html(actor_name)
                actor_tag = f"<a href='tg://user?id={actor_id}'>{safe_actor_name}</a>" 
            
            # ENVOI DE LA NOTIFICATION PUBLIQUE AU CANAL (Utilisation de HTML)
            try:
                public_success_message = (
                    f"<b>REGISTERED SUCCESSFULLY ✅ !</b>\n\n"
                    f"<code>{serial_to_validate}</code> REGISTERED BY {actor_tag}."
                )
                bot.send_message(NOTIFICATION_CHAT_ID, public_success_message, parse_mode="HTML")
            except Exception as e:
                print(f"ERREUR lors de l'envoi de la notification publique au canal: {e}")
            # --- FIN MODIFICATION ---


        else:
            response_admin = f"❌ <b>ERREUR CRITIQUE.</b> Tentative d'enregistrement de <code>{serial_to_validate}</code> échouée : {result.get('message', 'Erreur inconnue')}"
            response_user = f"❌ Votre paiement a été reçu mais l'enregistrement de **{serial_to_validate}** a échoué (Erreur Serveur). Contactez l'administrateur."
            
        # L'Admin/Assistant reçoit la confirmation (Gardée en Markdown car c'est une réponse privée)
        bot.send_message(call.message.chat.id, response_admin, parse_mode="Markdown")
        
        # Envoi du résultat à l'utilisateur
        try:
            bot.send_message(user_to_notify, response_user, parse_mode="Markdown")
        except Exception:
            pass 
            
    elif action == 'REFUSE':
        
        response_admin = f"❌ **REFUSÉ !** Le paiement pour `{serial_to_validate}` (utilisateur {user_to_notify}) a été refusé par {actor_name}. Le serial est retiré de la file d'attente."
        # Correction du message utilisateur pour une meilleure grammaire anglaise
        response_user = f"❌ YOUR SERIAL NUMBER **{serial_to_validate}** COULD NOT BE VERIFIED OR WAS DECLINED. CONTACT @mo7aUnlock OR @ysnUnlock FOR MORE."
        
        # L'Admin/Assistant reçoit la confirmation
        bot.send_message(call.message.chat.id, response_admin, parse_mode="Markdown")
        
        # Envoi du résultat à l'utilisateur
        try:
            bot.send_message(user_to_notify, response_user, parse_mode="Markdown")
        except Exception:
            pass 
            
# ----------------------------------------------------------------------------------
## 6. Logique de Planification
# ----------------------------------------------------------------------------------

def schedule_message(delay_seconds, message_text, admin_chat_id, sender_tag):
    """ Fonction exécutée dans un thread pour attendre et envoyer le message. """
    
    # 1. Attente
    time.sleep(delay_seconds)
    
    # 2. Envoi
    try:
        
        message_to_send = (
            f"<b>📣 Annonce planifiée par {sender_tag} :</b>\n\n"
            f"{message_text}" 
        )
        bot.send_message(NOTIFICATION_CHAT_ID, message_to_send, parse_mode="HTML") 
        
        # Confirmation à l'administrateur
        bot.send_message(
            admin_chat_id, 
            f"✅ <b>ENVOI RÉUSSI :</b> Votre message planifié a été envoyé au canal de notification.",
            parse_mode="HTML"
        )
    except Exception as e:
        error_msg = f"❌ ÉCHEC DE L'ENVOI PLANIFIÉ : {e}. Le message n'a pas été envoyé au canal."
        bot.send_message(admin_chat_id, error_msg)
        print(f"ERREUR ENVOI PLANIFIÉ: {e}")


# ----------------------------------------------------------------------------------
## 7. Gestionnaires de Commandes Telegram
# ----------------------------------------------------------------------------------

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    # Correction du message utilisateur pour une meilleure grammaire anglaise
    bot.reply_to(message, "👋 HELLO! PLEASE SEND ONLY YOUR SERIAL NUMBER.")

@bot.message_handler(commands=['registre'], func=lambda message: message.chat.id != NOTIFICATION_CHAT_ID)
def handle_register_command(message):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.reply_to(message, "⚠️ Veuillez envoyer la commande suivie du numéro de série. Exemple: `/registre XYZ123ABC`")
        return
    serial_input = parts[1].strip().upper()
    process_serial_logic(message, serial_input) 

@bot.message_handler(commands=['msg'])
def handle_broadcast_message(message):
    """
    Permet à l'Admin ou à l'Assistant d'envoyer un message immédiat au canal de notification.
    Syntaxe : /msg Le message à envoyer ici.
    """
    user_id = message.from_user.id
    chat_id = message.chat.id
    
    # Vérifie si l'utilisateur est autorisé
    if user_id != ADMIN_USER_ID and user_id != ASSISTANT_USER_ID:
        bot.reply_to(message, "❌ Vous n'êtes pas autorisé à utiliser cette commande.")
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.reply_to(message, "⚠️ Veuillez fournir le message à envoyer. Exemple: `/msg Nouvelle offre disponible !`")
        return

    message_to_send = parts[1].strip()
    
    # --- MODIFICATION POUR UTILISER LE USERNAME OU LE FIRST_NAME (avec tag HTML) ---
    sender_username = message.from_user.username
    if sender_username:
        # Utiliser @username pour le tag
        sender_tag = f"<b>@{escape_html(sender_username)}</b>" 
    else:
        # Fallback au nom d'utilisateur et lien cliquable si pas de @username
        safe_first_name = escape_html(message.from_user.first_name)
        sender_tag = f"<a href='tg://user?id={user_id}'>{safe_first_name}</a>" 
        
    try:
        # Construction du message en HTML
        notification_text = (
            f"<b>📣 Annonce par {sender_tag} :</b>\n\n"
            f"{message_to_send}"
        )
        
        # Envoi du message au canal de notification en mode HTML.
        bot.send_message(
            NOTIFICATION_CHAT_ID, 
            notification_text, 
            parse_mode="HTML" 
        )
        bot.reply_to(message, "✅ Message envoyé immédiatement au canal de notification.")
        
    except Exception as e:
        error_msg = f"❌ Échec de l'envoi au canal ({NOTIFICATION_CHAT_ID}). Erreur: {e}"
        bot.reply_to(message, error_msg)
        print(f"ERREUR ENVOI CANAL /msg: {e}")

@bot.message_handler(commands=['schedulemsg'])
def handle_schedule_message(message):
    """
    Permet à l'Admin ou à l'Assistant de planifier un message.
    Syntaxe : /schedulemsg HH:MM Le message à envoyer ici.
    """
    user_id = message.from_user.id
    chat_id = message.chat.id
    
    # 1. Vérifie l'autorisation
    if user_id != ADMIN_USER_ID and user_id != ASSISTANT_USER_ID:
        bot.reply_to(message, "❌ Vous n'êtes pas autorisé à utiliser cette commande de planification.")
        return

    # 2. Analyse de la commande
    parts = message.text.split(maxsplit=2)
    
    if len(parts) < 3:
        bot.reply_to(message, "⚠️ Syntaxe incorrecte. Utilisez : `/schedulemsg HH:MM Votre message`\n\n*L'heure doit être l'heure locale actuelle du serveur où tourne le bot (HH:MM).*")
        return

    time_str = parts[1]
    message_to_schedule = parts[2].strip()
    
    # --- MODIFICATION POUR UTILISER LE USERNAME OU LE FIRST_NAME (avec tag HTML) ---
    sender_username = message.from_user.username
    if sender_username:
        # Utiliser @username pour le tag
        sender_tag = f"<b>@{escape_html(sender_username)}</b>" 
    else:
        # Fallback au nom d'utilisateur et lien cliquable si pas de @username
        safe_first_name = escape_html(message.from_user.first_name)
        sender_tag = f"<a href='tg://user?id={user_id}'>{safe_first_name}</a>" 
        
    # 3. Calcul de l'heure et du délai
    try:
        target_time = datetime.strptime(time_str, '%H:%M').time()
        current_datetime = datetime.now()
        target_datetime = datetime.combine(current_datetime.date(), target_time)
        
        # Si l'heure cible est déjà passée aujourd'hui, planifier pour demain
        if target_datetime < current_datetime:
            target_datetime += timedelta(days=1)
        
        delay_seconds = (target_datetime - current_datetime).total_seconds()
        
        if delay_seconds < 10: # Ne pas planifier si le délai est trop court (moins de 10 secondes)
             bot.reply_to(message, "Le temps de planification est trop court (doit être supérieur à 10 secondes). Envoyez le message immédiatement avec `/msg`.")
             return
        
        # 4. Planification dans un nouveau thread (PASSAGE DU TAG D'AUTEUR)
        thread_args = (
            delay_seconds, 
            message_to_schedule, 
            chat_id, 
            sender_tag # Passe le tag @username ou le lien cliquable HTML
        )
        
        scheduler_thread = threading.Thread(target=schedule_message, args=thread_args)
        scheduler_thread.daemon = True # Permet au programme principal de s'arrêter si nécessaire
        scheduler_thread.start()
        
        # 5. Confirmation à l'utilisateur
        confirmation_time = target_datetime.strftime('%H:%M:%S le %d-%m-%Y')
        bot.reply_to(
            message, 
            f"✅ **MESSAGE PLANIFIÉ.**\n\nIl sera envoyé au canal de notification à l'heure suivante (basée sur l'heure du serveur) : **{confirmation_time}**."
        )
        
    except ValueError:
        bot.reply_to(message, "❌ Format d'heure invalide. Veuillez utiliser le format HH:MM (ex: 14:30).")
    except Exception as e:
        bot.reply_to(message, f"❌ Erreur lors de la planification: {e}")
        print(f"ERREUR PLANIFICATION: {e}")

@bot.message_handler(commands=['all'])
def handle_get_all_serials(message):
    """
    Gestionnaire de la commande /all.
    Permet à l'ADMIN ou l'ASSISTANT de récupérer et d'afficher tous les numéros de série enregistrés via l'API.
    Syntaxe: /all [JJ/MM/AAAA] (le filtre de date est optionnel)
    Accès restreint.
    """
    user_id = message.from_user.id
    chat_id = message.chat.id
    
    # 1. Vérifie si l'utilisateur est autorisé
    if user_id != ADMIN_USER_ID and user_id != ASSISTANT_USER_ID:
        bot.reply_to(message, "❌ Vous n'êtes pas autorisé à lister tous les numéros de série.")
        return
    
    # --- 2. GESTION DU FILTRE DE DATE (Jour unique) ---
    parts = message.text.split(maxsplit=1)
    start_date = None # Date de début du filtre (incluse)
    end_date = None   # Date de fin du filtre (exclue)
    date_filter_display = "sans filtre de date"
    
    if len(parts) > 1 and parts[1].strip():
        date_str = parts[1].strip()
        try:
            # Tente de convertir JJ/MM/AAAA en objet datetime
            date_obj = datetime.strptime(date_str, '%d/%m/%Y').date()
            
            # 🟢 LOGIQUE POUR UN JOUR UNIQUE (Start Date et End Date)
            start_date_obj = date_obj
            end_date_obj = date_obj + timedelta(days=1) # Calcul du jour suivant
            
            # Convertit en format AAAA-MM-JJ (standard pour MySQL/API)
            start_date = start_date_obj.strftime('%Y-%m-%d')
            end_date = end_date_obj.strftime('%Y-%m-%d')
            
            # Affichage en MarkdownV2 (nécessite l'échappement si tirets)
            safe_date_str = escape_markdown_v2(date_str)
            date_filter_display = f"filtrés pour la journée du **{safe_date_str}**"
            
        except ValueError:
            bot.send_message(chat_id, f"⚠️ Format de date invalide (**{date_str}**). Veuillez utiliser le format JJ/MM/AAAA (ex: 26/11/2025). Affichage de tous les enregistrements sans filtre.", parse_mode="Markdown")
    
    # --- 3. Appel à l'API ---
    # Le message de statut doit aussi être échappé
    safe_date_filter_message = escape_markdown_v2(f"⏳ Récupération des numéros de série enregistrés via l'API, {date_filter_display}...")
    bot.send_message(chat_id, safe_date_filter_message, parse_mode="MarkdownV2")
    
    # Appel de l'API avec la date de début et la date de fin
    result = register_serial_on_api(action='get_all', filter_date=start_date, end_date=end_date)
    
    # 4. Traitement de la réponse
    if result.get('status') == 'error':
        response_text = f"❌ **Échec de la récupération des données de l'API.**\nErreur: {result.get('message', 'Erreur inconnue')}"
        bot.send_message(chat_id, response_text, parse_mode="HTML")
        return

    serials_list = result.get('serials', result) 
    
    if not isinstance(serials_list, list):
        response_text = "⚠️ **Format de réponse API inattendu.** L'API n'a pas renvoyé une liste de numéros de série."
        bot.send_message(chat_id, response_text, parse_mode="HTML")
        return

    if not serials_list:
        response_text = "✅ **Aucun numéro de série enregistré trouvé.**"
        if start_date:
            response_text += f" (Pour la période filtrée : {date_filter_display})"
        bot.send_message(chat_id, response_text, parse_mode="Markdown")
        return

    # 5. Formatage de la liste pour l'affichage
    header_text = f"📊 **Liste Complète des Numéros de Série Enregistrés** ({len(serials_list)} trouvés - {date_filter_display})"
    header = escape_markdown_v2(header_text) + "\n\n"
    serials_output = []
    
    for item in serials_list:
        # RÉCUPÉRATION DES CLÉS
        serial = item.get('serial_number', 'INCONNU') # Clé corrigée
        user_id_associe = item.get('user_id', 'N/A')
        username_associe = item.get('username') # Nouvelle clé username
        date_reg = item.get('registration_date', 'N/A')
        
        # Détermine l'affichage de l'utilisateur (USERNAME ou ID)
        if username_associe and username_associe != 'NULL':
            # Affiche @username si disponible et non NULL
            user_display = f"@{escape_markdown_v2(username_associe)}"
        else:
            # Affiche l'ID numérique en fallback
            user_display = f"ID: {escape_markdown_v2(str(user_id_associe))}"

        # Échappement des caractères réservés (pour éviter l'erreur Bad Request)
        safe_date_reg = escape_markdown_v2(str(date_reg)) 
        
        # NOUVEAU FORMAT D'AFFICHAGE : serial, (@username ou ID), date
        serials_output.append(f"• `{serial}` \\(User: {user_display}, Date: {safe_date_reg}\\)")
        
    # Limiter le message à une taille raisonnable pour Telegram
    body = "\n".join(serials_output)
    full_message = f"{header}{body}"

    if len(full_message) > 4096:
        full_message = f"{header}{body[:4000]}...\n\n_Liste tronquée car trop longue\\._"
        
    # Envoi du message formaté en Markdown
    bot.send_message(chat_id, full_message, parse_mode="MarkdownV2")


@bot.message_handler(func=lambda message: message.chat.id != NOTIFICATION_CHAT_ID and message.content_type == 'text')
def handle_serial_standalone(message):
    serial_input = message.text.strip().upper()
    if message.text.startswith('/'):
        return
    process_serial_logic(message, serial_input)

# ----------------------------------------------------------------------------------
## 8. Démarrage du Bot
# ----------------------------------------------------------------------------------

if __name__ == '__main__':
    print(f"\n--- Démarrage du Bot ---")
    print(f"ID Administrateur (Privilèges) : {ADMIN_USER_ID}") 
    print(f"ID Chat de Notification (Canal/Groupe) : {NOTIFICATION_CHAT_ID}") 
    print(f"ID Utilisateur Assistant (Notifications/Action) : {ASSISTANT_USER_ID}") 
    print(f"Lien Binance configuré : {BINANCE_PAY_URL}")
    print("------------------------")
    
    while True:
        try:
            print("Bot démarré et écoutant les messages (Polling)...")
            # Ajout de `skip_pending=True` pour ignorer les anciens messages en attente au démarrage
            bot.polling(none_stop=True, interval=3, skip_pending=True) 
        except Exception as e:
            print(f"ERREUR CRITIQUE DANS LE POLLING : {e}")
            print("Redémarrage du bot dans 10 secondes...")
            time.sleep(10)