import os
import time
import threading
import requests
import yfinance as yf
from flask import Flask
from google import genai

# ==================== SERVIDOR WEB PARA RENDER ====================
app = Flask(__name__)

@app.route('/')
def home():
    return "Trading Bot Activo y Operando 24/7", 200

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

# ==================== CONFIGURACIÓN ====================
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

PARES = ["EURUSD=X", "JPY=X", "EURGBP=X"]

# Cliente Gemini
client = genai.Client(api_key=GEMINI_API_KEY)

def enviar_alerta_telegram(mensaje):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": str(TELEGRAM_CHAT_ID),
        "text": mensaje
    }
    try:
        r = requests.post(url, json=payload, timeout=10)
        print(f"Respuesta Telegram: {r.status_code} - {r.text}")
    except Exception as e:
        print(f"Error de red enviando a Telegram: {e}")

def analizar_mercado(ticker):
    datos = yf.download(ticker, period="5d", interval="1h", progress=False)
    if datos.empty:
        return None
    
    ultimo_precio = float(datos['Close'].iloc[-1].item())
    max_reciente = float(datos['High'].max().item())
    min_reciente = float(datos['Low'].min().item())

    prompt = f"""
    Eres un analista experto en Forex institucional para Swing Trading.
    Par analizado: {ticker}
    Precio actual: {ultimo_precio}
    Máximo reciente (5d): {max_reciente}
    Mínimo reciente (5d): {min_reciente}

    Determina si existe una oportunidad técnica clara de entrada con ratio Riesgo:Beneficio >= 1:2.
    Si la hay, genera una orden pendiente con este formato exacto:
    PAR: {ticker.replace('=X', '')}
    JUSTIFICACIÓN: (Máximo 2 líneas resumiendo estructura técnica y acción del precio)
    TIPO: (Buy Limit / Sell Limit / Buy Stop / Sell Stop)
    EP: (Precio de Entrada)
    SL: (Stop Loss)
    TP1: (Take Profit 1)
    TP2: (Take Profit 2)
    RR: (Ratio R:B)

    Si no hay confluencia clara en este momento, responde únicamente con la palabra: ESPERAR
    """

    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt
        )
        return response.text
    except Exception as e:
        print(f"Error consultando Gemini: {e}")
        return None

# ==================== BUCLE DE MONITOREO ====================
def bucle_trading():
    time.sleep(3)
    enviar_alerta_telegram("🚀 Trading Bot En Línea\nMonitoreo institucional de EUR/USD, USD/JPY y EUR/GBP activo.")
    
    while True:
        try:
            print("Escaneando pares de Forex...")
            for par in PARES:
                resultado = analizar_mercado(par)
                if resultado and "ESPERAR" not in resultado.upper():
                    enviar_alerta_telegram(resultado)
            
            # Pausa de 15 minutos (900 segundos)
            time.sleep(900)
        except Exception as e:
            print(f"Error en ciclo: {e}")
            time.sleep(60)

# ==================== EJECUCIÓN ====================
if __name__ == "__main__":
    hilo = threading.Thread(target=bucle_trading, daemon=True)
    hilo.start()
    run_web()
