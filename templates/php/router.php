<?php
declare(strict_types=1);
const LIMIT = 65536;
function reply(int $status, mixed $value): never {
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($value, JSON_THROW_ON_ERROR);
    exit;
}
function valid(string $kind, mixed $value): bool {
    if ($kind === 'number' || $kind === 'integer') {
        return (is_int($value) || ($kind === 'number' && is_float($value)))
            && abs($value) <= 9007199254740991;
    }
    if (!is_string($value) || !preg_match('/^.{1,500}$/usD', $value)) return false;
    return match ($kind) {
        'text' => true,
        'email' => (bool)preg_match('/^[^@\s]+@[^@\s]+\.[^@\s]+$/D', $value),
        'date' => preg_match('/^\d{4}-\d{2}-\d{2}$/D', $value)
            && checkdate((int)substr($value,5,2), (int)substr($value,8), (int)substr($value,0,4)),
        default => false
    };
}
header('Cache-Control: no-store');
header('X-Frame-Options: DENY');
$host = $_SERVER['HTTP_HOST'] ?? '';
if (!in_array($host, ['127.0.0.1:8000', 'localhost:8000'], true)
    || (isset($_SERVER['HTTP_ORIGIN']) && $_SERVER['HTTP_ORIGIN'] !== "http://$host")) {
    reply(403, 'Origem inválida');
}
$method = $_SERVER['REQUEST_METHOD'];
$path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
if ($method === 'GET' && $path === '/') {
    header('Content-Type: text/html; charset=utf-8');
    readfile(__DIR__.'/index.html');
    exit;
}
$spec = json_decode(file_get_contents(__DIR__.'/blueprint.json'), true, 64, JSON_THROW_ON_ERROR);
if ($method === 'GET' && $path === '/api') reply(200, $spec);
if (!preg_match('~^/api/([a-z0-9_]+)(?:/([1-9][0-9]{0,17}))?$~D', $path, $match)) reply(404, 'Rota ausente');
$name = $match[1];
$id = $match[2] ?? null;
$fields = array_column($spec['entities'], 'fields', 'name')[$name] ?? null;
if (!$fields) reply(404, 'Entidade ausente');
$db = new PDO('sqlite:'.__DIR__.'/local.sqlite');
$db->exec('CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY, entity TEXT, body TEXT)');
if ($method === 'GET' && !$id) {
    $query = $db->prepare('SELECT id,body FROM records WHERE entity=? ORDER BY id');
    $query->execute([$name]);
    $rows = [];
    foreach ($query as $record) {
        $rows[] = ['id'=>(int)$record['id']] + json_decode($record['body'], true);
    }
    reply(200, $rows);
}
if ($method === 'DELETE' && $id) {
    $query = $db->prepare('DELETE FROM records WHERE entity=? AND id=?');
    $query->execute([$name,$id]);
    if (!$query->rowCount()) reply(404, 'Registro ausente');
    reply(200, ['removed'=>true]);
}
if (!(($method === 'POST' && !$id) || ($method === 'PUT' && $id))) reply(405, 'Método inválido');
if (explode(';', $_SERVER['CONTENT_TYPE'] ?? '')[0] !== 'application/json') reply(415, 'Use JSON');
$raw = file_get_contents('php://input', false, null, 0, LIMIT + 1);
if (strlen($raw) > LIMIT) reply(413, 'Limite excedido');
$data = json_decode($raw, false, 16);
if (!is_object($data) || array_diff(array_keys((array)$data), array_column($fields,'name'))) reply(400,'Campos inválidos');
$row = [];
foreach ($fields as $f) {
    $key = $f['name'];
    $value = $data->$key ?? null;
    if (is_string($value)) $value = trim($value);
    if ($value === '' || $value === null) {
        if ($f['required']) reply(400, 'Campo obrigatório');
        $value = null;
    } elseif (!valid($f['type'], $value)) reply(400, 'Valor inválido');
    $row[$key] = $value;
}
$body = json_encode($row, JSON_THROW_ON_ERROR);
if (!$id) {
    $db->prepare('INSERT INTO records(entity,body) VALUES (?,?)')->execute([$name,$body]);
    reply(201, ['id'=>(int)$db->lastInsertId()] + $row);
}
$query = $db->prepare('UPDATE records SET body=? WHERE entity=? AND id=?');
$query->execute([$body,$name,$id]);
if (!$query->rowCount()) reply(404, 'Registro ausente');
reply(200, ['id'=>(int)$id] + $row);
