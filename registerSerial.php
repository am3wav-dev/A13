<?php
error_reporting(E_ALL); 
ini_set('display_errors', 1);

// Fichier: registerSerial.php
header('Content-Type: application/json');

// --- 1. PARAMÈTRES DB ---
$db_host = 'localhost';
$db_name = 'authorized_serials'; // NOM DE VOTRE BASE DE DONNÉES
$db_user = 'root';
$db_pass = '';

// --- 2. RÉCUPÉRATION DES DONNÉES DU BOT ---
$serial = isset($_GET['serial']) ? strtoupper(filter_var($_GET['serial'], FILTER_SANITIZE_STRING)) : null;
$model = isset($_GET['model']) ? filter_var($_GET['model'], FILTER_SANITIZE_STRING) : 'UNKNOWN';
$user_id = isset($_GET['user_id']) ? (int)$_GET['user_id'] : 0; 

// Paramètre d'action : 'force_register' pour enregistrer/mettre à jour, 'check_only', ou 'get_all'
$action = isset($_GET['action']) ? $_GET['action'] : 'check_only'; 

// --- 3. CONNEXION ET LOGIQUE D'ACTION ---
try {
    $pdo = new PDO("mysql:host=$db_host;dbname=$db_name;charset=utf8", $db_user, $db_pass);
    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);

    // =========================================================================
    // SCÉNARIO C : RÉCUPÉRATION DE TOUTES LES SÉRIES (Commande /all du bot)
    // =========================================================================
    if ($action === 'get_all') {
        $stmt_select_all = $pdo->prepare("
            SELECT serial_number, user_id, status, registration_date 
            FROM authorized_serials 
            ORDER BY registration_date DESC
        ");
        $stmt_select_all->execute();
        $serials = $stmt_select_all->fetchAll(PDO::FETCH_ASSOC);

        http_response_code(200);
        echo json_encode(['status' => 'success', 'serials' => $serials]);
        exit;
    }

    // --- VÉRIFICATION DU SERIAL EST NÉCESSAIRE UNIQUEMENT POUR check_only ET force_register ---
    if (empty($serial)) {
        http_response_code(400); 
        die(json_encode(['status' => 'error', 'message' => 'Serial missing for this action.']));
    }

    // Vérifier l'existence du serial
    $stmt_check = $pdo->prepare("
        SELECT serial_number, status FROM authorized_serials 
        WHERE serial_number = :serial
    ");
    $stmt_check->execute(['serial' => $serial]);
    $existing_serial = $stmt_check->fetch(PDO::FETCH_ASSOC);

    
    // =========================================================================
    // SCÉNARIO A : FORCER L'ENREGISTREMENT (Admin Direct OU Validation Manuelle)
    // =========================================================================
    if ($action === 'force_register') {
        
        if ($existing_serial) {
            // Serial existe -> Mise à jour (passage en 'AUTHORIZED')
            $stmt_update = $pdo->prepare("
                UPDATE authorized_serials 
                SET model = :model, user_id = :user_id, status = 'AUTHORIZED', registration_date = NOW()
                WHERE serial_number = :serial
            ");
            $stmt_update->execute(['serial' => $serial, 'model' => $model, 'user_id' => $user_id]);

            http_response_code(200);
            echo json_encode(['status' => 'success', 'message' => 'Serial updated/validated.', 'serial' => $serial]);
            exit;
            
        } else {
            // Serial n'existe pas -> Insertion directe
            $stmt_insert = $pdo->prepare("
                INSERT INTO authorized_serials (serial_number, model, user_id, registration_date, status) 
                VALUES (:serial, :model, :user_id, NOW(), 'AUTHORIZED')
            ");
            $stmt_insert->execute(['serial' => $serial, 'model' => $model, 'user_id' => $user_id]);
            
            http_response_code(200);
            echo json_encode(['status' => 'success', 'message' => 'Serial inserted (validated).', 'serial' => $serial]);
            exit;
        }
    }
    
    // =========================================================================
    // SCÉNARIO B : VÉRIFICATION D'UNICITÉ (Utilisateur Standard)
    // =========================================================================
    if ($action === 'check_only') {
        if ($existing_serial) {
            // Serial existe (dans la DB) -> Renvoyer 409 CONFLIT.
            http_response_code(409); 
            die(json_encode(['status' => 'conflict', 'message' => 'Serial number already exists (Conflict 409).']));
        } else {
            // Serial n'existe pas -> Renvoyer 200 SUCCESS pour dire qu'il est disponible à l'achat.
            http_response_code(200);
            echo json_encode(['status' => 'success', 'message' => 'Serial is available for purchase.']);
            exit;
        }
    }

    // Si l'action arrive ici et n'est pas reconnue
    http_response_code(400);
    die(json_encode(['status' => 'error', 'message' => 'Invalid or missing action parameter.']));


} catch (PDOException $e) {
    // Gérer les erreurs de connexion/DB.
    http_response_code(500);
    die(json_encode(['status' => 'error', 'message' => 'DB Error: ' . $e->getMessage()])); 
}
?>