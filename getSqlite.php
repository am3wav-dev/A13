<?php
// =================================================================
// SCRIPT DE LIVRAISON DE LA CLÉ D'ACTIVATION SQLITE
// Rôle: Localise le fichier binaire (.sqlitedb) et le renvoie au client 
//       en le forçant à être nommé 'downloads.28.sqlitedb'.
// =================================================================

// --- 1. CONFIGURATION ET EN-TÊTES DE TÉLÉCHARGEMENT ---

// Empêche l'affichage des erreurs critiques au client
error_reporting(0); 
// Force le navigateur/client à télécharger le contenu comme un fichier binaire
header("Content-Type: application/octet-stream");
header("Content-Transfer-Encoding: Binary");

// --- 2. RÉCUPÉRATION ET NETTOYAGE DES PARAMÈTRES ---

$model = isset($_GET['model']) ? filter_var($_GET['model'], FILTER_SANITIZE_STRING) : null;
$guid = isset($_GET['guid']) ? filter_var($_GET['guid'], FILTER_SANITIZE_STRING) : null;

if (empty($model)) {
    http_response_code(400); // Bad Request
    die("Error: The 'model' parameter is missing.");
}

// Nettoyer le modèle (ex: 'iPhone16,2' devient 'iPhone162') pour le nom du fichier
$safe_model = preg_replace('/[^a-zA-Z0-9]/', '', $model);

// --- 3. DÉFINITION DES CHEMINS ---

// Le répertoire où sont stockés vos fichiers binaires d'activation.
// Ce chemin est relatif au dossier où se trouve getSqlite.php.
$sqlite_directory = __DIR__ . "/sqlite_files/"; 

// --- 4. LOGIQUE DE SÉLECTION DU FICHIER ---

$filename_to_send = "";

if (!empty($guid)) {
    // A. LOGIQUE GUID TROUVÉ (Le meilleur scénario)
    // Le client a fourni un GUID. Nous cherchons un fichier personnalisé.
    
    // NOTE IMPORTANTE: Dans un système réel, ce GUID doit être vérifié dans une BDD
    // pour s'assurer qu'il correspond à un appareil autorisé. 
    // Si la vérification est OK, vous renvoyez un fichier généré ou un fichier pré-généré spécifique au modèle.
    
    // NOM DU FICHIER ATTENDU SUR LE SERVEUR: [Modele]_[GUID].sqlitedb
    // Exemple: iPhone162_GUID.sqlitedb
    $filename_to_send = $safe_model . "_GUID.sqlitedb