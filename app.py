import os
from pymongo import MongoClient
from dotenv import load_dotenv
from statistics import mean, pstdev

load_dotenv()
client = MongoClient(os.getenv("MONGO_URI"))

db = client["sample_analytics"]
customers_col = db["customers"]
accounts_col = db["accounts"]
transactions_col = db["transactions"]


def get_customer_accounts(username):
    customer = customers_col.find_one({"username": username})
    if not customer:
        return None, []

    return customer, customer.get("accounts", [])


def get_transactions(account_ids):
    return list(transactions_col.find({
        "account_id": {"$in": account_ids}
    }))


def analyze_transactions(transactions):
    ingresos = 0
    egresos = 0
    monthly_totals = []

    for bucket in transactions:
        total_mes = 0
        for t in bucket.get("transactions", []):
            total = t.get("total", 0)
            code = t.get("transaction_code", "")

            if code == "buy":
                egresos += total
                total_mes -= total
            elif code == "sell":
                ingresos += total
                total_mes += total

        monthly_totals.append(total_mes)

    balance = ingresos - egresos
    avg = mean(monthly_totals) if monthly_totals else 0
    variability = pstdev(monthly_totals) if len(monthly_totals) > 1 else 0

    return {
        "ingresos": ingresos,
        "egresos": egresos,
        "balance": balance,
        "promedio_mensual": avg,
        "variabilidad": variability,
        "num_periodos": len(monthly_totals)
    }


def calculate_score(metrics):
    score = 50  # base

    # Balance
    if metrics["balance"] > 0:
        score += 20
    else:
        score -= 20

    # Ratio ingresos/egresos
    if metrics["egresos"] > 0:
        ratio = metrics["ingresos"] / metrics["egresos"]
        if ratio > 1.2:
            score += 15
        elif ratio < 0.8:
            score -= 15

    # Actividad
    if metrics["num_periodos"] > 5:
        score += 10

    # Estabilidad
    if metrics["variabilidad"] < abs(metrics["promedio_mensual"]):
        score += 5
    else:
        score -= 5

    # Normalizar
    score = max(0, min(100, score))

    if score >= 70:
        nivel = "BUENO"
    elif score >= 40:
        nivel = "REGULAR"
    else:
        nivel = "RIESGOSO"

    return score, nivel


def evaluar_cliente(username):
    customer, accounts = get_customer_accounts(username)

    if not customer:
        print("Cliente no encontrado")
        return

    if not accounts:
        print("El cliente no tiene cuentas asociadas")
        return

    transactions = get_transactions(accounts)
    metrics = analyze_transactions(transactions)
    score, nivel = calculate_score(metrics)

    print("\n=== RESULTADO CREDITICIO ===")
    print(f"Cliente: {customer['name']}")
    print(f"Username: {username}")
    print(f"Score: {score}/100")
    print(f"Nivel: {nivel}")

    print("\n--- Métricas ---")
    for k, v in metrics.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    while True:
        user = input("\nIngrese username (o 'exit'): ")
        if user == "exit":
            break

        evaluar_cliente(user)