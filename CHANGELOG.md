# Changelog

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
