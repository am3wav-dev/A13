<?php
// Définit l'en-tête de contenu comme JSON
header('Content-Type: application/json');

// --- 1. PARAMÈTRES DE LA BASE DE DONNÉES (POUR XAMPP) ---
$db_host = 'localhost';
$db_name = 'authorized_serials'; // VOTRE NOM DE BASE DE DONNÉES
$db_user = 'root';
$db_pass = '';                   // Mot de passe vide par défaut sous XAMPP

// Récupère le numéro de série et le standardise (en majuscules)
$serial = isset($_GET['serial']) ? strtoupper(filter_var($_GET['serial'], FILTER_SANITIZE_STRING)) : '';

if (empty($serial)) {
    http_response_code(400); 
    echo json_encode(['status' => 'error', 'message' => 'Serial parameter missing.', 'check_state' => 0]);
    exit;
}

// --- 2. LOGIQUE DE VÉRIFICATION EN BASE DE DONNÉES ---

$is_authorized = false;

try {
    // Connexion à la base de données (étape qui manquait dans votre version actuelle)
    $pdo = new PDO("mysql:host=$db_host;dbname=$db_name;charset=utf8", $db_user, $db_pass);
    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);

    // Requête pour vérifier si le numéro de série existe dans la table 'authorized_serials'
    $stmt = $pdo->prepare("
        SELECT serial_number FROM authorized_serials 
        WHERE serial_number = :serial AND status = 'AUTHORIZED'
    ");
    
    // Exécuter la requête
    $stmt->execute(['serial' => $serial]);
    
    // Si une ligne est trouvée, le numéro de série est autorisé
    $is_authorized = $stmt->rowCount() > 0;

} catch (PDOException $e) {
    // Gérer les erreurs de connexion/DB. Renvoyer 500 pour indiquer un problème serveur.
    http_response_code(500);
    echo json_encode([
        'status' => 'error', 
        'message' => 'Database connection failed or query error.', 
        'check_state' => 0
    ]);
    exit;
}

// --- 3. RÉPONSE FINALE (Basée sur la lecture de la DB) ---

if ($is_authorized) {
    // Si le serial est trouvé dans la DB
    http_response_code(200);
    echo json_encode([
        'status' => 'success',
        'message' => 'Device is authorized.',
        'check_state' => 1
    ]);
} else {
    // Si le serial n'est pas trouvé dans la DB ou n'est pas AUTHORIZED
    http_response_code(401);
    echo json_encode([
        'status' => 'error',
        'message' => 'Device is not authorized or serial not found.',
        'check_state' => 0
    ]);
}

?>