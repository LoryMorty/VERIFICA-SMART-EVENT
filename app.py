from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
import mysql.connector
from datetime import timedelta
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
CORS(app)

# JWT config
app.config["JWT_SECRET_KEY"] = "super-secret-key"
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=1)
jwt = JWTManager(app)

# Connessione MySQL
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="tuapassword",
    database="verifica_smart_event"
)
cursor = db.cursor(dictionary=True)

# --- Rotta SPA ---
@app.route("/")
def index():
    return render_template("index.html")

# --- REGISTRAZIONE UTENTE ---
@app.route("/api/register", methods=["POST"])
def register():
    data = request.json
    nome = data.get("nome")
    cognome = data.get("cognome")
    email = data.get("email")
    password = generate_password_hash(data.get("password"))
    livello_istruzione = data.get("livello_istruzione")
    NIL_residenza = data.get("NIL_residenza")
    ruolo = "Utente"  # default ruolo

    cursor.execute("SELECT * FROM Utente WHERE email=%s", (email,))
    if cursor.fetchone():
        return jsonify({"msg": "Utente già registrato"}), 400

    query = """
        INSERT INTO Utente (nome, cognome, email, password, livello_istruzione, NIL_residenza, ruolo)
        VALUES (%s,%s,%s,%s,%s,%s,%s)
    """
    cursor.execute(query, (nome, cognome, email, password, livello_istruzione, NIL_residenza, ruolo))
    db.commit()
    return jsonify({"msg": "Registrazione avvenuta con successo"})

# --- LOGIN UTENTE ---
@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    email = data.get("email")
    password = data.get("password")

    cursor.execute("SELECT id_utente, password, ruolo FROM Utente WHERE email=%s", (email,))
    user = cursor.fetchone()
    if not user or not check_password_hash(user["password"], password):
        return jsonify({"msg": "Login fallito"}), 401

    access_token = create_access_token(identity={"id": user["id_utente"], "ruolo": user["ruolo"]})
    return jsonify({"token": access_token, "id_utente": user["id_utente"], "ruolo": user["ruolo"]})

# --- LISTA EVENTI ---
@app.route("/api/events", methods=["GET"])
def get_events():
    cursor.execute("SELECT * FROM Evento")
    return jsonify(cursor.fetchall())

# --- PRENOTAZIONE EVENTI ---
@app.route("/api/events/<int:id_evento>/book", methods=["POST"])
@jwt_required()
def book_event(id_evento):
    user = get_jwt_identity()
    query = "INSERT INTO Partecipazione (id_utente, id_evento, data_prenotazione, ha_partecipato) VALUES (%s, %s, NOW(), 0)"
    cursor.execute(query, (user["id"], id_evento))
    db.commit()
    return jsonify({"msg": "Prenotazione effettuata"})

# --- GRAFICO PARTECIPANTI ---
@app.route("/api/events/participants", methods=["GET"])
def participants_stats():
    cursor.execute("""
        SELECT e.id_evento, e.titolo, COUNT(p.id_utente) AS num_partecipanti
        FROM Evento e
        LEFT JOIN Partecipazione p ON e.id_evento = p.id_evento AND p.ha_partecipato=1
        GROUP BY e.id_evento
    """)
    return jsonify(cursor.fetchall())

# --- ADMIN: CREAZIONE EVENTO ---
@app.route("/api/admin/events", methods=["POST"])
@jwt_required()
def create_event():
    user = get_jwt_identity()
    if user["ruolo"] != "Admin":
        return jsonify({"msg": "Non autorizzato"}), 403

    data = request.json
    query = """
        INSERT INTO Evento (titolo, tipo_evento, data, ora, durata, prezzo, posti_disponibili, id_luogo, stato_evento, id_admin)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """
    cursor.execute(query, (
        data["titolo"], data["tipo_evento"], data["data"], data["ora"], data["durata"],
        data["prezzo"], data["posti_disponibili"], data["id_luogo"], data["stato_evento"], user["id"]
    ))
    db.commit()
    return jsonify({"msg": "Evento creato"})

# --- ADMIN: MODIFICA EVENTO ---
@app.route("/api/admin/events/<int:id_evento>", methods=["PUT"])
@jwt_required()
def edit_event(id_evento):
    user = get_jwt_identity()
    if user["ruolo"] != "Admin":
        return jsonify({"msg": "Non autorizzato"}), 403
    data = request.json
    query = """
        UPDATE Evento SET titolo=%s, tipo_evento=%s, data=%s, ora=%s, durata=%s, prezzo=%s, posti_disponibili=%s, id_luogo=%s, stato_evento=%s
        WHERE id_evento=%s
    """
    cursor.execute(query, (
        data["titolo"], data["tipo_evento"], data["data"], data["ora"], data["durata"],
        data["prezzo"], data["posti_disponibili"], data["id_luogo"], data["stato_evento"], id_evento
    ))
    db.commit()
    return jsonify({"msg": "Evento aggiornato"})

# --- ADMIN: CANCELLA EVENTO ---
@app.route("/api/admin/events/<int:id_evento>", methods=["DELETE"])
@jwt_required()
def delete_event(id_evento):
    user = get_jwt_identity()
    if user["ruolo"] != "Admin":
        return jsonify({"msg": "Non autorizzato"}), 403
    cursor.execute("DELETE FROM Evento WHERE id_evento=%s", (id_evento,))
    db.commit()
    return jsonify({"msg": "Evento eliminato"})

if __name__ == "__main__":
    app.run(debug=True)
