import socket
import threading
import queue
import csv
import os
from datetime import datetime

HOST = '0.0.0.0'
PORT = 5000
CSV_FILE = 'misure.csv'

coda = queue.Queue()
coda_lock = threading.Lock()
coda_lista = []

def inizializza_csv():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['studente', 'sensore', 'valore', 'luogo', 'data_ora'])

def salva_su_csv(studente, sensore, valore, luogo, data_ora):
    with open(CSV_FILE, 'a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([studente, sensore, valore, luogo, data_ora])

def gestisci_client(conn, addr):
    print(f"[SERVER] Connessione da {addr}")
    studente = None
    try:
        conn.sendall(b"Benvenuto in EcoMonitor! Inserisci il tuo nome: ")
        studente = conn.recv(1024).decode('utf-8').strip()
        conn.sendall(f"Ciao {studente}! Comandi: INVIA | CODA | ESCI\n".encode('utf-8'))

        while True:
            dati = conn.recv(4096).decode('utf-8').strip()
            if not dati:
                break

            if dati.upper() == 'ESCI':
                conn.sendall(b"Arrivederci!\n")
                break

            elif dati.upper() == 'CODA':
                with coda_lock:
                    if coda_lista:
                        msg = "Coda attuale:\n" + "\n".join(
                            f"  [{i+1}] {r}" for i, r in enumerate(coda_lista)
                        ) + "\n"
                    else:
                        msg = "La coda e' vuota.\n"
                conn.sendall(msg.encode('utf-8'))

            elif dati.upper().startswith('INVIA'):
                conn.sendall(b"Formato: SENSORE|VALORE|LUOGO\nInserisci i dati: ")
                misura_raw = conn.recv(1024).decode('utf-8').strip()
                parti = misura_raw.split('|')
                if len(parti) != 3:
                    conn.sendall(b"Errore: usa il formato SENSORE|VALORE|LUOGO\n")
                    continue
                sensore, valore, luogo = [p.strip() for p in parti]
                try:
                    valore_num = float(valore)
                except ValueError:
                    conn.sendall(b"Errore: il valore deve essere numerico.\n")
                    continue

                data_ora = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                record = f"{studente},{sensore},{valore_num},{luogo},{data_ora}"

                with coda_lock:
                    coda_lista.append(record)
                coda.put(record)

                salva_su_csv(studente, sensore, valore_num, luogo, data_ora)

                with coda_lock:
                    if record in coda_lista:
                        coda_lista.remove(record)

                risposta = f"Dato salvato! Data e ora: {data_ora}\n"
                conn.sendall(risposta.encode('utf-8'))
                print(f"[SERVER] Salvato: {record}")

            else:
                conn.sendall(b"Comando non riconosciuto. Usa INVIA, CODA o ESCI.\n")

    except (ConnectionResetError, BrokenPipeError):
        print(f"[SERVER] Connessione persa con {addr}")
    finally:
        conn.close()
        print(f"[SERVER] Connessione chiusa con {addr} ({studente})")

def avvia_server():
    inizializza_csv()
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(10)
    print(f"[SERVER] EcoMonitor in ascolto su {HOST}:{PORT}")
    print(f"[SERVER] File dati: {CSV_FILE}")
    try:
        while True:
            conn, addr = server.accept()
            t = threading.Thread(target=gestisci_client, args=(conn, addr), daemon=True)
            t.start()
            print(f"[SERVER] Thread attivi: {threading.active_count() - 1}")
    except KeyboardInterrupt:
        print("\n[SERVER] Arresto del server.")
    finally:
        server.close()

if __name__ == '__main__':
    avvia_server()