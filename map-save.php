<?php
// Приёмник изменений карты: страница отправляет сюда строку из map.json,
// скрипт аккуратно перезаписывает файл рядом с собой.
//
// Нужен только там, где есть PHP (свой хостинг, локальный сервер).
// На GitHub Pages PHP не выполняется, и страница просто продолжает работать
// на копии карты в памяти браузера.

declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');

$file = __DIR__ . '/map.json';

// Пишем только через POST
if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    http_response_code(405);
    header('Allow: POST');
    echo json_encode(['ok' => false, 'error' => 'нужен POST'], JSON_UNESCAPED_UNICODE);
    exit;
}

$raw = file_get_contents('php://input');
if ($raw === false || $raw === '') {
    http_response_code(400);
    echo json_encode(['ok' => false, 'error' => 'пустой запрос'], JSON_UNESCAPED_UNICODE);
    exit;
}

$data = json_decode($raw, true);
if (!is_array($data)) {
    http_response_code(400);
    echo json_encode(['ok' => false, 'error' => 'ожидался JSON'], JSON_UNESCAPED_UNICODE);
    exit;
}

$codes = (string)($data['codes'] ?? '');
$rows  = (int)($data['rows'] ?? 0);
$cols  = (int)($data['cols'] ?? 0);

// Жёсткая проверка: ровно rows*cols символов, каждый — тип гекса (1..8)
if ($rows < 1 || $cols < 1 || $rows * $cols > 4096) {
    http_response_code(422);
    echo json_encode(['ok' => false, 'error' => 'некорректные размеры карты'], JSON_UNESCAPED_UNICODE);
    exit;
}
if (strlen($codes) !== $rows * $cols || !preg_match('/^[1-8]+$/', $codes)) {
    http_response_code(422);
    echo json_encode(['ok' => false, 'error' => 'некорректная карта'], JSON_UNESCAPED_UNICODE);
    exit;
}

$payload = [
    'v'     => 1,
    'rows'  => $rows,
    'cols'  => $cols,
    'codes' => $codes,
];
$json = json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT) . "\n";

// Запись через временный файл + rename: карта не побьётся, если запрос оборвётся
$tmp = $file . '.tmp' . bin2hex(random_bytes(4));
if (file_put_contents($tmp, $json, LOCK_EX) === false) {
    http_response_code(500);
    echo json_encode(['ok' => false, 'error' => 'не удалось записать файл (права на папку?)'], JSON_UNESCAPED_UNICODE);
    exit;
}
if (!rename($tmp, $file)) {
    @unlink($tmp);
    http_response_code(500);
    echo json_encode(['ok' => false, 'error' => 'не удалось заменить map.json'], JSON_UNESCAPED_UNICODE);
    exit;
}

echo json_encode(['ok' => true, 'saved' => strlen($codes)], JSON_UNESCAPED_UNICODE);
