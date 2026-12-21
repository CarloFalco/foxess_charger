# Changelog

## 0.1.3

* **Modalità di lavoro**: si cambia solo con la colonnina libera o in guasto, oppure
  uscendo da *Bloccata*, come nell'app. Negli altri casi Home Assistant mostra un errore
  chiaro invece di inviare un comando che la colonnina non applica.

## 0.1.2

* Nuova entità **Modalità di lavoro** (Controllata / Plug and Play / Bloccata), la stessa
  impostazione dell'app.
* L'interruttore **Ricarica** avvia la ricarica solo in modalità *Controllata*, come la
  colonnina. Nelle altre modalità mostra un errore chiaro invece di non fare nulla
  (l'app in quel caso risponde "Note in controlled mode").

## 0.1.1

* **Tensioni e correnti sempre "sconosciuto"**: il cloud non scrive i nomi dei campi come
  l'app li dichiara (`aVoltage`…), e l'app li legge comunque perché il suo decoder ignora
  maiuscole e minuscole. Ora l'integrazione fa lo stesso.
* **Colonnine monofase (7 kW)**: al posto di L1/L2/L3 ci sono un solo sensore *Tensione* e
  uno *Corrente*, calcolati come nell'app (massimo delle tre fasi). Le vecchie entità
  L1/L2/L3 restano come *non disponibili*: si possono eliminare.
* **Icona dell'integrazione**: le immagini sono incluse nella cartella `brand/`. Home
  Assistant le mostra dalla versione 2026.3; prima compare "icon not available".
* La diagnostica contiene l'ultimo messaggio ricevuto dal cloud per ogni tipo, così com'è.

## 0.1.0 — ripartenza da zero

Prima versione della nuova integrazione **Elite Charger (FoxESS)**, dominio `elite_charger`.
È una riscrittura completa: nessun file né configurazione delle versioni 2.x viene riusato.

* Comunicazione con la colonnina collegata in **Wi‑Fi** (o LAN/4G) tramite il cloud FoxESS,
  con le stesse chiamate dell'app Elite Charger 2.5.18 (REST + WebSocket).
* Stato, potenza, energia e durata della sessione, tensioni e correnti per fase,
  energia dell'ultima sessione, in tempo reale via WebSocket.
* Avvio/arresto della ricarica e corrente massima.
* Stato letto anche dalla lista colonnine quando il WebSocket non è connesso.
* Riautenticazione se la password cambia, diagnostica scaricabile con dati personali oscurati.
* Traduzioni italiano e inglese.

## 2.x — legacy (Modbus TCP)

Integrazione locale via Modbus TCP, dominio `foxess_charger`. **Abbandonata** perché la
colonnina non era compatibile con Modbus. Ultimo stato del codice nel tag `legacy-modbus`;
Le vecchie release e i tag 2.x sono stati rimossi da GitHub.
