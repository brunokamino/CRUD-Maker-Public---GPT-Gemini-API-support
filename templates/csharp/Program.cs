using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(server => server.Limits.MaxRequestBodySize = 65536);
var app = builder.Build();
var schema = File.ReadAllText("blueprint.json");
var entities = JsonNode.Parse(schema)!["entities"]!.AsArray()
    .ToDictionary(e => e!["name"]!.GetValue<string>(), e => e!["fields"]!.AsArray());
var gate = new object();

app.Use(async (ctx, next) => {
    string host = ctx.Request.Host.Value;
    if (host is not ("127.0.0.1:8000" or "localhost:8000") ||
        (ctx.Request.Headers.TryGetValue("Origin", out var origin) && origin.ToString() != "http://" + host)) {
        ctx.Response.StatusCode = 403;
        return;
    }
    ctx.Response.Headers["Cache-Control"] = "no-store";
    ctx.Response.Headers["X-Frame-Options"] = "DENY";
    await next();
});
app.MapGet("/", () => Results.File(Path.GetFullPath("index.html"), "text/html; charset=utf-8"));
app.MapGet("/api", () => Results.Text(schema, "application/json"));

static bool Valid(string kind, JsonElement value) {
    if (kind == "number" || kind == "integer")
        return value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out var n)
            && Math.Abs(n) <= 9007199254740991 && (kind == "number" || value.TryGetInt64(out _));
    if (value.ValueKind != JsonValueKind.String) return false;
    string s = value.GetString()!.Trim();
    if (s.Length is 0 or > 500) return false;
    return kind switch {
        "date" => DateOnly.TryParseExact(s, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out _),
        "email" => Regex.IsMatch(s, @"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
        "text" => true,
        _ => false
    };
}

IResult Handle(HttpRequest request, string entity, long? id, Dictionary<string, JsonElement>? input) {
    if (!entities.TryGetValue(entity, out var fields)) return Results.NotFound("Entidade ausente");
    var row = new JsonObject();
    if (request.Method is "POST" or "PUT") {
        if (input == null) return Results.BadRequest("Use JSON");
        foreach (var field in fields) {
            string key = field!["name"]!.GetValue<string>();
            input.Remove(key, out var value);
            if (value.ValueKind is JsonValueKind.Null or JsonValueKind.Undefined ||
                (value.ValueKind == JsonValueKind.String && String.IsNullOrWhiteSpace(value.GetString()))) {
                if (field["required"]!.GetValue<bool>()) return Results.BadRequest("Campo obrigatório");
                row[key] = null;
            } else {
                if (!Valid(field["type"]!.GetValue<string>(), value)) return Results.BadRequest("Valor inválido");
                row[key] = value.ValueKind == JsonValueKind.String
                    ? JsonValue.Create(value.GetString()!.Trim()) : JsonNode.Parse(value.GetRawText());
            }
        }
        if (input.Count != 0) return Results.BadRequest("Campo desconhecido");
    }
    lock (gate) {
        var path = "records-" + entity + ".json";
        var rows = File.Exists(path) ? JsonNode.Parse(File.ReadAllText(path))!.AsArray() : new JsonArray();
        if (request.Method == "GET") return Results.Json(rows);
        if (id == null) {
            row["id"] = rows.Count == 0 ? 1L : rows.Max(r => r!["id"]!.GetValue<long>()) + 1;
            rows.Add(row);
        } else {
            var prior = rows.FirstOrDefault(r => r!["id"]!.GetValue<long>() == id);
            if (prior == null) return Results.NotFound("Registro ausente");
            if (request.Method == "DELETE") rows.Remove(prior);
            else {
                row["id"] = id.Value;
                rows[rows.IndexOf(prior)] = row;
            }
        }
        File.WriteAllText(path + ".tmp", rows.ToJsonString());
        File.Move(path + ".tmp", path, true);
        if (request.Method == "DELETE") return Results.Ok(new { removed = true });
        return Results.Json(row, statusCode: id == null ? 201 : 200);
    }
}
app.MapGet("/api/{entity}", (HttpRequest req, string entity) => Handle(req, entity, null, null));
app.MapPost("/api/{entity}", (HttpRequest req, string entity, Dictionary<string, JsonElement> data) =>
    Handle(req, entity, null, data));
app.MapPut("/api/{entity}/{id:long}", (HttpRequest req, string entity, long id, Dictionary<string, JsonElement> data) =>
    Handle(req, entity, id, data));
app.MapDelete("/api/{entity}/{id:long}", (HttpRequest req, string entity, long id) => Handle(req, entity, id, null));
app.Run("http://127.0.0.1:8000");
