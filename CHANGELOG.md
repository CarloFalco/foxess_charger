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

Integrazione locale via Modbus TCP, dominio `foxess_charger`. **Abbandonata** a favore della
strada usata dall'app ufficiale (cloud FoxESS). Ultimo stato del codice nel tag `legacy-modbus`;
release e tag `v2.1.0`, `V2.1.1`, `v2.2.0` restano solo come archivio.
