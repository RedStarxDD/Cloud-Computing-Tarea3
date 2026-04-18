import streamlit as st
from pymongo import MongoClient
import pandas as pd
from statistics import mean, pstdev

# ─── Configuración de página ───
st.set_page_config(page_title="Score Crediticio", page_icon="💳", layout="wide")

st.title("💳 Evaluación Crediticia — Sample Analytics")
st.caption("Análisis de clientes basado en transacciones (MongoDB Atlas)")

# ─── Conexión a MongoDB Atlas ───
try:
    mongo_uri = st.secrets["mongo"]["uri"]
except KeyError:
    st.error(
        "❌ Falta `mongo.uri` en secrets.toml\n\n"
        "[mongo]\nuri = \"mongodb+srv://usuario:password@cluster.mongodb.net/\""
    )
    st.stop()

@st.cache_resource
def get_client(uri):
    return MongoClient(uri)

try:
    client = get_client(mongo_uri)
    db = client["sample_analytics"]
    col_customers = db["customers"]
    col_transactions = db["transactions"]
    client.admin.command("ping")
    st.sidebar.success("✅ Conectado a MongoDB Atlas")
except Exception as e:
    st.error(f"❌ Error de conexión: {e}")
    st.stop()

# ─── Sidebar ───
with st.sidebar:
    st.header("🔎 Parámetros")
    limite = st.selectbox("Máx. transacciones analizadas", [5, 10, 20, 50], index=1)

# ─── Funciones de análisis ───
def get_customer(username):
    return col_customers.find_one({"username": username})


def get_transactions(account_ids):
    return list(col_transactions.find({
        "account_id": {"$in": account_ids}
    }).limit(limite))


def analyze(transactions):
    ingresos = 0.0
    egresos = 0.0
    monthly = []

    for bucket in transactions:
        total_mes = 0.0

        for t in bucket.get("transactions", []):
            total = t.get("total", 0)

            # 🔥 Convertir a número SIEMPRE
            try:
                total = float(total)
            except:
                total = 0.0

            code = t.get("transaction_code", "")

            if code == "buy":
                egresos += total
                total_mes -= total
            elif code == "sell":
                ingresos += total
                total_mes += total

        monthly.append(total_mes)

    avg = mean(monthly) if monthly else 0
    var = pstdev(monthly) if len(monthly) > 1 else 0

    return ingresos, egresos, avg, var, len(monthly)

def score(ingresos, egresos, avg, var, n):
    s = 50

    balance = ingresos - egresos

    if balance > 0:
        s += 20
    else:
        s -= 20

    if egresos > 0:
        ratio = ingresos / egresos
        if ratio > 1.2:
            s += 15
        elif ratio < 0.8:
            s -= 15

    if n > 5:
        s += 10

    if var < abs(avg):
        s += 5
    else:
        s -= 5

    s = max(0, min(100, s))

    if s >= 70:
        nivel = "BUENO"
    elif s >= 40:
        nivel = "REGULAR"
    else:
        nivel = "RIESGOSO"

    return s, nivel, balance


# ─── UI búsqueda ───
st.markdown("---")
username = st.text_input("🔍 Buscar cliente por username", placeholder="Ej: fmiller")

if not username:
    st.info("Ingresa un username para evaluar")
    st.stop()

customer = get_customer(username)

if not customer:
    st.warning("Cliente no encontrado")
    st.stop()

accounts = customer.get("accounts", [])

if not accounts:
    st.warning("Cliente sin cuentas")
    st.stop()

transactions = get_transactions(accounts)

if not transactions:
    st.warning("No hay transacciones disponibles")
    st.stop()

# ─── Procesamiento ───
ingresos, egresos, avg, var, n = analyze(transactions)
score_val, nivel, balance = score(ingresos, egresos, avg, var, n)

# ─── Métricas principales ───
st.markdown("### 📊 Resultado Crediticio")

c1, c2, c3 = st.columns(3)
c1.metric("Score", f"{score_val}/100")
c2.metric("Nivel", nivel)
c3.metric("Balance", f"{balance:,.2f}")

# ─── Métricas adicionales ───
st.markdown("### 📈 Métricas financieras")

df_metrics = pd.DataFrame([{
    "Ingresos": ingresos,
    "Egresos": egresos,
    "Promedio mensual": avg,
    "Variabilidad": var,
    "Periodos": n
}])

st.dataframe(df_metrics, use_container_width=True, hide_index=True)

# ─── Tabla de transacciones ───
rows = []
for bucket in transactions:
    for t in bucket.get("transactions", []):
        rows.append({
            "Fecha": t.get("date"),
            "Tipo": t.get("transaction_code"),
            "Monto": t.get("total"),
            "Símbolo": t.get("symbol")
        })

df = pd.DataFrame(rows)

st.markdown("### 📋 Transacciones")
st.dataframe(df, use_container_width=True)

# ─── Gráfico ───
if not df.empty:
    df_group = df.groupby("Tipo")["Monto"].sum().reset_index()
    st.markdown("### 📊 Distribución de transacciones")
    st.bar_chart(df_group.set_index("Tipo"))