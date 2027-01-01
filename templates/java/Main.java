import com.sun.net.httpserver.*;
import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;
import static java.nio.charset.StandardCharsets.UTF_8;

public class Main {
    record Field(String name, String kind, boolean required) {}
    static final Map<String,List<Field>> FIELDS = Map.ofEntries(
        /* FIELDS */
    );

    static String quote(String s) {
        var out = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            if (c == '"' || c == '\\') out.append('\\').append(c);
            else if (c < 32) out.append(String.format("\\u%04x", (int)c));
            else out.append(c);
        }
        return out.append('"').toString();
    }

    static String literal(Field f, String s) {
        if (s.isEmpty()) {
            if (f.required()) throw new IllegalArgumentException();
            return "null";
        }
        if (s.length() > 500) throw new IllegalArgumentException();
        switch (f.kind()) {
            case "integer", "number" -> {
                double n = Double.parseDouble(s);
                if (!Double.isFinite(n) || Math.abs(n) > 9007199254740991d)
                    throw new IllegalArgumentException();
                return f.kind().equals("integer") ? Long.toString(Long.parseLong(s)) : Double.toString(n);
            }
            case "email" -> {
                if (!s.matches("[^@\\s]+@[^@\\s]+\\.[^@\\s]+")) throw new IllegalArgumentException();
            }
            case "date" -> {
                if (!s.matches("\\d{4}-\\d{2}-\\d{2}") || LocalDate.parse(s).getYear() < 1)
                    throw new IllegalArgumentException();
            }
        }
        return quote(s);
    }

    static String recordJson(String entity, long id, byte[] body) {
        Map<String,String> values = new HashMap<>();
        String input = new String(body, UTF_8);
        if (!input.isEmpty()) for (String pair : input.split("&")) {
            String[] entry = pair.split("=", 2);
            if (entry.length != 2 || values.put(URLDecoder.decode(entry[0], UTF_8),
                    URLDecoder.decode(entry[1], UTF_8).strip()) != null)
                throw new IllegalArgumentException();
        }
        var row = new StringJoiner(",", "{", "}").add("\"id\":" + id);
        for (Field f : FIELDS.get(entity)) {
            String value = values.remove(f.name());
            row.add(quote(f.name()) + ":" + literal(f, value == null ? "" : value));
        }
        if (!values.isEmpty()) throw new IllegalArgumentException();
        return row.toString();
    }

    static void send(HttpExchange ex, int code, String value) throws IOException {
        byte[] bytes = value.getBytes(UTF_8);
        ex.getResponseHeaders().putIfAbsent("Content-Type", List.of("application/json; charset=utf-8"));
        ex.sendResponseHeaders(code, bytes.length);
        ex.getResponseBody().write(bytes);
    }

    static synchronized void handle(HttpExchange ex) throws IOException {
        String host = ex.getRequestHeaders().getFirst("Host");
        String origin = ex.getRequestHeaders().getFirst("Origin");
        ex.getResponseHeaders().set("Cache-Control", "no-store");
        ex.getResponseHeaders().set("X-Frame-Options", "DENY");
        if (!("127.0.0.1:8000".equals(host) || "localhost:8000".equals(host))
                || (origin != null && !origin.equals("http://" + host))) {
            send(ex, 403, quote("Origem inválida")); return;
        }
        String path = ex.getRequestURI().getPath();
        String method = ex.getRequestMethod();
        if (method.equals("GET") && path.equals("/")) {
            ex.getResponseHeaders().set("Content-Type", "text/html; charset=utf-8");
            send(ex, 200, Files.readString(Path.of("index.html"))); return;
        }
        if (method.equals("GET") && path.equals("/api")) {
            send(ex, 200, Files.readString(Path.of("blueprint.json"))); return;
        }
        String[] parts = path.split("/");
        if (!path.matches("/api/[a-z0-9_]+(/[1-9][0-9]{0,17})?") || !FIELDS.containsKey(parts[2])) {
            send(ex, 404, quote("Rota ausente")); return;
        }
        String entity = parts[2];
        Path file = Path.of("records-" + entity + ".properties");
        Properties db = new Properties();
        if (Files.exists(file)) try (var in = Files.newInputStream(file)) { db.load(in); }
        boolean single = parts.length == 4;
        if (!single && method.equals("GET")) {
            send(ex, 200, db.stringPropertyNames().stream().sorted(Comparator.comparingLong(Long::parseLong))
                .map(db::getProperty).collect(Collectors.joining(",", "[", "]")));
            return;
        }
        if (!(single ? method.equals("PUT") || method.equals("DELETE") : method.equals("POST"))) {
            send(ex, 405, quote("Método inválido")); return;
        }
        if (single && !db.containsKey(parts[3])) { send(ex, 404, quote("Registro ausente")); return; }
        long id = single ? Long.parseLong(parts[3]) :
            db.stringPropertyNames().stream().mapToLong(Long::parseLong).max().orElse(0) + 1;
        String reply;
        if (method.equals("DELETE")) {
            db.remove(parts[3]);
            reply = "{\"removed\":true}";
        } else {
            String type = ex.getRequestHeaders().getFirst("Content-Type");
            if (type == null || !type.split(";")[0].equals("application/x-www-form-urlencoded")) {
                send(ex, 415, quote("Use formulário")); return;
            }
            byte[] body = ex.getRequestBody().readNBytes(65537);
            if (body.length > 65536) { send(ex, 413, quote("Limite excedido")); return; }
            try { reply = recordJson(entity, id, body); }
            catch (IllegalArgumentException | DateTimeException invalid) {
                send(ex, 400, quote("Campos inválidos")); return;
            }
            db.setProperty(Long.toString(id), reply);
        }
        Path temp = Path.of(file + ".tmp");
        try (var out = Files.newOutputStream(temp)) { db.store(out, null); }
        Files.move(temp, file, StandardCopyOption.REPLACE_EXISTING);
        send(ex, single ? 200 : 201, reply);
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1",8000),0);
        server.createContext("/", ex -> { try (ex) { handle(ex); } });
        server.start();
        System.out.println("http://127.0.0.1:8000");
    }
}
