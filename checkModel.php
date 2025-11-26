<?php
// Définit l'en-tête de contenu comme JSON
header('Content-Type: application/json');

// Récupère le type de produit depuis l'URL (e.g., ?model=...)
$product_type = isset($_GET['model']) ? $_GET['model'] : '';

// --- LOGIQUE DE TEST ---
$models = [
'iPhone11,2' => 'iPhone XS',
    'iPhone11,4' => 'iPhone XS Max',
    'iPhone11,6' => 'iPhone XS Max',
    'iPhone11,8' => 'iPhone XR',
    
    // --- iPhone 11 (Génération 2019) ---
    'iPhone12,1' => 'iPhone 11',
    'iPhone12,3' => 'iPhone 11 Pro',
    'iPhone12,5' => 'iPhone 11 Pro Max',
    'iPhone12,8' => 'iPhone SE (2e génération)', // SE 2020

    // --- iPhone 12 (Génération 2020) ---
    'iPhone13,1' => 'iPhone 12 mini',
    'iPhone13,2' => 'iPhone 12',
    'iPhone13,3' => 'iPhone 12 Pro',
    'iPhone13,4' => 'iPhone 12 Pro Max',

    // --- iPhone 13 (Génération 2021) ---
    'iPhone14,4' => 'iPhone 13 mini',
    'iPhone14,5' => 'iPhone 13',
    'iPhone14,2' => 'iPhone 13 Pro',
    'iPhone14,3' => 'iPhone 13 Pro Max',
    'iPhone14,6' => 'iPhone SE (3e génération)', // SE 2022

    // --- iPhone 14 (Génération 2022) ---
    'iPhone14,7' => 'iPhone 14',
    'iPhone14,8' => 'iPhone 14 Plus',
    'iPhone15,2' => 'iPhone 14 Pro',
    'iPhone15,3' => 'iPhone 14 Pro Max',

    // --- iPhone 15 (Génération 2023) ---
    'iPhone15,4' => 'iPhone 15',
    'iPhone15,5' => 'iPhone 15 Plus',
    'iPhone16,1' => 'iPhone 15 Pro',
    'iPhone16,2' => 'iPhone 15 Pro Max',
    
    // --- iPhone 16 / 17 (Estimations futures) ---
    // Les identifiants précis pour les iPhone 16 et 17 ne sont pas encore connus. 
    // Ils commenceront probablement par 'iPhone17' ou 'iPhone18'.
    // Voici des placeholders :
    'iPhone17,1' => 'iPhone 16',
    'iPhone17,2' => 'iPhone 16 Plus',
    'iPhone17,3' => 'iPhone 16 Pro',
    'iPhone17,4' => 'iPhone 16 Pro Max',
    
    'iPhone18,1' => 'iPhone 17',
    'iPhone18,4' => 'iPhone 17 Pro Max',
];
if (isset($models[$product_type])) {
    http_response_code(200); // OK
    echo json_encode([
        'status' => 'success',
        'product_type' => $product_type,
        'model_name' => $models[$product_type]
    ]);
} else {
    // Modèle inconnu
    http_response_code(404); // Non trouvé
    echo json_encode([
        'status' => 'error',
        'message' => 'Unknown Model',
        'model_name' => 'Unknown'
    ]);
}
?>