# Come funziona l'app Elite Charger 2.5.18 (analisi dell'APK)

Analisi fatta su `Elite+Charger_2.5.18.xapk` (pacchetto `com.fox.chargingstation`),
decompilato con jadx 1.5.7, lo stesso decompilatore che REA usa per gli APK Android.
L'app è nativa Java/Kotlin (Retrofit + OkHttp), senza codice nativo per il protocollo.

## Architettura

L'app parla con la colonnina in due modi (`BleUtils.INTO`):

| Modo | Classe | Come |
|------|--------|------|
| **NET** (cloud) | `v2/handler/WsHandler` | API REST + WebSocket sul cloud FoxESS. La colonnina è online via Wi-Fi, LAN o 4G. |
| **BLE** | `v2/handler/BltHandler` | Protocollo binario proprietario ("MT"/"WM", package `com.mt.iot.protocol`) via Bluetooth. Il telefono gira i byte al cloud con messaggi `sync`. |

La lista delle colonnine (`GET p/basic/app/v1/piles/list`) le divide in `CLD` (cloud)
e `BLT` (solo Bluetooth). **L'integrazione usa il modo NET**: le colonnine `BLT` non si
possono comandare da remoto.

### Il collegamento Wi‑Fi è il modo NET

Il Wi‑Fi (come LAN e 4G) serve solo a mettere la colonnina in rete: l'app lo configura dalle
impostazioni di rete della colonnina (schermate `WifiListDialog`/`FragmentWifi`, endpoint
`p/basic/app/v1/piles/settings/wifi` e `.../get/wifi`) e da quel momento la colonnina parla con il cloud. **L'app non apre mai una connessione
locale verso la colonnina**: nel codice FoxESS non ci sono socket TCP/UDP né discovery in
rete locale; gli unici indirizzi privati sono `DEV_URL`/`TEXT_URL` (server di sviluppo
`192.168.150.92`). Quindi con la colonnina in Wi‑Fi l'unica strada è il cloud, la stessa
che usa l'integrazione. Campo `joinNetworkType` della lista: come è collegata la colonnina.

## Server

* Europa/resto del mondo: `https://charging.foxesscloud.com/` (`Contants.FOREIGN_URL`, quello predefinito)
* Cina: `https://charging.maitian-yun.com/` (`DOMESTIC_URL`)

## Header di ogni richiesta (`ApiManager.TokenInterceptor`)

```
Device: android
Request-Id: <timestamp in ms>
Authorization: <accessToken>        (senza "Bearer")
Language: en | zh
Version: 2.5.18
userSource: MT
```

Ogni risposta ha la forma `{"code": "...", "errorCode": 200, "msg": "...", "data": ...}`:
l'esito è positivo solo con `errorCode == 200`.

## Autenticazione

* `POST c/app/pub/v0/user/login` con body `{"username": "<email>", "password": "<md5 esadecimale minuscolo della password>", "country": "other"}` (`"UK"` per il Regno Unito).
  Risposta `data`: `{accessToken, refreshToken, expiresTime (epoch ms), userType}`.
* `POST c/app/pub/v0/user/refreshToken` con body `{"token": "<refreshToken>"}`: stessa risposta.
  L'app la chiama quando mancano meno di 30 s alla scadenza o se riceve HTTP 403.

## Endpoint usati dall'integrazione

| Funzione | Chiamata |
|---|---|
| Lista colonnine | `GET p/basic/app/v1/piles/list?content=` → `{CLD: [PileListVo], BLT: [...]}` |
| Info (modello, firmware, `protocolType`) | `GET p/basic/app/v1/piles/{pileId}/about` |
| Impostazioni | `GET p/basic/app/v1/piles/{pileId}/settings` → `PileParamsPo` (`electricCurrent`, `chargingMode`, `ledLuminance`, `electronicLock`, …) |
| Modifica impostazione | `POST p/basic/app/v2/piles/settings` con `{"id": <casuale 0-29998>, "pileId", "sendFlag": true, "configType", "configValue"}` |
| Avvio ricarica | 1. `GET p/operation/v1/orders/createCode/{pileId}?protocolType=<da about>` → `orderCode`<br>2. `POST p/basic/app/v1/piles/charging/start/{gunBizId}/{orderCode}/2` |
| Arresto ricarica | 1. `GET p/operation/app/v1/orders/queryNotFinishLastOne/{gunBizId}` → `orderCode`<br>2. `POST p/basic/app/v1/piles/charging/stop/{gunBizId}/{orderCode}` |

`gunBizId` è `gunList[0].bizId` dell'oggetto colonnina.

### Campi verificati sui modelli dell'app

| Oggetto | Campi letti dall'integrazione |
|---|---|
| `PileListVo` (lista) | `pileID`, `pileName`, `gunList` (in Java `gunListSource`, annotato `"gunList"`), `minCurrent`, `maxCurrent`, `status` (minuscolo: `"offline"`, `"free"`, `"charge"`…), `workMode` (intero), `joinNetworkType`, `model`, `deviceSN`, `pileVersion`, `protocolType` |
| `GunListData` | `bizId`, `gunCode`, `gunName`, `gunType` |
| `PileAbout` | `model`, `pileSn`, `versionCode`, `protocolType`, `wifiMac`, `ocppVersionCode` |
| `PileParamsPo` (settings) | `electricCurrent`, `chargingMode`, `lbMaxCurrent`, `ledLuminance`, `electronicLock`, `runModel`, … |

`status` della lista usa gli stessi nomi di `WorkStatus` (`OFFLINE FREE INSERT_GUN START CHARGE
CAR_PAUSE STOP FAULT PILE_PAUSE RESERVATION DELAY_START`, più `LOCKED WAITING SCANNING UNKNOWN`
che l'integrazione lascia come *sconosciuto*).

Valori di `configType` (`PileConfigTypeEnum`): `electricCurrent` (corrente massima, A, limiti
`minCurrent`–`maxCurrent` della colonnina), `chargingMode`, `leakageLimit`, `lbMaxCurrent`
(bilanciamento di carico, 10-300 A), `photovoltaicLinkageMode`, `ledLuminance`, `PE_CHECK_ENABLE`,
`RUN_MODEL`, `ELECTRONIC_LOCK`, `SINGLE_THREE_PHASE_AUTOMATIC_SWITCHING`, `offPeakHourFlag`, …

## Dati in tempo reale (WebSocket)

* URL: `wss://charging.foxesscloud.com/p/instant/pub/v1/messages/<uuid casuale>`
  (`Contants.bleWsUrl()`, usato sia da `WsHandler` sia dal modo Bluetooth). Esiste anche
  `Contants.wsUrl(pileId)` → `/p/instant/pub/v1/piles/{pileId}/subscribe`, ma l'app 2.5.18
  non lo chiama.
* Nessuna autenticazione: `WebSocketService` apre la connessione senza header `Authorization`.
* Dopo la connessione: `{"command":"subscribe","payload":{"topic":"device:<pileID>"}}`
* Ogni 10 s: `{"command":"heartbeat","payload":{}}`
* Messaggi ricevuti: JSON con `bizType` (`com.mt.iot.enums.BizTypeEnum`). I principali:

| bizType | Campi |
|---|---|
| `GUN_STATUS` | `status`: `OFFLINE(-1) FREE(0) INSERT_GUN(1) START(2) CHARGE(3) CAR_PAUSE(4) STOP(5) FAULT(6) PILE_PAUSE(7) RESERVATION(8) DELAY_START(9)` |
| `CHARGING_DATA_SEND` | `aVoltage bVoltage cVoltage` (V), `aCurrent bCurrent cCurrent` (A), `chargePower` (kW), `chargeElectricity` (kWh), `chargeTime` (minuti), `soc`, `orderCode`, `chargeMoney` |
| `START_CHARGE_NOTICE` / `STOP_CHARGE_NOTICE` | `orderCode`, `result`, `stopReason` |
| `PILE_ORDER` | riepilogo della sessione conclusa: `electricity`, `chargeStartTime`, `chargeEndTime`, `startElect`, `endElect`, `stopReason` |
| `RUN_DATA` | `dataList[]` con `pileUnitTypeBaseEnum` (es. `MEASURE_MERITORIOUS_POWER`, `TEMPERATURE_GUN_HEAD`, `CP_STATE`) e `value` |

Tutti i messaggi hanno anche `pileId`, `gunId`, `gunCode`.

## OCPP

Il firmware supporta OCPP (`POST p/basic/app/v1/piles/settings/ocppOnline`, oggetto `OcppData`:
`ocppUrl`, `ocppPileId`, `ocppProtocolVersion`, `ocppEnableSwitch`, `securityProfile`,
`authorizationKey`). L'app lo mostra nelle impostazioni di rete. È l'alternativa **locale** descritta nel README.
